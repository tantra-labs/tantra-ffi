//! Deterministic code generator for the `tantra-core` wire contract.
//!
//! Produces two artifacts from the canonical [`tantra_core`] and
//! [`tantra_research`] wire types:
//!
//! 1. a combined JSON Schema document ([`domain_schema`]), and
//! 2. Python type stubs for the `tantra._tantra` extension module
//!    ([`pyi_stubs`]).
//!
//! The canonical OpenAPI 3.1 document for the runtime REST API lives in
//! `tantra-runtime/crates/tantra-runtime-server/schema/openapi.v2.json`.
//!
//! All artifacts are generated deterministically: identical inputs always
//! produce identical output, so the artifacts can be committed and diffed.
//! The pure generators (`domain_schema`, `pyi_stubs`) perform no I/O at all.
//! The single sanctioned I/O entry point is [`write_all`], which the
//! `tantra-codegen` CLI binary (`main.rs`) drives.

use std::path::{Path, PathBuf};

use serde_json::{Map, Value, json};

use tantra_core as core;
use tantra_research as research;

/// Schema version of the generated JSON Schema document, mirroring the wire
/// contract version owned by `tantra_core`.
pub const SCHEMA_VERSION: u32 = core::SCHEMA_VERSION;

/// JSON Schema dialect the generated schema document conforms to.
const JSON_SCHEMA_DRAFT: &str = "https://json-schema.org/draft/2020-12/schema";

/// Build the `definitions` map for the domain schema: one entry per canonical
/// `tantra-core` wire type, keyed by its Rust type name.
fn definitions() -> Value {
    let mut defs = Map::new();
    defs.insert(
        "OrderRequest".to_owned(),
        schema_for_type::<core::OrderRequest>(),
    );
    defs.insert("OrderAck".to_owned(), schema_for_type::<core::OrderAck>());
    defs.insert(
        "FillReport".to_owned(),
        schema_for_type::<core::FillReport>(),
    );
    defs.insert(
        "OrderEvent".to_owned(),
        schema_for_type::<core::OrderEvent>(),
    );
    defs.insert(
        "CancelRequest".to_owned(),
        schema_for_type::<core::CancelRequest>(),
    );
    defs.insert(
        "ModifyRequest".to_owned(),
        schema_for_type::<core::ModifyRequest>(),
    );
    defs.insert(
        "FeeBreakdown".to_owned(),
        schema_for_type::<core::FeeBreakdown>(),
    );
    defs.insert("Bar".to_owned(), schema_for_type::<core::Bar>());
    defs.insert("Tick".to_owned(), schema_for_type::<core::Tick>());
    defs.insert(
        "DepthLevel".to_owned(),
        schema_for_type::<core::DepthLevel>(),
    );
    defs.insert("Decision".to_owned(), schema_for_type::<core::Decision>());
    defs.insert("PriceBand".to_owned(), schema_for_type::<core::PriceBand>());
    defs.insert(
        "Instrument".to_owned(),
        schema_for_type::<core::Instrument>(),
    );
    defs.insert(
        "InstrumentId".to_owned(),
        schema_for_type::<core::InstrumentId>(),
    );
    defs.insert("Price".to_owned(), schema_for_type::<core::Price>());
    defs.insert("Quantity".to_owned(), schema_for_type::<core::Quantity>());
    defs.insert("Money".to_owned(), schema_for_type::<core::Money>());
    defs.insert(
        "PositionSizingRequest".to_owned(),
        schema_for_type::<core::PositionSizingRequest>(),
    );
    defs.insert(
        "PositionSizingResult".to_owned(),
        schema_for_type::<core::PositionSizingResult>(),
    );
    defs.insert(
        "PortfolioSnapshot".to_owned(),
        schema_for_type::<core::PortfolioSnapshot>(),
    );
    defs.insert(
        "DomainEvent".to_owned(),
        schema_for_type::<core::DomainEvent>(),
    );
    defs.insert("Sector".to_owned(), schema_for_type::<core::Sector>());
    defs.insert("Industry".to_owned(), schema_for_type::<core::Industry>());
    defs.insert("IndexId".to_owned(), schema_for_type::<core::IndexId>());
    defs.insert(
        "MarketCapBucket".to_owned(),
        schema_for_type::<core::MarketCapBucket>(),
    );
    defs.insert(
        "ClassificationFilter".to_owned(),
        schema_for_type::<research::ClassificationFilter>(),
    );
    defs.insert(
        "RelativeTo".to_owned(),
        schema_for_type::<research::RelativeTo>(),
    );
    defs.insert(
        "RelativeStat".to_owned(),
        schema_for_type::<research::RelativeStat>(),
    );
    defs.insert(
        "ScreenerScanRequest".to_owned(),
        schema_for_type::<research::ScreenerScanRequest>(),
    );
    defs.insert(
        "ScreenerScanResponse".to_owned(),
        schema_for_type::<research::ScreenerScanResponse>(),
    );
    defs.insert(
        "ScreenerFilterGroup".to_owned(),
        schema_for_type::<research::ScreenerFilterGroup>(),
    );
    defs.insert(
        "ScreenerFilterPredicate".to_owned(),
        schema_for_type::<research::ScreenerFilterPredicate>(),
    );
    defs.insert(
        "MetricDefinition".to_owned(),
        schema_for_type::<research::MetricDefinition>(),
    );
    // v12 verifiable-research contracts (plan 0006 / gap 0012, root plan 0024).
    defs.insert(
        "ResearchDossier".to_owned(),
        schema_for_type::<research::ResearchDossier>(),
    );
    defs.insert(
        "VerificationReceipt".to_owned(),
        schema_for_type::<research::VerificationReceipt>(),
    );
    defs.insert(
        "PortfolioImpactDelta".to_owned(),
        schema_for_type::<research::PortfolioImpactDelta>(),
    );
    defs.insert(
        "PayoffCurveSpec".to_owned(),
        schema_for_type::<research::PayoffCurveSpec>(),
    );
    defs.insert(
        "CandidateTradeSpec".to_owned(),
        schema_for_type::<research::CandidateTradeSpec>(),
    );
    defs.insert(
        "CashFlowProjectionSummary".to_owned(),
        schema_for_type::<research::CashFlowProjectionSummary>(),
    );
    defs.insert(
        "CashFlowSchedule".to_owned(),
        schema_for_type::<core::CashFlowSchedule>(),
    );
    defs.insert(
        "CashFlowEvent".to_owned(),
        schema_for_type::<core::CashFlowEvent>(),
    );
    defs.insert(
        "OptionsCapitalCheck".to_owned(),
        schema_for_type::<core::OptionsCapitalCheck>(),
    );
    defs.insert(
        "FeeEstimateRequest".to_owned(),
        schema_for_type::<core::FeeEstimateRequest>(),
    );
    Value::Object(defs)
}

/// Serialize the schemars root schema of `T` to a `serde_json::Value`.
///
/// Serializing a `RootSchema` cannot fail, so the `unwrap` is infallible.
fn schema_for_type<T: schemars::JsonSchema>() -> Value {
    serde_json::to_value(schemars::schema_for!(T)).expect("serializing a RootSchema cannot fail")
}

/// Combined JSON Schema document for the `tantra-core` wire contract.
pub fn domain_schema() -> Value {
    json!({
        "$schema": JSON_SCHEMA_DRAFT,
        "title": "tantra-core wire schema",
        "description": "Generated deterministically by tantra-ffi-codegen; do not edit by hand.",
        "version": core::SCHEMA_VERSION as u64,
        "definitions": definitions(),
    })
}

/// Python type stubs for the `tantra._tantra` extension module.
///
/// This string is a contract: the Python SDK and the integration tests depend
/// on its exact contents. Do not reformat it.
pub fn pyi_stubs() -> String {
    let base = r###"# Generated deterministically by tantra-ffi-codegen. Do not edit by hand.
# Type stubs for the `tantra._tantra` extension module (Tier 4, PyO3 ABI3).
import os
from decimal import Decimal
from typing import Any

__version__: str
SCHEMA_VERSION: int
API_VERSION: str

class TantraError(Exception): ...

class RiskRefused(TantraError):
    rule: str
    code: str
    context: dict[str, Any]

class ConversionError(TantraError, ValueError): ...

class Price:
    def __init__(self, value: Decimal | str) -> None: ...
    @property
    def value(self) -> Decimal: ...
    def to_str(self) -> str: ...
    def is_positive(self) -> bool: ...
    def is_tick_aligned(self, tick: Decimal | str) -> bool: ...
    def __eq__(self, other: object) -> bool: ...

class Quantity:
    def __init__(self, value: Decimal | str) -> None: ...
    @property
    def value(self) -> Decimal: ...
    def to_str(self) -> str: ...
    def is_positive(self) -> bool: ...
    def is_lot_multiple(self, lot_size: int) -> bool: ...
    def __eq__(self, other: object) -> bool: ...

class Currency:
    def __init__(self, code: str) -> None: ...
    @property
    def code(self) -> str: ...
    @staticmethod
    def from_code(code: str) -> Currency: ...

class Exchange:
    def __init__(self, code: str) -> None: ...
    @property
    def code(self) -> str: ...
    @property
    def name(self) -> str: ...
    @staticmethod
    def from_code(code: str) -> Exchange: ...

class InstrumentId:
    def __init__(self, exchange: str, symbol: str, token: str | None = None, isin: str | None = None) -> None: ...
    @property
    def exchange(self) -> str: ...
    @property
    def symbol(self) -> str: ...
    @property
    def token(self) -> str | None: ...
    @property
    def isin(self) -> str | None: ...
    def to_str(self) -> str: ...
    @staticmethod
    def from_str(s: str) -> InstrumentId: ...
    def __eq__(self, other: object) -> bool: ...

class OrderSide:
    def __init__(self, code: str) -> None: ...
    @property
    def code(self) -> str: ...
    def opposite(self) -> OrderSide: ...

class TimeInForce:
    def __init__(self, code: str) -> None: ...
    @property
    def code(self) -> str: ...

class OrderStatus:
    def __init__(self, code: str) -> None: ...
    @property
    def code(self) -> str: ...
    @staticmethod
    def from_code(code: str) -> OrderStatus: ...

class DepthLevel:
    def __init__(self, price: Decimal | str, quantity: Decimal | str, orders_count: int | None = None) -> None: ...
    @property
    def price(self) -> Decimal: ...
    @property
    def quantity(self) -> Decimal: ...
    @property
    def orders_count(self) -> int | None: ...

class Bar:
    def __init__(self, instrument: InstrumentId, open: Decimal | str, high: Decimal | str, low: Decimal | str, close: Decimal | str, volume: Decimal | str, timestamp: str, interval: str | None = None) -> None: ...
    @property
    def instrument(self) -> InstrumentId: ...
    @property
    def interval(self) -> str: ...
    @property
    def open(self) -> Decimal: ...
    @property
    def high(self) -> Decimal: ...
    @property
    def low(self) -> Decimal: ...
    @property
    def close(self) -> Decimal: ...
    @property
    def volume(self) -> Decimal: ...
    @property
    def timestamp(self) -> str: ...
    def to_dict(self) -> dict[str, Any]: ...

class Tick:
    def __init__(self, kind: str) -> None: ...
    @property
    def kind(self) -> str: ...
    @staticmethod
    def ltp(instrument: InstrumentId, price: Decimal | str, volume: Decimal | str, exchange_ts: str, receive_ts: str) -> Tick: ...
    @staticmethod
    def quote(instrument: InstrumentId, bid: Decimal | str, ask: Decimal | str, bid_qty: Decimal | str, ask_qty: Decimal | str, last_price: Decimal | str | None = None, exchange_ts: str = "", receive_ts: str = "") -> Tick: ...
    def to_dict(self) -> dict[str, Any]: ...

class OrderRequest:
    def __init__(self, instrument: InstrumentId, side: OrderSide, order_type: str, quantity: Decimal | str, algo_id: str, *, client_order_id: str | None = None, limit_price: Decimal | str | None = None, trigger_price: Decimal | str | None = None, tif: str = "DAY", tag: str | None = None, product: str | None = None) -> None: ...
    @property
    def client_order_id(self) -> str: ...
    @property
    def instrument(self) -> InstrumentId: ...
    @property
    def side(self) -> OrderSide: ...
    @property
    def order_type(self) -> str: ...
    @property
    def quantity(self) -> Decimal: ...
    @property
    def limit_price(self) -> Decimal | None: ...
    @property
    def tif(self) -> str: ...
    @property
    def algo_id(self) -> str: ...
    @property
    def tag(self) -> str | None: ...
    @property
    def product(self) -> str: ...
    def to_dict(self) -> dict[str, Any]: ...

class OrderAck:
    def __init__(self, order_id: str, client_order_id: str, status: OrderStatus, timestamp: str) -> None: ...
    @property
    def order_id(self) -> str: ...
    @property
    def client_order_id(self) -> str: ...
    @property
    def status(self) -> str: ...
    @property
    def timestamp(self) -> str: ...
    def to_dict(self) -> dict[str, Any]: ...

class FillReport:
    def __init__(self, fill_id: str, order_id: str, client_order_id: str, instrument: InstrumentId, side: OrderSide, price: Decimal | str, quantity: Decimal | str, algo_id: str, timestamp: str, *, product: str | None = None) -> None: ...
    @property
    def fill_id(self) -> str: ...
    @property
    def order_id(self) -> str: ...
    @property
    def client_order_id(self) -> str: ...
    @property
    def instrument(self) -> InstrumentId: ...
    @property
    def side(self) -> OrderSide: ...
    @property
    def price(self) -> Decimal: ...
    @property
    def quantity(self) -> Decimal: ...
    @property
    def algo_id(self) -> str: ...
    @property
    def timestamp(self) -> str: ...
    @property
    def product(self) -> str: ...
    def to_dict(self) -> dict[str, Any]: ...

class OrderEvent:
    @property
    def kind(self) -> str: ...
    @property
    def payload(self) -> dict[str, Any]: ...
    @property
    def order_id(self) -> str | None: ...

class PaperExchange:
    def __init__(self, initial_cash: Decimal | str, *, seed: int | None = None) -> None: ...
    def place_order(self, order: OrderRequest, ts_iso: str = "", gtd_until: str | None = None) -> str: ...
    def cancel_order(self, broker_order_id: str, ts_iso: str = "") -> None: ...
    def amend_order(self, broker_order_id: str, limit_price: Decimal | str | None = None, quantity: Decimal | str | None = None, ts_iso: str = "") -> None: ...
    def feed_bar(self, bar: Bar) -> None: ...
    def feed_tick(self, tick: Tick) -> None: ...
    def advance_to(self, ts_iso: str = "") -> None: ...
    def set_market_price(self, instrument: InstrumentId, price: Decimal | str) -> None: ...
    def fills(self) -> list[FillReport]: ...
    def events(self) -> list[dict[str, Any]]: ...
    def positions(self) -> dict[str, Decimal]: ...
    def cash(self) -> Decimal: ...
    def equity(self) -> Decimal: ...
    def depth(self, instrument: InstrumentId) -> tuple[Decimal | None, Decimal | None] | None: ...
    def order(self, broker_order_id: str) -> dict[str, Any]: ...

class Decision:
    @staticmethod
    def from_json(s: str) -> Decision: ...
    @property
    def action(self) -> str: ...
    def to_dict(self) -> dict[str, Any]: ...

class RiskLimits:
    def __init__(self) -> None: ...
    @staticmethod
    def from_dict(d: dict[str, Any]) -> RiskLimits: ...
    def __eq__(self, other: object) -> bool: ...

class RiskEngine:
    def __init__(self, limits: RiskLimits | None = ...) -> None: ...
    def register_algo(self, algo_id: str, operator: str, ts_iso: str) -> None: ...
    def is_algo_registered(self, algo_id: str) -> bool: ...
    def suspend_algo(self, algo_id: str, reason: str, operator: str, ts_iso: str) -> None: ...
    def reactivate_algo(self, algo_id: str, operator: str, ts_iso: str) -> None: ...
    def unregister_algo(self, algo_id: str, operator: str, ts_iso: str) -> None: ...
    def halt_global(self, reason: str, ts_iso: str) -> None: ...
    def resume_global(self, operator: str, ts_iso: str) -> None: ...
    def resume_limit_halts(self, operator: str, ts_iso: str) -> None: ...
    def set_reduce_only(self, operator: str, ts_iso: str) -> None: ...
    def is_halted(self) -> bool: ...
    def global_state(self) -> str: ...
    def set_price_band(self, instrument: InstrumentId, lower: Decimal | str, upper: Decimal | str, reference: Decimal | str) -> None: ...
    def check_order(self, order: OrderRequest, ts_iso: str | None = None) -> None: ...
    def check_order_fast(self, algo_id: str, instrument: InstrumentId, side: OrderSide, quantity: Decimal | str, limit_price: Decimal | str | None = None, ts_iso: str | None = None) -> None: ...
    def check_decision(self, decision_json: str, ts_iso: str | None = None) -> None: ...
    def record_fill(self, fill: FillReport) -> None: ...
    def otr_for_algo(self, algo_id: str, ts_iso: str | None = None) -> str | None: ...
    def total_refusals(self) -> int: ...
    def turnover_for_algo(self, algo_id: str) -> str: ...

class InprocRuntime:
    def __init__(self, data_dir: str | os.PathLike[str], *, journals_dir: str | os.PathLike[str] | None = None, profiles_dir: str | os.PathLike[str] | None = None, portfolios_dir: str | os.PathLike[str] | None = None, tokens_file: str | os.PathLike[str] | None = None) -> None: ...
    def request(self, method: str, path: str, headers: list[tuple[str, str]], body: bytes | None) -> tuple[int, bytes]: ...
    def close(self) -> None: ...

class RunSummary:
    @property
    def processed(self) -> int: ...

class StrategyRunner:
    def __init__(self, strategy: object, algo_id: str) -> None: ...
    @property
    def algo_id(self) -> str: ...
    def register_algo(self, algo_id: str) -> None: ...
    def halt_global(self, reason: str, ts_iso: str) -> None: ...
    def resume_global(self, operator: str, ts_iso: str) -> None: ...
    def set_reduce_only(self, operator: str, ts_iso: str) -> None: ...
    def is_halted(self) -> bool: ...
    def set_price_band(self, instrument: InstrumentId, lower: Decimal | str, upper: Decimal | str, reference: Decimal | str) -> None: ...
    def submit_order(self, order: OrderRequest, ts_iso: str, fill_price: Decimal | str | None = None) -> OrderAck: ...
    def check_order(self, order: OrderRequest, ts_iso: str) -> None: ...
    def run_bars(self, bars: list[Bar], timeout_s: float | None = None) -> RunSummary: ...
    def run_ticks(self, ticks: list[Tick], timeout_s: float | None = None) -> RunSummary: ...

def now_iso() -> str: ...
def bars_to_stream(bars: list[Bar]) -> object: ...
def ticks_to_stream(ticks: list[Tick]) -> object: ...
def stream_capsule_name() -> str: ...
FEE_SCHEDULE_ID: str
def xirr(flows: list[tuple[str, Decimal | str | int]], terminal: tuple[str, Decimal | str | int], currency: str = "INR") -> Decimal: ...
def estimate_fees(request_json: str, schedule: str = "india-discount-2026-04") -> str: ...
def estimate_round_trip_fees(request_json: str, exit_price: Decimal | str | int, schedule: str = "india-discount-2026-04") -> str: ...
def calculate_position_size(request_json: str) -> str: ...
def evaluate_options_suitability(input_json: str, limits_json: str | None = None) -> str: ...
def evaluate_concentration(input_json: str, limits_json: str | None = None) -> str: ...
def validate_research_dossier(dossier_json: str) -> str: ...
def cashflow_schedule_dates(schedule_json: str) -> list[str]: ...
def cashflow_total_contributed(schedule_json: str) -> Decimal: ...
def multi_period_cashflow_optimize(request_json: str, schedule: str = "india-discount-2026-04") -> str: ...
def curve_metrics(values: list[str], periods_per_year: str) -> tuple[str, str]: ...
def bs_price(kind: str, spot: str, strike: str, tau: str, iv: str, r: str, q: str, model: str) -> str: ...
def bs_greeks(kind: str, spot: str, strike: str, tau: str, iv: str, r: str, q: str, model: str) -> tuple[str, str, str, str, str, str]: ...
def implied_volatility(price: str, spot: str, strike: str, tau: str, r: str, q: str, kind: str, model: str) -> str | None: ...
def position_apply_fill(side: str, quantity: str, avg_price: str, fill_side: str, fill_qty: str, fill_px: str) -> tuple[str, str, str, str]: ...
"###
    .to_owned();
    let mut out = base;
    for cls in RUST_INDICATORS {
        out.push_str(&format!(
            "\nclass {cls}:\n    def __init__(self, *args: Any, **kwargs: Any) -> None: ...\n    def update(self, *args: Any, **kwargs: Any) -> Any: ...\n"
        ));
    }
    out
}

const RUST_INDICATORS: &[&str] = &[
    "RustAccumulationDistribution",
    "RustAdrPct",
    "RustAdvanceDeclineLine",
    "RustAdx",
    "RustAlma",
    "RustAroon",
    "RustAtr",
    "RustAwesomeOscillator",
    "RustBeta",
    "RustBollinger",
    "RustBollingerBandwidth",
    "RustBollingerPercentB",
    "RustCci",
    "RustChaikinMoneyFlow",
    "RustChaikinOscillator",
    "RustChaikinVolatility",
    "RustChandeKrollStop",
    "RustChandelier",
    "RustChoppinessIndex",
    "RustCmo",
    "RustConnorsRsi",
    "RustCoppockCurve",
    "RustCorrelation",
    "RustCovariance",
    "RustCpr",
    "RustDema",
    "RustDonchian",
    "RustEaseOfMovement",
    "RustElderRay",
    "RustEma",
    "RustEnvelope",
    "RustFibonacciRetracement",
    "RustFisher",
    "RustForceIndex",
    "RustHistoricalVolatility",
    "RustHullMa",
    "RustHurstExponent",
    "RustIchimoku",
    "RustKama",
    "RustKdj",
    "RustKeltner",
    "RustKlingerOscillator",
    "RustKst",
    "RustLinearRegression",
    "RustLsma",
    "RustMacd",
    "RustMassIndex",
    "RustMcClellanOscillator",
    "RustMcGinleyDynamic",
    "RustMfi",
    "RustMomentum",
    "RustObv",
    "RustParabolicSar",
    "RustPivotPoints",
    "RustPriceVolumeTrend",
    "RustPutCallRatio",
    "RustRelativeVigorIndex",
    "RustRma",
    "RustRoc",
    "RustRsi",
    "RustSma",
    "RustStandardDeviation",
    "RustStochRsi",
    "RustStochastic",
    "RustSupertrend",
    "RustTema",
    "RustTrin",
    "RustTrix",
    "RustTsi",
    "RustUltimateOscillator",
    "RustUpDownVolumeRatio",
    "RustVolatilityStop",
    "RustVolumeOscillator",
    "RustVortex",
    "RustVwap",
    "RustVwma",
    "RustWilliamsFractals",
    "RustWilliamsR",
    "RustWma",
    "RustZScore",
];

/// Write both generated artifacts (`domain_schema.json` and `_tantra.pyi`) to disk.
///
/// `out_dir` receives `domain_schema.json`; `pyi_out` receives `_tantra.pyi`.
/// (The canonical OpenAPI document lives in
/// `tantra-runtime/crates/tantra-runtime-server/schema/openapi.v2.json`.)
/// Both directories are created (recursively) if missing. Returns the paths of
/// the written files, in a stable order.
pub fn write_all(out_dir: &Path, pyi_out: &Path) -> std::io::Result<Vec<PathBuf>> {
    std::fs::create_dir_all(out_dir)?;
    std::fs::create_dir_all(pyi_out)?;

    let schema_path = out_dir.join("domain_schema.json");
    std::fs::write(&schema_path, pretty_json(&domain_schema()))?;

    let pyi_path = pyi_out.join("_tantra.pyi");
    std::fs::write(&pyi_path, pyi_stubs())?;

    Ok(vec![schema_path, pyi_path])
}

/// Serialize a `Value` as pretty JSON with two-space indentation and a
/// trailing newline.
fn pretty_json(value: &Value) -> String {
    let mut text = serde_json::to_string_pretty(value).expect("serializing a Value cannot fail");
    text.push('\n');
    text
}
