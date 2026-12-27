# Plans Index — `tantra-ffi`

Per workspace rule `.agents/rules/gap-tracking.md`:
- Gaps are individual features (`docs/gaps/XXXX-*.md`).
- Plans are collections of gaps (`docs/plans/XXXX-*.md`).
- When implemented, plan documents are cleaned up from `docs/plans/` and recorded in this index.

## Active Plans

| # | Title | Target Scope | Status |
|---|-------|--------------|--------|

## Implemented Plans

| # | Title | Target Scope | Implemented In |
|---|-------|--------------|----------------|
| 0004 | Trade Planner Python Bindings (`tantra.trade_plan`) | `tantra-ffi-py`, `tantra-ffi-codegen`, `python/tantra/trade_plan.py` | Implemented 2026-12-27 (root plan 0027 step 34): `PyTradeManager`, `list_trade_plan_presets`, `trade_plan_preset_json`, `plan_trade_json`, `analyze_chart_patterns_json`, `_tantra.pyi` stub sync, `python/tantra/trade_plan.py`, `test_trade_plan_parity.py` + `test_stub_matches_native.py` (6/6), `maturin develop --profile prod`. |
| 0005 | tantra-ffi design review (2026-11): native-first bindings, parity vectors, typed errors & wheel release matrix | `tantra-ffi` | Retired 2026-12-26 (root plan 0027 step 27): gaps 0003–0011 closed in Steps 22–26; R1/R2/R3 covered by Step 24 & root plan 0026; R4 (`tantra.time` + `Option<&str>` `ts_iso`) filed as gap `0017`. |
| 0001 | Python-First Quant Engine Bridge Policy | `tantra-ffi` | Adopted standing policy in commit `c7bc420` |
| 0002 | Tantra Wheel Domain-Harness Surfaces — `tantra.portfolio`, `tantra.risk`, `tantra.options`, `tantra.metrics`, `tantra.calendar` (T13 Thrust A) | `python/tantra/` + `tantra-examples` consumers | 2026-11-16: wheel surfaces + tests in `9b354d5`/`3d5a1ac`/`f210c8a` (ffi); consumers retargeted + `_kernel` domain modules deleted in `25cb5df`/`1acabfb` (examples) |
| 0003 | Python SDK Paper Exchange Embedding — native `tantra.paper.PaperExchange` PyO3 binding over `tantra-exec-paper`, `l2_sim` native backend (removes `NotImplementedError`), deterministic seeded `PaperSession` for examples | `crates/tantra-ffi-py`, `python/tantra/paper/`, `python/tantra/backtest/l2_sim.py` | 2026-11-16: T14.10 wheel embedding (D1–D3 + P1–P4 tests, golden tape) + T14.11 examples/strategies consumers — see the root plan 0007 implemented row in `docs/plans/README.md` for deviations |
| 0006 | Python SDK `ResearchDossier`, `CashFlowSchedule` backtest, `XIRR` and runtime client bindings (root plan 0024 Phase 3) | `crates/tantra-ffi-codegen`, `crates/tantra-ffi-py`, `python/tantra/{research,client}` | 2026-12-01: `5e16d0a`, `d12e19f`, `de8911c`; gap 0012 closed. Follow-ups: tantra-ledger gap 0026 (MPO serde), tantra-runtime gap 0023 (typed v2 response schemas). |
