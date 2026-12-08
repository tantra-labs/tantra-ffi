//! Option pricing (Black-Scholes / Black-76) delegated to `tantra_market_compute::finance::pricing`.
//!
//! All Decimals cross the boundary as strings. Greeks are returned in Rust
//! units (theta per year, vega per 1.0 vol, rho per 1.0 rate); the Python
//! facade rescales to its per-day / per-1% conventions.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rust_decimal::Decimal;
use std::str::FromStr;
use tantra_core::{OptionType, Price};
use tantra_market_compute::finance::pricing::{
    Black76Model, BlackScholesModel, PriceParams, PricingError, PricingModel,
};

fn dec(s: &str, what: &str) -> PyResult<Decimal> {
    Decimal::from_str(s).map_err(|e| PyValueError::new_err(format!("invalid {what}: {e}")))
}

fn px(s: &str, what: &str) -> PyResult<Price> {
    Price::try_new(dec(s, what)?).map_err(|_| PyValueError::new_err(format!("invalid {what}")))
}

fn kind_of(s: &str) -> PyResult<OptionType> {
    match s {
        "call" => Ok(OptionType::Call),
        "put" => Ok(OptionType::Put),
        other => Err(PyValueError::new_err(format!("invalid kind {other:?}"))),
    }
}

fn model_of(s: &str) -> PyResult<Box<dyn PricingModel>> {
    match s {
        "bs" => Ok(Box::new(BlackScholesModel)),
        "black76" => Ok(Box::new(Black76Model)),
        other => Err(PyValueError::new_err(format!("invalid model {other:?}"))),
    }
}

#[allow(clippy::too_many_arguments)]
fn params(
    kind: &str,
    spot: &str,
    strike: &str,
    tau: &str,
    iv: &str,
    r: &str,
    q: &str,
) -> PyResult<PriceParams> {
    Ok(PriceParams {
        spot: px(spot, "spot")?,
        strike: px(strike, "strike")?,
        time_to_expiry: dec(tau, "tau")?,
        risk_free_rate: dec(r, "r")?,
        dividend_yield: dec(q, "q")?,
        volatility: dec(iv, "iv")?,
        option_type: kind_of(kind)?,
    })
}

fn perr(e: PricingError) -> PyErr {
    PyValueError::new_err(e.to_string())
}

/// Theoretical option price as a decimal string.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn bs_price(
    kind: &str,
    spot: &str,
    strike: &str,
    tau: &str,
    iv: &str,
    r: &str,
    q: &str,
    model: &str,
) -> PyResult<String> {
    let p = params(kind, spot, strike, tau, iv, r, q)?;
    let v = model_of(model)?.price(&p).map_err(perr)?;
    Ok(v.to_string())
}

/// `(price, delta, gamma, theta, vega, rho)` in Rust units, as strings.
#[pyfunction]
#[allow(clippy::too_many_arguments, clippy::type_complexity)]
fn bs_greeks(
    kind: &str,
    spot: &str,
    strike: &str,
    tau: &str,
    iv: &str,
    r: &str,
    q: &str,
    model: &str,
) -> PyResult<(String, String, String, String, String, String)> {
    let p = params(kind, spot, strike, tau, iv, r, q)?;
    let g = model_of(model)?.greeks(&p).map_err(perr)?;
    Ok((
        g.price.to_string(),
        g.delta.to_string(),
        g.gamma.to_string(),
        g.theta.to_string(),
        g.vega.to_string(),
        g.rho.to_string(),
    ))
}

/// Implied volatility as a decimal string, or `None` when the solver does not converge.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn implied_volatility(
    price: &str,
    spot: &str,
    strike: &str,
    tau: &str,
    r: &str,
    q: &str,
    kind: &str,
    model: &str,
) -> PyResult<Option<String>> {
    // Volatility is the unknown; a placeholder satisfies parameter validation.
    let p = params(kind, spot, strike, tau, "0.2", r, q)?;
    let target = dec(price, "price")?;
    match model_of(model)?.implied_volatility(&p, target) {
        Ok(v) => Ok(Some(v.to_string())),
        Err(PricingError::NotConverged) => Ok(None),
        Err(e) => Err(perr(e)),
    }
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(bs_price, m)?)?;
    m.add_function(wrap_pyfunction!(bs_greeks, m)?)?;
    m.add_function(wrap_pyfunction!(implied_volatility, m)?)?;
    Ok(())
}
