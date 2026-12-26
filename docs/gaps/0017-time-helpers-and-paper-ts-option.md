# 0017 — Unified `tantra.time` naive-datetime guard and `Option<&str>` `ts_iso` in `PaperExchange`

- **Severity**: low
- **Source**: Remaining R4 item from retired `tantra-ffi` plan `0005`

## Gap

1. `crates/tantra-ffi-py/src/paper.rs` (and `crates/tantra-ffi-codegen/src/lib.rs`) use `ts_iso: &str = ""` as an empty-string sentinel on `place_order`, `cancel_order`, `amend_order`, and `advance_to` instead of `Option<&str>` (`ts_iso: str | None = None`).
2. Time conversion helpers are duplicated across `python/tantra/{session.py, display.py, paper/__init__.py, backtest/l2_sim.py}` without a shared `tantra.time` module rejecting naive datetimes unless an explicit timezone is passed.

## Exit Criteria

- `PaperExchange` methods accept `Option<&str>` (`None` default) in Rust and `_tantra.pyi`.
- Shared `tantra.time` helpers (`to_utc`, `ts_ns_to_dt`, `dt_to_ns`) rejecting naive datetimes without explicit `assume_tz`.
