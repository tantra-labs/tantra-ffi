//! Conversion and risk-refusal error helpers shared by every FFI module.

use pyo3::prelude::*;
use tantra_risk::RiskRefusal;

/// Convenience alias so modules can `use crate::error::*`.
pub(crate) type Result<T> = std::result::Result<T, PyErr>;

/// Build the `ConversionError` exception for a failed Rust<->Python conversion.
pub(crate) fn conversion_err(msg: impl std::fmt::Display) -> PyErr {
    crate::ConversionError::new_err(msg.to_string())
}

/// Map a risk rule to the stable wire `ErrorCode` (runtime `ErrorCode` set).
/// Rules without a dedicated code surface as `forbidden`.
fn rule_code(rule: &str) -> &'static str {
    match rule {
        "global_halt" | "algo_halt" | "market_circuit_halt" => "risk_trading_halted",
        "max_notional_exceeded" => "risk_max_notional_exceeded",
        "reduce_only_violation" => "risk_reduce_only_violation",
        "price_collar_violation" | "price_band_violation" => "risk_price_collar",
        "invalid_order" => "validation_invalid_request",
        // The runtime `ErrorCode` set has no closer code for the remaining rules.
        _ => "forbidden",
    }
}

/// Build the `RiskRefused` exception carrying `.rule`, `.code` and `.context`.
///
/// The message stays human-readable: `"rule=<rule>: <display>"`.
pub(crate) fn risk_refused(refusal: &RiskRefusal) -> PyErr {
    let rule = refusal.rule();
    let err = crate::RiskRefused::new_err(format!("rule={rule}: {refusal}"));
    pyo3::Python::attach(|py| {
        let value = err.value(py).as_any();
        let _ = PyAnyMethods::setattr(value, "rule", rule);
        let _ = PyAnyMethods::setattr(value, "code", rule_code(rule));
        let ctx = pyo3::types::PyDict::new(py);
        let _ = ctx.set_item("message", refusal.to_string());
        let _ = PyAnyMethods::setattr(value, "context", ctx);
    });
    err
}

/// Chrono `DateTime<Utc>` parsing errors surface as `ConversionError`.
pub(crate) fn parse_utc(iso: &str) -> Result<chrono::DateTime<chrono::Utc>> {
    chrono::DateTime::parse_from_rfc3339(iso)
        .map(|dt| dt.with_timezone(&chrono::Utc))
        .map_err(|e| conversion_err(format!("invalid RFC3339 UTC timestamp {iso:?}: {e}")))
}
