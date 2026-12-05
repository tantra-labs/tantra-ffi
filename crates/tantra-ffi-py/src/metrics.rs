//! Exact-`Decimal` equity-curve metrics delegated to `tantra_core::analytics::stats`.
//!
//! Decimals cross the boundary as strings (gap 0015 step 4/6a).

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rust_decimal::Decimal;
use std::str::FromStr;
use tantra_core::analytics::stats::{max_drawdown_fraction, sharpe_or_zero};

/// Sharpe ratio and max drawdown of an equity curve.
///
/// Simple returns `r_i = v_i / v_{i-1} - 1` are taken between consecutive
/// values; steps whose prior value is zero or negative are skipped. Sharpe uses
/// the sample standard deviation (n-1), zero risk-free rate, and scales by
/// `sqrt(periods_per_year)` (core takes the factor and square-roots it).
/// Max drawdown is a non-negative fraction (`0.25` = 25%). Degenerate input
/// (fewer than two values, flat curve) yields `("0", "0")` / zero Sharpe.
#[pyfunction]
#[pyo3(signature = (values, periods_per_year))]
pub fn curve_metrics(values: Vec<String>, periods_per_year: &str) -> PyResult<(String, String)> {
    let ppy = Decimal::from_str(periods_per_year)
        .map_err(|e| PyValueError::new_err(format!("invalid periods_per_year: {e}")))?;
    if ppy <= Decimal::ZERO {
        return Err(PyValueError::new_err("periods_per_year must be positive"));
    }
    let curve = values
        .iter()
        .map(|s| {
            Decimal::from_str(s)
                .map_err(|e| PyValueError::new_err(format!("invalid value {s:?}: {e}")))
        })
        .collect::<PyResult<Vec<_>>>()?;
    if curve.len() < 2 {
        return Ok(("0".into(), "0".into()));
    }
    let returns: Vec<Decimal> = curve
        .windows(2)
        .filter(|w| w[0] > Decimal::ZERO)
        .map(|w| w[1] / w[0] - Decimal::ONE)
        .collect();
    Ok((
        sharpe_or_zero(&returns, ppy).normalize().to_string(),
        max_drawdown_fraction(&returns).normalize().to_string(),
    ))
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(curve_metrics, m)?)?;
    Ok(())
}
