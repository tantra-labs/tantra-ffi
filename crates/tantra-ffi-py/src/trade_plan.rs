//! Trade-plan, chart-pattern, and trade-manager FFI bindings (plan 0004).
//!
//! Exposes [`TradePlanner`], [`TradeManager`], preset helpers, and
//! [`PatternAnalyzer`] over canonical JSON strings so all prices, quantities,
//! and risk budgets cross the boundary as exact decimals.

use std::str::FromStr;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyModule;
use rust_decimal::Decimal;
use serde::de::DeserializeOwned;
use tantra_core::sizing::RiskBudget;
use tantra_core::{Bar, Price, Quantity, Timeframe};
use tantra_market_compute::indicators::signals::patterns::{PatternAnalyzer, PatternParams};
use tantra_research::trade_manager::{BarSnapshot, TradeManager, list_presets, preset_spec};
use tantra_research::trade_plan::{PlannerInputs, TradePlan, TradePlanSpec, TradePlanner};

use crate::error::{conversion_err, parse_utc};

fn parse_json<T: DeserializeOwned>(json: &str, what: &str) -> PyResult<T> {
    serde_json::from_str::<T>(json).map_err(|e| conversion_err(format!("invalid {what} JSON: {e}")))
}

fn to_json<T: serde::Serialize>(v: &T) -> PyResult<String> {
    serde_json::to_string(v).map_err(|e| conversion_err(format!("serialize failed: {e}")))
}

fn parse_timeframe(tf: &str) -> PyResult<Timeframe> {
    serde_json::from_value::<Timeframe>(serde_json::Value::String(tf.to_owned()))
        .map_err(|e| conversion_err(format!("invalid Timeframe {tf:?}: {e}")))
}

fn parse_price(s: &str, what: &str) -> PyResult<Price> {
    let d = Decimal::from_str(s).map_err(|e| conversion_err(format!("invalid {what}: {e}")))?;
    Price::try_new(d).map_err(conversion_err)
}

fn parse_quantity(s: &str, what: &str) -> PyResult<Quantity> {
    let d = Decimal::from_str(s).map_err(|e| conversion_err(format!("invalid {what}: {e}")))?;
    Quantity::try_new(d).map_err(conversion_err)
}

/// Return the canonical trade-plan preset names.
#[pyfunction]
pub fn list_trade_plan_presets() -> Vec<String> {
    list_presets().into_iter().map(str::to_owned).collect()
}

/// Return the canonical `TradePlanSpec` for `name` as JSON.
#[pyfunction]
pub fn trade_plan_preset_json(name: &str) -> PyResult<String> {
    let spec = preset_spec(name).map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&spec)
}

/// Build a quantized, risk-sized `TradePlan` from JSON inputs.
#[pyfunction]
pub fn plan_trade_json(spec_json: &str, inputs_json: &str, budget_json: &str) -> PyResult<String> {
    let spec: TradePlanSpec = parse_json(spec_json, "TradePlanSpec")?;
    let inputs: PlannerInputs = parse_json(inputs_json, "PlannerInputs")?;
    let budget: RiskBudget = parse_json(budget_json, "RiskBudget")?;
    let plan = TradePlanner::plan(&spec, &inputs, &budget)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&plan)
}

/// Scan `bars_json` causally for chart patterns and return `Vec<ChartPattern>` JSON.
#[pyfunction]
pub fn analyze_chart_patterns_json(bars_json: &str, timeframe: &str) -> PyResult<String> {
    let bars: Vec<Bar> = parse_json(bars_json, "Vec<Bar>")?;
    let tf = parse_timeframe(timeframe)?;
    let patterns = PatternAnalyzer::analyze(&bars, tf, &PatternParams::default());
    to_json(&patterns)
}

/// Stateful, deterministic lifecycle manager for an executed `TradePlan`.
#[pyclass(frozen, name = "TradeManager")]
pub struct PyTradeManager {
    inner: parking_lot::Mutex<TradeManager>,
}

#[pymethods]
impl PyTradeManager {
    #[new]
    fn new(plan_json: &str) -> PyResult<Self> {
        let plan: TradePlan = parse_json(plan_json, "TradePlan")?;
        Ok(Self {
            inner: parking_lot::Mutex::new(TradeManager::new(plan)),
        })
    }

    fn on_entry_fill(&self, fill_price: &str, fill_qty: &str, ts_iso: &str) -> PyResult<()> {
        let px = parse_price(fill_price, "fill_price")?;
        let qty = parse_quantity(fill_qty, "fill_qty")?;
        let ts = parse_utc(ts_iso)?;
        self.inner.lock().on_entry_fill(px, qty, ts);
        Ok(())
    }

    fn on_bar(&self, bar_json: &str, snapshot_json: &str) -> PyResult<String> {
        let bar: Bar = parse_json(bar_json, "Bar")?;
        let snapshot: BarSnapshot = parse_json(snapshot_json, "BarSnapshot")?;
        let actions = self.inner.lock().on_bar(&bar, &snapshot);
        to_json(&actions)
    }

    fn on_session_close(
        &self,
        timeframe: &str,
        bar_json: &str,
        snapshot_json: &str,
    ) -> PyResult<String> {
        let tf = parse_timeframe(timeframe)?;
        let bar: Bar = parse_json(bar_json, "Bar")?;
        let snapshot: BarSnapshot = parse_json(snapshot_json, "BarSnapshot")?;
        let actions = self.inner.lock().on_session_close(tf, &bar, &snapshot);
        to_json(&actions)
    }

    fn remaining_qty(&self) -> PyResult<String> {
        Ok(self.inner.lock().remaining_qty().value().to_string())
    }

    fn current_stop(&self) -> PyResult<String> {
        Ok(self.inner.lock().current_stop().value().to_string())
    }

    fn is_closed(&self) -> PyResult<bool> {
        Ok(self.inner.lock().is_closed())
    }

    fn to_json(&self) -> PyResult<String> {
        to_json(&*self.inner.lock())
    }

    #[staticmethod]
    fn from_json(s: &str) -> PyResult<Self> {
        let mgr: TradeManager = parse_json(s, "TradeManager")?;
        Ok(Self {
            inner: parking_lot::Mutex::new(mgr),
        })
    }
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyTradeManager>()?;
    m.add_function(wrap_pyfunction!(list_trade_plan_presets, m)?)?;
    m.add_function(wrap_pyfunction!(trade_plan_preset_json, m)?)?;
    m.add_function(wrap_pyfunction!(plan_trade_json, m)?)?;
    m.add_function(wrap_pyfunction!(analyze_chart_patterns_json, m)?)?;
    Ok(())
}
