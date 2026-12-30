//! Cross-crate domain golden vector generator & parity gate (gap 0006).
//!
//! Exercises the canonical Rust crates (`tantra-core`, `tantra-ledger`)
//! and writes/verifies `python/tests/golden/domain_golden.json`.
//! Regenerate with `TANTRA_REGEN_GOLDEN=1 cargo test -p tantra-ffi-py --test domain_golden --profile prod`.

use std::path::PathBuf;

use chrono::{DateTime, Utc};
use rust_decimal::Decimal;
use serde_json::{Value, json};
use tantra_core::analytics::stats::{max_drawdown_fraction, sharpe_or_zero};
use tantra_core::{
    Currency, Exchange, InstrumentId, Money, OrderSide, PositionSide, PositionSizingRequest, Price,
    Quantity, RiskBudget, SizingMethod, calculate_position_size,
};
use tantra_ledger::portfolio::AccountState;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn golden_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../python/tests/golden/domain_golden.json")
}

fn sizing_vector() -> Result<Value, Box<dyn std::error::Error>> {
    let equity = Money::inr(Decimal::new(100_000, 0));
    let req = PositionSizingRequest {
        instrument: InstrumentId::try_new(Exchange::Nse, "RELIANCE")?,
        side: PositionSide::Long,
        entry_price: Price::try_new(Decimal::new(250, 0))?,
        stop_loss: Some(Price::try_new(Decimal::new(240, 0))?),
        current_volatility: None,
        account_equity: equity,
        risk_budget: RiskBudget::new(equity, Decimal::new(2, 2), Quantity::from_u64(1)),
        sizing_method: SizingMethod::FixedFractional {
            risk_pct: Decimal::new(2, 2),
        },
        adv20: None,
        stop_invalidation: None,
    };
    let res = calculate_position_size(&req)?;
    Ok(json!({
        "request": serde_json::to_value(&req)?,
        "expected": serde_json::to_value(&res)?,
    }))
}

fn portfolio_vector() -> Result<Value, Box<dyn std::error::Error>> {
    let inst = InstrumentId::try_new(Exchange::Nse, "RELIANCE")?;
    let mut acct = AccountState::new(Currency::Inr, vec![]);
    let ts = DateTime::<Utc>::UNIX_EPOCH;
    let p1 = acct.apply_position_fill(
        &inst,
        OrderSide::Buy,
        Quantity::from_u64(10),
        Price::try_new(Decimal::new(100, 0))?,
        ts,
    )?;
    let p2 = acct.apply_position_fill(
        &inst,
        OrderSide::Sell,
        Quantity::from_u64(4),
        Price::try_new(Decimal::new(120, 0))?,
        ts,
    )?;
    let p3 = acct.apply_position_fill(
        &inst,
        OrderSide::Sell,
        Quantity::from_u64(10),
        Price::try_new(Decimal::new(110, 0))?,
        ts,
    )?;
    let pos = &acct.positions[0];
    Ok(json!({
        "realized_deltas": [
            p1.amount().normalize().to_string(),
            p2.amount().normalize().to_string(),
            p3.amount().normalize().to_string(),
        ],
        "final_side": format!("{:?}", pos.side).to_lowercase(),
        "final_quantity": pos.quantity.value().normalize().to_string(),
        "final_avg_price": pos.entry_price.value().normalize().to_string(),
    }))
}

fn analytics_vector() -> Value {
    let curve = [
        Decimal::new(1000, 0),
        Decimal::new(1100, 0),
        Decimal::new(990, 0),
        Decimal::new(1089, 0),
    ];
    let returns: Vec<Decimal> = curve
        .windows(2)
        .map(|w| w[1] / w[0] - Decimal::ONE)
        .collect();
    let ppy = Decimal::new(252, 0);
    json!({
        "curve": curve.iter().map(|d| d.to_string()).collect::<Vec<_>>(),
        "periods_per_year": "252",
        "sharpe": sharpe_or_zero(&returns, ppy).normalize().to_string(),
        "max_drawdown": max_drawdown_fraction(&returns).normalize().to_string(),
    })
}

#[test]
fn domain_golden_matches_rust_crates() -> TestResult {
    let doc = json!({
        "sizing": sizing_vector()?,
        "portfolio": portfolio_vector()?,
        "analytics": analytics_vector(),
    });
    let mut text = serde_json::to_string_pretty(&doc)?;
    text.push('\n');
    let path = golden_path();
    if std::env::var("TANTRA_REGEN_GOLDEN").as_deref() == Ok("1") {
        std::fs::write(&path, &text)?;
        return Ok(());
    }
    let committed = std::fs::read_to_string(&path)?;
    assert_eq!(
        committed, text,
        "domain golden drifted; regenerate with TANTRA_REGEN_GOLDEN=1"
    );
    Ok(())
}
