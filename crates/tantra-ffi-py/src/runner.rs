//! GIL-held strategy runner pyclass: `StrategyRunner` + `RunSummary` + `now_iso()`.
//!
//! The runner holds the Python strategy object and a private, synchronous
//! [`tantra_risk::RiskEngine`] that cannot be bypassed: every `submit_order`
//! is gated, simulated-fill recorded, and dispatched back through the strategy's
//! `on_order_event` callback.
//!
//! `run_bars` / `run_ticks` invoke Python callbacks per item with the GIL held;
//! there is no GIL-free batch work (the previous placeholder checksum was
//! removed). Each iteration checks Python signals and an optional wall-clock
//! deadline (`timeout_s`), so a hung or interrupted strategy aborts between
//! items. Evaluation timestamps are always explicit (`ts_iso` is required).

use std::time::{Duration, Instant};

use pyo3::exceptions::{PyAttributeError, PyTimeoutError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyModule;

use crate::market::{Bar, Tick};
use crate::orders::{OrderAck, OrderRequest};
use crate::types::{InstrumentId, price_from_any};

/// Resolve an optional attribute: `AttributeError` -> `None`, other errors propagate.
fn optional_attr(strategy: &Bound<'_, PyAny>, name: &str) -> PyResult<Option<Py<PyAny>>> {
    match strategy.getattr(name) {
        Ok(v) => Ok(Some(v.unbind())),
        Err(e) if e.is_instance_of::<PyAttributeError>(strategy.py()) => Ok(None),
        Err(e) => Err(e),
    }
}

/// Convert an optional `timeout_s` into a deadline.
fn deadline_from(timeout_s: Option<f64>) -> PyResult<Option<Instant>> {
    match timeout_s {
        None => Ok(None),
        Some(t) => {
            let d = Duration::try_from_secs_f64(t).map_err(|_| {
                PyValueError::new_err("timeout_s must be a finite, non-negative number")
            })?;
            Instant::now()
                .checked_add(d)
                .map(Some)
                .ok_or_else(|| PyValueError::new_err("timeout_s is too large"))
        }
    }
}

/// Result of a `run_bars` / `run_ticks` batch.
#[pyclass(module = "tantra._tantra", frozen)]
pub struct RunSummary {
    /// Number of items dispatched to the strategy.
    #[pyo3(get)]
    processed: usize,
}

#[pymethods]
impl RunSummary {
    fn __repr__(&self) -> String {
        format!("RunSummary(processed={})", self.processed)
    }
}

/// Drives a Python strategy object through the synchronous risk gate.
#[pyclass(module = "tantra._tantra", frozen)]
pub struct StrategyRunner {
    on_bar: Option<Py<PyAny>>,
    on_tick: Option<Py<PyAny>>,
    on_order_event: Option<Py<PyAny>>,
    on_bar_context: Option<Py<PyAny>>,
    on_tick_context: Option<Py<PyAny>>,
    /// Synchronous, non-bypassable pre-trade gate owned by this runner.
    risk: parking_lot::Mutex<tantra_risk::RiskEngine>,
    /// The runner's SEBI algo ID (informational identity of the strategy).
    pub(crate) algo_id: String,
}

impl StrategyRunner {
    fn run_items<'py, T: pyo3::PyClass>(
        &self,
        py: Python<'py>,
        items: &[Bound<'py, T>],
        callback: &Option<Py<PyAny>>,
        context: &Option<Py<PyAny>>,
        timeout_s: Option<f64>,
        noun: &str,
    ) -> PyResult<RunSummary> {
        let Some(cb) = callback else {
            return Err(PyAttributeError::new_err(format!(
                "strategy has no on_{noun}"
            )));
        };
        let deadline = deadline_from(timeout_s)?;
        let mut processed = 0usize;
        for item in items {
            py.check_signals()?;
            if let (Some(dl), Some(t)) = (deadline, timeout_s) {
                if Instant::now() >= dl {
                    return Err(PyTimeoutError::new_err(format!(
                        "run_{noun}s exceeded {t}s after {processed} {noun}s"
                    )));
                }
            }
            if let Some(ctx) = context {
                ctx.bind(py).call1((item.as_any(),))?;
            }
            cb.bind(py).call1((item.as_any(),))?;
            processed += 1;
        }
        Ok(RunSummary { processed })
    }
}

#[pymethods]
impl StrategyRunner {
    #[new]
    fn new(py: Python<'_>, strategy: Py<PyAny>, algo_id: &str) -> PyResult<Self> {
        let s = strategy.bind(py);
        Ok(Self {
            on_bar: optional_attr(s, "on_bar")?,
            on_tick: optional_attr(s, "on_tick")?,
            on_order_event: optional_attr(s, "on_order_event")?,
            on_bar_context: optional_attr(s, "on_bar_context")?,
            on_tick_context: optional_attr(s, "on_tick_context")?,
            risk: parking_lot::Mutex::new(tantra_risk::RiskEngine::default()),
            algo_id: algo_id.to_owned(),
        })
    }

    /// The runner's SEBI algo ID.
    #[getter]
    fn algo_id(&self) -> &str {
        &self.algo_id
    }

    /// Register a SEBI algo ID on the internal gate.
    fn register_algo(&self, algo_id: &str) -> PyResult<()> {
        let id = tantra_core::AlgoId::parse(algo_id)
            .map_err(|e| PyValueError::new_err(format!("invalid algo_id: {e}")))?;
        // Clock read at the FFI boundary (backtest harness audit record).
        let _ = self.risk.lock().register_algo_by(
            &tantra_risk::OperatorId::service("python-strategy-runner"),
            &id,
            chrono::Utc::now(),
        );
        Ok(())
    }

    /// Trip the internal platform-wide emergency kill switch.
    fn halt_global(&self, reason: &str, ts_iso: &str) -> PyResult<()> {
        let ts = crate::error::parse_utc(ts_iso)?;
        self.risk.lock().halt_global(reason, ts);
        Ok(())
    }

    /// Resume from a manual halt; refused when a limit-breach halt is in force.
    fn resume_global(&self, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = crate::risk::audit(operator, ts_iso)?;
        self.risk
            .lock()
            .resume_global_by(&op, ts)
            .map(|_| ())
            .map_err(|e| crate::RiskRefused::new_err(format!("{e}; use resume_limit_halts")))
    }

    fn set_reduce_only(&self, operator: &str, ts_iso: &str) -> PyResult<()> {
        let (op, ts) = crate::risk::audit(operator, ts_iso)?;
        let _ = self.risk.lock().set_reduce_only_by(&op, ts);
        Ok(())
    }

    fn is_halted(&self) -> bool {
        self.risk.lock().global_state().is_halted()
    }

    /// Set a scrip price band on the internal gate.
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
        self.risk
            .lock()
            .set_price_band(instrument.borrow().inner.clone(), band);
        Ok(())
    }

    /// Gate an order through the internal risk engine (no dispatch).
    fn check_order(&self, order: &Bound<'_, OrderRequest>, ts_iso: &str) -> PyResult<()> {
        let now = crate::error::parse_utc(ts_iso)?;
        self.risk
            .lock()
            .check_order(&order.borrow().inner, now)
            .map_err(|r| crate::error::risk_refused(&r))
    }

    /// Gate, simulate a fill, record it, ack it as FILLED, and dispatch
    /// `on_order_event`. Limit orders fill at their limit price; market orders
    /// need an explicit `fill_price` (the runner has no reference price).
    #[pyo3(signature = (order, ts_iso, fill_price=None))]
    fn submit_order<'py>(
        &self,
        py: Python<'py>,
        order: &Bound<'py, OrderRequest>,
        ts_iso: &str,
        fill_price: Option<&Bound<'py, PyAny>>,
    ) -> PyResult<OrderAck> {
        let now = crate::error::parse_utc(ts_iso)?;
        let core = order.borrow().inner.clone();

        // 1. Synchronous pre-trade gate (non-bypassable).
        self.risk
            .lock()
            .check_order(&core, now)
            .map_err(|r| crate::error::risk_refused(&r))?;

        // 2. Simulated fill price: limit price, else the explicit fill_price.
        let fill_price = match core.order_type.limit_price() {
            Some(_) if fill_price.is_some_and(|p| !p.is_none()) => {
                return Err(PyValueError::new_err(
                    "fill_price is only for market orders; limit orders fill at their limit price",
                ));
            }
            Some(p) => p,
            None => match fill_price {
                Some(p) if !p.is_none() => price_from_any(p)?,
                _ => {
                    return Err(PyValueError::new_err(
                        "market orders need an explicit fill_price; the runner has no reference price",
                    ));
                }
            },
        };
        let fill = tantra_core::FillReport::new(
            format!("fill-{}", core.client_order_id),
            format!("order-{}", core.client_order_id),
            core.client_order_id,
            core.instrument.clone(),
            core.side,
            fill_price,
            core.quantity,
            core.algo_id.clone(),
            now,
            "python",
        );
        self.risk.lock().record_fill(&fill);

        // 3. Simulated acknowledgement: the paper order fills immediately.
        let ack = OrderAck::from_core(tantra_core::OrderAck::new(
            format!("order-{}", core.client_order_id),
            core.client_order_id,
            tantra_core::OrderStatus::Filled,
            now,
        ));

        // 4. Dispatch to the strategy (exceptions propagate).
        if let Some(cb) = &self.on_order_event {
            let ack_bound = Bound::new(py, ack.clone())?;
            cb.bind(py).call1((ack_bound.as_any(),))?;
        }

        Ok(ack)
    }

    /// Run a batch of bars through `on_bar` (GIL held; see module docs).
    #[pyo3(signature = (bars, timeout_s=None))]
    fn run_bars<'py>(
        &self,
        py: Python<'py>,
        bars: Vec<Bound<'py, Bar>>,
        timeout_s: Option<f64>,
    ) -> PyResult<RunSummary> {
        self.run_items(
            py,
            &bars,
            &self.on_bar,
            &self.on_bar_context,
            timeout_s,
            "bar",
        )
    }

    /// Run a batch of ticks through `on_tick` (GIL held; see module docs).
    #[pyo3(signature = (ticks, timeout_s=None))]
    fn run_ticks<'py>(
        &self,
        py: Python<'py>,
        ticks: Vec<Bound<'py, Tick>>,
        timeout_s: Option<f64>,
    ) -> PyResult<RunSummary> {
        self.run_items(
            py,
            &ticks,
            &self.on_tick,
            &self.on_tick_context,
            timeout_s,
            "tick",
        )
    }
}

/// Current UTC timestamp as an RFC3339 string. The FFI boundary is the only
/// wall-clock owner; domain crates stay deterministic.
#[pyfunction]
fn now_iso() -> String {
    chrono::Utc::now().to_rfc3339()
}

/// Register runner classes and functions onto the module.
pub(crate) fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<StrategyRunner>()?;
    m.add_class::<RunSummary>()?;
    m.add_function(wrap_pyfunction!(now_iso, m)?)?;
    Ok(())
}
