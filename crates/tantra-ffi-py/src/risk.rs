//! Pre-trade risk gate pyclass: `RiskEngine` wrapping `tantra_risk::RiskEngine`.
//!
//! The gate is synchronous and non-bypassable: every Python-submitted order or
//! AI `Decision` is clamped here before it may reach an execution buffer. The
//! FFI boundary is the only wall-clock owner — timestamps are passed in as
//! explicit RFC3339 UTC strings (`ts_iso`) so the domain crates stay
//! deterministic.

use chrono::{DateTime, Utc};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyModule, PyString};

use crate::orders::{FillReport, OrderRequest};
use crate::types::{InstrumentId, OrderSide, price_from_any, quantity_from_any};

/// Resolve the evaluation timestamp: an explicit RFC3339 UTC string wins;
/// otherwise the FFI boundary (the wall-clock owner) supplies `Utc::now()`.
fn now_or_utc(ts_iso: Option<&str>) -> PyResult<DateTime<Utc>> {
    match ts_iso {
        Some(s) => crate::error::parse_utc(s),
        None => Ok(Utc::now()),
    }
}

const LIMIT_KEYS: &[&str] = &[
    "max_notional_per_order",
    "max_notional",
    "max_quantity_per_order",
    "max_daily_loss",
    "order_rate_limit",
    "price_collar_bps",
    "freeze_limits",
    "max_position_concentration_pct",
    "max_position_concentration",
    "max_mis_leverage",
    "strictness",
    "max_reference_age_ms",
    "max_adv_participation",
    "max_daily_loss_per_account",
    "order_rate_limit_per_account",
];

/// Convert a Python value to JSON; floats are refused (zero-floats policy).
fn py_to_json(v: &Bound<'_, PyAny>, key: &str) -> PyResult<serde_json::Value> {
    use serde_json::Value;
    if v.is_instance_of::<PyFloat>() {
        return Err(PyValueError::new_err(format!(
            "risk limit `{key}`: float is not allowed; pass a string or int"
        )));
    }
    if v.is_none() {
        return Ok(Value::Null);
    }
    if v.is_instance_of::<PyBool>() {
        return Ok(Value::Bool(v.extract::<bool>()?));
    }
    if v.is_instance_of::<PyInt>() {
        let n: i64 = v.extract()?;
        return Ok(Value::from(n));
    }
    if v.is_instance_of::<PyString>() {
        return Ok(Value::String(v.extract::<String>()?));
    }
    if let Ok(d) = v.cast::<PyDict>() {
        let mut map = serde_json::Map::new();
        for (k, val) in d.iter() {
            let k: String = k.extract()?;
            let j = py_to_json(&val, &k)?;
            map.insert(k, j);
        }
        return Ok(Value::Object(map));
    }
    Err(PyValueError::new_err(format!(
        "risk limit `{key}`: unsupported value type"
    )))
}

/// Pre-trade risk limits (immutable). Decimals are passed as strings or ints.
#[pyclass(module = "tantra._tantra", frozen)]
#[derive(Clone)]
pub struct RiskLimits {
    pub(crate) inner: tantra_risk::RiskLimits,
}

#[pymethods]
impl RiskLimits {
    #[new]
    fn new() -> Self {
        Self {
            inner: tantra_risk::RiskLimits::default(),
        }
    }

    /// Parse limits from a mapping; unknown keys, floats and invalid values raise `ValueError`.
    #[staticmethod]
    fn from_dict(d: &Bound<'_, PyDict>) -> PyResult<Self> {
        for k in d.keys() {
            let k: String = k.extract()?;
            if !LIMIT_KEYS.contains(&k.as_str()) {
                return Err(PyValueError::new_err(format!("unknown risk key: {k}")));
            }
        }
        let value = py_to_json(d.as_any(), "risk")?;
        let inner: tantra_risk::RiskLimits = serde_json::from_value(value)
            .map_err(|e| PyValueError::new_err(format!("invalid risk limits: {e}")))?;
        if !inner.is_valid() {
            return Err(PyValueError::new_err("invalid risk limits"));
        }
        Ok(Self { inner })
    }

    fn __repr__(&self) -> String {
        format!(
            "RiskLimits({})",
            serde_json::to_string(&self.inner).unwrap_or_default()
        )
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .cast::<RiskLimits>()
            .map(|o| o.get().inner == self.inner)
            .unwrap_or(false)
    }
}

/// The synchronous, non-bypassable pre-trade regulatory risk gate.
#[pyclass(module = "tantra._tantra", frozen)]
pub struct RiskEngine {
    pub(crate) inner: parking_lot::Mutex<tantra_risk::RiskEngine>,
}

#[pymethods]
impl RiskEngine {
    #[new]
    #[pyo3(signature = (limits=None))]
    fn new(limits: Option<&Bound<'_, RiskLimits>>) -> Self {
        let inner = match limits {
            None => tantra_risk::RiskEngine::default(),
            Some(l) => tantra_risk::RiskEngine::new(
                l.get().inner.clone(),
                tantra_risk::OtrConfig::default(),
            ),
        };
        Self {
            inner: parking_lot::Mutex::new(inner),
        }
    }

    /// Register a SEBI algo ID with the registry (audited).
    fn register_algo(&self, algo_id: &str, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        let id = tantra_core::AlgoId::parse(algo_id)
            .map_err(|e| PyValueError::new_err(format!("invalid algo_id: {e}")))?;
        let _ = self.inner.lock().register_algo_by(&op, &id, ts);
        Ok(())
    }

    fn is_algo_registered(&self, algo_id: &str) -> bool {
        self.inner.lock().is_algo_registered(algo_id)
    }

    /// Suspend a registered algo ID (SEBI Retail Algo Circular).
    fn suspend_algo(
        &self,
        algo_id: &str,
        reason: &str,
        operator: &str,
        ts_iso: &str,
    ) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        let _ = self.inner.lock().suspend_algo_by(&op, algo_id, reason, ts);
        Ok(())
    }

    fn reactivate_algo(&self, algo_id: &str, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        let _ = self.inner.lock().reactivate_algo_by(&op, algo_id, ts);
        Ok(())
    }

    fn unregister_algo(&self, algo_id: &str, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        let _ = self.inner.lock().unregister_algo_by(&op, algo_id, ts);
        Ok(())
    }

    /// Trip the platform-wide emergency kill switch.
    fn halt_global(&self, reason: &str, ts_iso: &str) -> PyResult<()> {
        let ts = crate::error::parse_utc(ts_iso)?;
        self.inner.lock().halt_global(reason, ts);
        Ok(())
    }

    /// Resume from a manual halt; refused when a limit-breach halt is in force.
    fn resume_global(&self, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        self.inner
            .lock()
            .resume_global_by(&op, ts)
            .map(|_| ())
            .map_err(|e| crate::RiskRefused::new_err(format!("{e}; use resume_limit_halts")))
    }

    /// Resume every limit-breach halt (audited).
    fn resume_limit_halts(&self, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        let _ = self.inner.lock().resume_limit_halts_by(&op, ts);
        Ok(())
    }

    fn set_reduce_only(&self, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = audit(operator, ts_iso)?;
        let _ = self.inner.lock().set_reduce_only_by(&op, ts);
        Ok(())
    }

    fn is_halted(&self) -> bool {
        self.inner.lock().global_state().is_halted()
    }

    fn global_state(&self) -> &'static str {
        match self.inner.lock().global_state() {
            tantra_risk::GlobalState::Active => "ACTIVE",
            tantra_risk::GlobalState::ReduceOnly => "REDUCE_ONLY",
            tantra_risk::GlobalState::Halted { .. } => "HALTED",
        }
    }

    /// Set the operational circuit price band for a scrip.
    fn set_price_band(
        &self,
        instrument: &Bound<'_, InstrumentId>,
        lower: &Bound<'_, PyAny>,
        upper: &Bound<'_, PyAny>,
        reference: &Bound<'_, PyAny>,
    ) -> PyResult<()> {
        let band = tantra_core::PriceBand::try_new(
            price_from_any(lower)?,
            price_from_any(upper)?,
            price_from_any(reference)?,
        )
        .map_err(crate::error::conversion_err)?;
        self.inner
            .lock()
            .set_price_band(instrument.borrow().inner.clone(), band);
        Ok(())
    }

    /// Synchronously gate an outgoing order before it reaches a broker.
    ///
    /// Raises [`crate::RiskRefused`] with the machine-readable refusal `rule`.
    #[pyo3(signature = (order, ts_iso=None))]
    fn check_order(&self, order: &Bound<'_, OrderRequest>, ts_iso: Option<&str>) -> PyResult<()> {
        let now = now_or_utc(ts_iso)?;
        self.inner
            .lock()
            .check_order(&order.borrow().inner, now)
            .map_err(|r| crate::error::risk_refused(&r))
    }

    /// Zero-allocation hot-path order gate (<15 µs target).
    ///
    /// `side` is required so reduce-only mode (`set_reduce_only`) can approve a
    /// reducing SELL while refusing an order-opening BUY, matching `check_order`.
    #[pyo3(signature = (algo_id, instrument, side, quantity, limit_price=None, ts_iso=None))]
    fn check_order_fast(
        &self,
        algo_id: &str,
        instrument: &Bound<'_, InstrumentId>,
        side: &Bound<'_, OrderSide>,
        quantity: &Bound<'_, PyAny>,
        limit_price: Option<&Bound<'_, PyAny>>,
        ts_iso: Option<&str>,
    ) -> PyResult<()> {
        let now = now_or_utc(ts_iso)?;
        let quantity = quantity_from_any(quantity)?;
        let limit_price = match limit_price {
            Some(lp) => Some(price_from_any(lp)?),
            None => None,
        };
        self.inner
            .lock()
            .check_order_fast(
                algo_id,
                &instrument.borrow().inner,
                side.borrow().inner,
                quantity,
                limit_price,
                now,
            )
            .map_err(|r| crate::error::risk_refused(&r))
    }

    /// Gate a closed-grammar AI `Decision` (serde JSON string).
    #[pyo3(signature = (decision_json, ts_iso=None))]
    fn check_decision(&self, decision_json: &str, ts_iso: Option<&str>) -> PyResult<()> {
        let now = now_or_utc(ts_iso)?;
        let decision = tantra_core::Decision::from_json_str(decision_json)
            .map_err(crate::error::conversion_err)?;
        self.inner
            .lock()
            .check_decision(&decision, now)
            .map_err(|r| crate::error::risk_refused(&r))
    }

    /// Record a fill to update OTR and cumulative-turnover trackers.
    fn record_fill(&self, fill: &Bound<'_, FillReport>) {
        self.inner.lock().record_fill(&fill.borrow().inner);
    }

    #[pyo3(signature = (algo_id, ts_iso=None))]
    fn otr_for_algo(&self, algo_id: &str, ts_iso: Option<&str>) -> PyResult<Option<String>> {
        let now = now_or_utc(ts_iso)?;
        Ok(self
            .inner
            .lock()
            .otr_for_algo(algo_id, now)
            .map(|d| d.to_string()))
    }

    fn total_refusals(&self) -> u64 {
        self.inner.lock().total_refusals()
    }

    fn turnover_for_algo(&self, algo_id: &str) -> String {
        self.inner.lock().turnover_for_algo(algo_id).to_string()
    }
}

/// Register risk classes onto the module.
pub(crate) fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RiskLimits>()?;
    m.add_class::<RiskEngine>()?;
    Ok(())
}

/// Validate an operator id and parse the audit timestamp.
pub(crate) fn audit(
    operator: &str,
    ts_iso: &str,
) -> PyResult<(tantra_risk::OperatorId, chrono::DateTime<chrono::Utc>)> {
    let op = tantra_risk::OperatorId::new(operator).map_err(crate::error::conversion_err)?;
    let ts = crate::error::parse_utc(ts_iso)?;
    Ok((op, ts))
}
