//! Stateless single-position fill math delegated to the Rust ledger.
//!
//! `Position.apply_fill` in Python holds one position per instrument; the math
//! is `tantra_ledger::portfolio::AccountState::apply_position_fill` (the
//! reference). We seed a throwaway one-instrument account from the caller's
//! state, apply the fill at a fixed injected timestamp (no clock), and read the
//! result back. The placeholder instrument is irrelevant: the math is
//! single-instrument.

use chrono::{DateTime, Utc};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rust_decimal::Decimal;
use std::str::FromStr;
use tantra_core::{Currency, Exchange, InstrumentId, OrderSide, PositionSide, Price, Quantity};
use tantra_ledger::portfolio::{AccountState, HeldPosition};

fn dec(s: &str, what: &str) -> PyResult<Decimal> {
    Decimal::from_str(s).map_err(|e| PyValueError::new_err(format!("invalid {what}: {e}")))
}

fn side_of(s: &str) -> PyResult<PositionSide> {
    match s {
        "long" => Ok(PositionSide::Long),
        "short" => Ok(PositionSide::Short),
        other => Err(PyValueError::new_err(format!("invalid side {other:?}"))),
    }
}

/// Apply one fill. Returns `(side, quantity, avg_price, realized_delta)` as
/// strings (`side` is `"long"`/`"short"`).
#[pyfunction]
fn position_apply_fill(
    side: &str,
    quantity: &str,
    avg_price: &str,
    fill_side: &str,
    fill_qty: &str,
    fill_px: &str,
) -> PyResult<(String, String, String, String)> {
    let bad = |what: &str| PyValueError::new_err(format!("invalid {what}"));
    let inst = InstrumentId::try_new(Exchange::Nse, "POSITION")
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let qty = Quantity::try_new(dec(quantity, "quantity")?).map_err(|_| bad("quantity"))?;
    let entry = Price::try_new(dec(avg_price, "avg_price")?).map_err(|_| bad("avg_price"))?;
    // The injected timestamp and its date: the returned tuple carries no date,
    // so neither changes the result (ledger gap 0020: no default entry date).
    let at = DateTime::<Utc>::UNIX_EPOCH;
    let held = HeldPosition::new(inst.clone(), side_of(side)?, qty, entry, at.date_naive());
    let mut acct = AccountState::new(Currency::Inr, vec![held]);
    let order_side = match side_of(fill_side)? {
        PositionSide::Long => OrderSide::Buy,
        PositionSide::Short => OrderSide::Sell,
    };
    let fq = Quantity::try_new(dec(fill_qty, "fill_qty")?).map_err(|_| bad("fill_qty"))?;
    let fp = Price::try_new(dec(fill_px, "fill_px")?).map_err(|_| bad("fill_px"))?;
    let pnl = acct
        .apply_position_fill(&inst, order_side, fq, fp, at)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let p = &acct.positions[0];
    let side_out = match p.side {
        PositionSide::Long => "long",
        PositionSide::Short => "short",
    };
    Ok((
        side_out.to_string(),
        p.quantity.value().to_string(),
        p.entry_price.value().to_string(),
        pnl.amount().to_string(),
    ))
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(position_apply_fill, m)?)?;
    Ok(())
}
