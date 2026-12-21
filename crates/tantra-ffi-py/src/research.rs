//! Research math bound into the `tantra` wheel (plan 0006 / gap 0012).
//!
//! Structured inputs and outputs cross the boundary as canonical JSON strings
//! (serde of the `tantra-core` / `tantra-research` / `tantra-risk` /
//! `tantra-ledger` types), so money stays an exact decimal string.

use chrono::NaiveDate;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyModule;
use rust_decimal::Decimal;
use serde::de::DeserializeOwned;
use tantra_core::{
    CashFlowSchedule, Currency, FeeEstimateRequest, FeeSchedulePort, Money, PositionSizingRequest,
    Price,
};
use tantra_ledger::allocation::{
    CalendarSpec, CashFlowMpoConfig, CashFlowMpoStep, HeldBook,
    multi_period_cashflow_optimize_spec, validate_covariance,
};
use tantra_market_compute::finance::india::costs::IndiaFeeSchedule;
use tantra_research::ResearchDossier;

use crate::decimal::{decimal_to_pydecimal, pydecimal_to_decimal};
use crate::error::{conversion_err, risk_refused};

const DEFAULT_SCHEDULE: &str = "india-discount-2026-04";

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct CashFlowMpoRequest {
    schedule: CashFlowSchedule,
    calendar: CalendarSpec,
    initial: HeldBook,
    steps: Vec<CashFlowMpoStep>,
    config: CashFlowMpoConfig,
}

fn parse_json<T: DeserializeOwned>(json: &str, what: &str) -> PyResult<T> {
    serde_json::from_str::<T>(json).map_err(|e| conversion_err(format!("invalid {what} JSON: {e}")))
}

fn to_json<T: serde::Serialize>(v: &T) -> PyResult<String> {
    serde_json::to_string(v).map_err(|e| conversion_err(format!("serialize failed: {e}")))
}

fn parse_date(s: &str) -> PyResult<NaiveDate> {
    NaiveDate::parse_from_str(s, "%Y-%m-%d")
        .map_err(|e| conversion_err(format!("invalid date {s:?}: {e}")))
}

fn schedule_for(name: &str) -> PyResult<IndiaFeeSchedule> {
    let sched = IndiaFeeSchedule::discount_broker_2026();
    if name != sched.schedule_id() {
        return Err(PyValueError::new_err(format!(
            "unknown fee schedule: {name}"
        )));
    }
    Ok(sched)
}

#[pyfunction]
#[pyo3(signature = (flows, terminal, currency = "INR"))]
fn xirr<'py>(
    py: Python<'py>,
    flows: Vec<(String, Bound<'py, PyAny>)>,
    terminal: (String, Bound<'py, PyAny>),
    currency: &str,
) -> PyResult<Bound<'py, PyAny>> {
    let cur: Currency = currency.parse().map_err(conversion_err)?;
    let mut parsed: Vec<(NaiveDate, Money)> = Vec::with_capacity(flows.len());
    for (d, a) in &flows {
        parsed.push((parse_date(d)?, Money::new(pydecimal_to_decimal(a)?, cur)));
    }
    let term = (
        parse_date(&terminal.0)?,
        Money::new(pydecimal_to_decimal(&terminal.1)?, cur),
    );
    let rate = py
        .detach(move || tantra_ledger::performance::xirr(&parsed, term))
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    decimal_to_pydecimal(py, rate)
}

#[pyfunction]
#[pyo3(signature = (request_json, schedule = DEFAULT_SCHEDULE))]
fn estimate_fees(request_json: &str, schedule: &str) -> PyResult<String> {
    let sched = schedule_for(schedule)?;
    let req: FeeEstimateRequest = parse_json(request_json, "FeeEstimateRequest")?;
    let out = sched
        .estimate_order_fees(&req)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&out)
}

#[pyfunction]
#[pyo3(signature = (request_json, exit_price, schedule = DEFAULT_SCHEDULE))]
fn estimate_round_trip_fees(
    request_json: &str,
    exit_price: &Bound<'_, PyAny>,
    schedule: &str,
) -> PyResult<String> {
    let sched = schedule_for(schedule)?;
    let req: FeeEstimateRequest = parse_json(request_json, "FeeEstimateRequest")?;
    let exit = Price::try_new(pydecimal_to_decimal(exit_price)?).map_err(conversion_err)?;
    let out = sched
        .estimate_round_trip_fees(&req, exit)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&out)
}

#[pyfunction]
fn calculate_position_size(request_json: &str) -> PyResult<String> {
    let req: PositionSizingRequest = parse_json(request_json, "PositionSizingRequest")?;
    let out = tantra_core::calculate_position_size(&req)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&out)
}

#[pyfunction]
#[pyo3(signature = (input_json, limits_json = None))]
fn evaluate_options_suitability(input_json: &str, limits_json: Option<&str>) -> PyResult<String> {
    let input: tantra_risk::OptionsSuitabilityInput =
        parse_json(input_json, "OptionsSuitabilityInput")?;
    let limits: tantra_risk::OptionsSuitabilityLimits = match limits_json {
        Some(j) => parse_json(j, "OptionsSuitabilityLimits")?,
        None => tantra_risk::OptionsSuitabilityLimits::default(),
    };
    let out = tantra_risk::evaluate_options_suitability(&input, &limits)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&out)
}

#[pyfunction]
#[pyo3(signature = (input_json, limits_json = None))]
fn evaluate_concentration(input_json: &str, limits_json: Option<&str>) -> PyResult<String> {
    let input: tantra_risk::ConcentrationInput = parse_json(input_json, "ConcentrationInput")?;
    let limits: tantra_risk::ConcentrationLimits = match limits_json {
        Some(j) => parse_json(j, "ConcentrationLimits")?,
        None => tantra_risk::ConcentrationLimits::default(),
    };
    match tantra_risk::evaluate_concentration(&input, &limits) {
        Ok(report) => to_json(&report),
        Err(r) => Err(risk_refused(&r)),
    }
}

#[pyfunction]
fn validate_research_dossier(dossier_json: &str) -> PyResult<String> {
    let d: ResearchDossier = parse_json(dossier_json, "ResearchDossier")?;
    to_json(&d)
}

#[pyfunction]
fn cashflow_schedule_dates(schedule_json: &str) -> PyResult<Vec<String>> {
    let s: CashFlowSchedule = parse_json(schedule_json, "CashFlowSchedule")?;
    let dates = s
        .scheduled_dates()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    Ok(dates
        .iter()
        .map(|d| d.format("%Y-%m-%d").to_string())
        .collect())
}

#[pyfunction]
fn cashflow_total_contributed<'py>(
    py: Python<'py>,
    schedule_json: &str,
) -> PyResult<Bound<'py, PyAny>> {
    let s: CashFlowSchedule = parse_json(schedule_json, "CashFlowSchedule")?;
    let total: Decimal = s
        .total_contributed()
        .map_err(|e| PyValueError::new_err(e.to_string()))?
        .amount();
    decimal_to_pydecimal(py, total)
}

#[pyfunction]
#[pyo3(signature = (request_json, schedule = DEFAULT_SCHEDULE))]
fn multi_period_cashflow_optimize(
    py: Python<'_>,
    request_json: &str,
    schedule: &str,
) -> PyResult<String> {
    let sched = schedule_for(schedule)?;
    let req: CashFlowMpoRequest = parse_json(request_json, "CashFlowMpoRequest")?;
    for (idx, step) in req.steps.iter().enumerate() {
        validate_covariance(&step.covariance, &req.config.universe)
            .map_err(|e| PyValueError::new_err(format!("step {idx}: {e}")))?;
    }
    let plan = py
        .detach(move || {
            multi_period_cashflow_optimize_spec(
                &req.schedule,
                &req.calendar,
                &req.initial,
                &req.steps,
                &sched,
                &req.config,
            )
        })
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    to_json(&plan)
}

pub(crate) fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add(
        "FEE_SCHEDULE_ID",
        IndiaFeeSchedule::discount_broker_2026().schedule_id(),
    )?;
    m.add_function(wrap_pyfunction!(xirr, m)?)?;
    m.add_function(wrap_pyfunction!(estimate_fees, m)?)?;
    m.add_function(wrap_pyfunction!(estimate_round_trip_fees, m)?)?;
    m.add_function(wrap_pyfunction!(calculate_position_size, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_options_suitability, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_concentration, m)?)?;
    m.add_function(wrap_pyfunction!(validate_research_dossier, m)?)?;
    m.add_function(wrap_pyfunction!(cashflow_schedule_dates, m)?)?;
    m.add_function(wrap_pyfunction!(cashflow_total_contributed, m)?)?;
    m.add_function(wrap_pyfunction!(multi_period_cashflow_optimize, m)?)?;
    Ok(())
}
