# 0012 — Python wheel lacks `ResearchDossier`, `CashFlowSchedule`, `XIRR`, and `/api/v2/{portfolios,research/dossiers}` bindings

**Status**: open
**Scope**: `crates/tantra-ffi-codegen`, `crates/tantra-ffi-py`, `python/tantra/`
**Plan**: [`0006`](../plans/0006-python-sdk-research-dossier-cashflow-and-mcp-client.md) (root [`0024`](../../../docs/plans/0024-autonomous-portfolio-aware-verifiable-research-platform.md))

## What's missing

1. `tantra.wire` and `tantra.client` have no bindings for `ResearchDossier`, `VerificationReceipt`, `PortfolioImpactDelta`, `CashFlowSchedule`, `OptionsCapitalCheck`, `/api/v2/portfolios`, or `/api/v2/research/dossiers`.
2. `tantra.metrics` and `tantra.portfolio` have no PyO3 binding to `tantra-ledger-performance::xirr`, `tantra-ledger-allocation::multi_period_cashflow_optimize`, or `tantra-market-finance` `FeeSchedulePort`, tempting Python callers in `tantra-strategies` / `tantra-examples` to re-implement sizing, fees, and IRR in Python.

## Why

Upstream L0/L1/L3 contracts (`tantra-core` plan `0007`, `tantra-ledger` plan `0007`, `tantra-runtime` plan `0014`) are newly scoped under root plan `0024`.

## How to close it

1. Regenerate `schema/{domain_schema.json,openapi.json}` and `python/tantra/wire/` DTOs once L0 `v12` and runtime OpenAPI v2 routes land.
2. Add native PyO3 bindings (`py.detach`, strict `decimal.Decimal` extraction) for `calculate_position_size`, `estimate_fees`, `xirr`, `evaluate_options_suitability`, and `multi_period_cashflow_optimize`, plus `RuntimeClient` methods for portfolios, cash-flow backtests, and research dossiers.
3. Add golden parity tests in `python/tests/test_dossier_and_cashflow.py`.
