//! Parity vectors for the pre-trade risk gate (gap 0006, risk part).
//!
//! The cases run against `tantra_risk::RiskEngine` directly and are serialised to
//! `python/tests/golden/risk_golden.json`; the Python suite replays the same file
//! through the native `tantra.risk.RiskEngine` facade. Regenerate with
//! `TANTRA_REGEN_GOLDEN=1` (the file is never hand-written).

use std::path::PathBuf;
use std::str::FromStr;

use chrono::{DateTime, Utc};
use serde_json::{Value, json};
use tantra_core::rust_decimal::Decimal;
use tantra_core::uuid::Uuid;
use tantra_core::{
    Exchange, InstrumentId, OrderRequest, OrderSide, OrderType, Price, PriceBand, Quantity,
};
use tantra_risk::{OperatorId, OtrConfig, RiskEngine, RiskLimits};

const TS: &str = "2026-11-05T09:30:00+05:30";
const ALGO: &str = "algo-1";

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn golden_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../python/tests/golden/risk_golden.json")
}

fn dec(s: &str) -> Result<Decimal, Box<dyn std::error::Error>> {
    Ok(Decimal::from_str(s)?)
}

fn step(op: &str) -> Value {
    json!({ "op": op })
}

fn case(name: &str, setup: Vec<Value>, side: &str, price: &str, algo: &str) -> Value {
    json!({
        "name": name,
        "setup": setup,
        "order": {
            "symbol": "NSE:RELIANCE",
            "side": side,
            "quantity": "10",
            "limit_price": price,
            "algo_id": algo,
        },
    })
}

/// Case with custom engine limits and a sequence of orders (`[quantity, seconds offset]`).
fn seq_case(name: &str, limits: Value, orders: &[(&str, i64)]) -> Value {
    let orders: Vec<Value> = orders
        .iter()
        .map(|(q, t)| json!({ "quantity": q, "offset_s": t }))
        .collect();
    json!({
        "name": name,
        "limits": limits,
        "setup": [algo_step()],
        "order": {
            "symbol": "NSE:RELIANCE",
            "side": "BUY",
            "limit_price": "2450.00",
            "algo_id": ALGO,
        },
        "orders": orders,
    })
}

fn otr_orders() -> Vec<(&'static str, i64)> {
    (0..70).map(|i| ("1", i)).collect()
}

fn band() -> Value {
    json!({
        "op": "price_band",
        "symbol": "NSE:RELIANCE",
        "lower": "2400.00",
        "upper": "2500.00",
        "reference": "2450.00",
    })
}

fn algo_step() -> Value {
    json!({ "op": "register_algo", "algo_id": ALGO })
}

fn cases() -> Vec<Value> {
    vec![
        case(
            "registered_algo_buy_passes",
            vec![algo_step()],
            "BUY",
            "2450.00",
            ALGO,
        ),
        case("unregistered_algo_refused", vec![], "BUY", "2450.00", ALGO),
        case(
            "other_algo_unregistered_refused",
            vec![algo_step()],
            "BUY",
            "2450.00",
            "algo-2",
        ),
        case(
            "global_halt_refuses",
            vec![algo_step(), step("halt_global")],
            "BUY",
            "2450.00",
            ALGO,
        ),
        case(
            "reduce_only_buy_refused",
            vec![algo_step(), step("set_reduce_only")],
            "BUY",
            "2450.00",
            ALGO,
        ),
        case(
            "reduce_only_sell_passes",
            vec![algo_step(), step("set_reduce_only")],
            "SELL",
            "2450.00",
            ALGO,
        ),
        case(
            "price_band_inside_passes",
            vec![algo_step(), band()],
            "BUY",
            "2450.00",
            ALGO,
        ),
        case(
            "price_band_above_refused",
            vec![algo_step(), band()],
            "BUY",
            "2600.00",
            ALGO,
        ),
        case(
            "price_band_below_refused",
            vec![algo_step(), band()],
            "SELL",
            "2300.00",
            ALGO,
        ),
        seq_case(
            "order_rate_limit_third_order_refused",
            json!({ "order_rate_limit": { "max_orders": 2, "window_ms": 60000 } }),
            &[("1", 0), ("1", 1), ("1", 2)],
        ),
        seq_case(
            "freeze_limit_exceeded_refused",
            json!({ "freeze_limits": { "NSE:RELIANCE": "15" } }),
            &[("10", 0), ("20", 1)],
        ),
        seq_case("otr_breaker_trips_without_fills", json!({}), &otr_orders()),
    ]
}

fn build_order(order: &Value) -> Result<OrderRequest, Box<dyn std::error::Error>> {
    let field = |k: &str| order[k].as_str().ok_or_else(|| format!("missing {k}"));
    let side = match field("side")? {
        "BUY" => OrderSide::Buy,
        _ => OrderSide::Sell,
    };
    Ok(OrderRequest::with_id(
        Uuid::nil(),
        InstrumentId::try_new(Exchange::Nse, field("symbol")?.trim_start_matches("NSE:"))?,
        side,
        OrderType::Limit(Price::try_new(dec(field("limit_price")?)?)?),
        Quantity::try_new(dec(field("quantity")?)?)?,
        field("algo_id")?,
    ))
}

fn outcome(engine: &mut RiskEngine, order: &OrderRequest, now: DateTime<Utc>) -> Value {
    match engine.check_order(order, now) {
        Ok(()) => json!({ "approved": true, "rule": Value::Null }),
        Err(r) => json!({ "approved": false, "rule": r.rule() }),
    }
}

fn evaluate(mut case: Value) -> Result<Value, Box<dyn std::error::Error>> {
    let base = DateTime::parse_from_rfc3339(TS)?;
    let now: DateTime<Utc> = base.with_timezone(&Utc);
    let mut engine = match case.get("limits") {
        Some(l) => RiskEngine::new(
            serde_json::from_value::<RiskLimits>(l.clone())?,
            OtrConfig::default(),
        ),
        None => RiskEngine::default(),
    };
    let steps = case["setup"].as_array().cloned().unwrap_or_default();
    for s in &steps {
        match s["op"].as_str().unwrap_or_default() {
            "register_algo" => {
                let id = s["algo_id"].as_str().unwrap_or_default();
                let _ = engine.register_algo_by(
                    &OperatorId::service("golden"),
                    &tantra_core::AlgoId::new(id),
                    now,
                );
            }
            "halt_global" => engine.halt_global("golden", now),
            "set_reduce_only" => {
                let _ = engine.set_reduce_only_by(&OperatorId::service("golden"), now);
            }
            "price_band" => {
                let p = |k: &str| -> Result<Price, Box<dyn std::error::Error>> {
                    Ok(Price::try_new(dec(s[k].as_str().unwrap_or_default())?)?)
                };
                let b = PriceBand::try_new(p("lower")?, p("upper")?, p("reference")?)?;
                engine.set_price_band(InstrumentId::try_new(Exchange::Nse, "RELIANCE")?, b);
            }
            other => return Err(format!("unknown setup op {other}").into()),
        }
    }
    if let Some(orders) = case["orders"].as_array().cloned() {
        let mut results = Vec::new();
        for o in &orders {
            let mut full = case["order"].clone();
            full["quantity"] = o["quantity"].clone();
            let offset = o["offset_s"].as_i64().ok_or("missing offset_s")?;
            let at = base + chrono::Duration::seconds(offset);
            let mut res = outcome(&mut engine, &build_order(&full)?, at.with_timezone(&Utc));
            res["ts"] = Value::String(at.to_rfc3339());
            results.push(res);
        }
        case["results"] = Value::Array(results);
        return Ok(case);
    }
    let order = build_order(&case["order"])?;
    let res = outcome(&mut engine, &order, now);
    case["approved"] = res["approved"].clone();
    case["rule"] = res["rule"].clone();
    Ok(case)
}

#[test]
fn risk_golden_matches_rust_engine() -> TestResult {
    let mut out = Vec::new();
    for c in cases() {
        out.push(evaluate(c)?);
    }
    let mut text = serde_json::to_string_pretty(&Value::Array(out))?;
    text.push('\n');
    let path = golden_path();
    if std::env::var("TANTRA_REGEN_GOLDEN").as_deref() == Ok("1") {
        std::fs::write(&path, &text)?;
        return Ok(());
    }
    let committed = std::fs::read_to_string(&path)?;
    assert_eq!(
        committed, text,
        "risk golden drifted; regenerate with TANTRA_REGEN_GOLDEN=1"
    );
    Ok(())
}
