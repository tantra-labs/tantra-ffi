# Plan 0006: Python SDK Research Dossier, Cash-Flow Backtest & Unified ACP/MCP Client Bindings

**Status**: Proposed (Planning-Only — No Code Landed)
**Date**: 2026-11-28
**Target Scope**: `crates/tantra-ffi-codegen`, `crates/tantra-ffi-py`, `python/tantra/client/`, `python/tantra/wire/`
**Master Plan**: [`docs/plans/0024-autonomous-portfolio-aware-verifiable-research-platform.md`](../../../docs/plans/0024-autonomous-portfolio-aware-verifiable-research-platform.md)

## 0. Executive Summary & Objective

Expose L0 `ResearchDossier`, `VerificationReceipt`, `PortfolioImpactDelta`, `CashFlowSchedule`, `OptionsCapitalCheck`, and L3B `/api/v2/{portfolios,research/dossiers,mcp,acp}` in the `tantra` Python wheel (`tantra-ffi`) with `Decimal`-strict codegen and zero duplicate Python fee/sizing math.

## 1. Context & Gaps Covered

- [`docs/gaps/0012-expose-cashflow-backtest-and-dossier-schemas-in-wheel.md`](../gaps/0012-expose-cashflow-backtest-and-dossier-schemas-in-wheel.md)

## 2. Component Specifications & Phases

1. `tantra-ffi-codegen`: Export `v12` `domain_schema.json` and `openapi.json` covering `ResearchDossier`, `CashFlowSchedule`, `OptionsCapitalCheck`, `/api/v2/portfolios`, and `/api/v2/research/dossiers`.
2. `crates/tantra-ffi-py` & `python/tantra/`:
   - Expose native PyO3 wrappers for `OptionsSuitabilityGate`, `PortfolioConcentrationGate`, `multi_period_cashflow_optimize`, `xirr`, and `FeeSchedulePort` (`py.detach` on batch runs; strict `decimal.Decimal` only, coordinating with `gap 0003`/`0006`/`0011`).
   - Add `RuntimeClient` methods (`get_portfolios`, `evaluate_portfolio_impact`, `run_cashflow_backtest`, `list_research_dossiers`, `publish_research_dossier`) so Python notebooks and `tantra-strategies` runners publish directly to the live **Research** tab.
