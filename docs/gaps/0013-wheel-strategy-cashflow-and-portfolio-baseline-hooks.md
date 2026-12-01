# 0013 — Wheel `Strategy` has no `on_cashflow` hook, deposit schedule, or portfolio baseline

**Status**: open
**Severity**: medium
**Filed**: 2026-12-01 (root plan `0024` Phase 3, consumer: `tantra-strategies` plan `0007`)

## What's missing

The wheel strategy surface (`tantra.base.Strategy`, `self.ctx`, `StrategyRunner`,
`run_portfolio_backtest`) cannot drive the UC1–UC3 strategy packs:

1. No `on_cashflow(event)` lifecycle hook, and the backtest runner cannot take a
   `CashFlowSchedule` (`tantra.research.cashflow_schedule_dates` exists, but nothing
   deposits cash into the paper account on those dates).
2. `self.ctx` exposes `cash()` but no read-only existing-holdings / sector-cap baseline,
   so a portfolio-aware allocation cannot avoid adding to sectors the caller already
   holds too much of.

## Why

`tantra-strategies` registers runnable catalog steps (`registry.json` →
`catalog_steps/<category>/<name>/strategy.py`) only against the wheel surface, which the
`tantra-examples` loader and `run_portfolio_backtest` execute. The UC1–UC3 packs
(`QvmDiversifiedLumpSum`, `DefinedRiskVerticalSpread`, `MonthlySipSwingCoreSatellite`)
therefore ship only on the SDK surface (`manifests/strategies/*.toml`), and their
`catalog_steps` twins plus `registry.json` entries are deferred until this gap closes.

## How to close it

1. Add `on_cashflow(event)` to `tantra.base.Strategy` and a `cashflows=` argument to
   `run_portfolio_backtest` / `StrategyRunner` that credits paper cash on each
   `CashFlowSchedule` date before that day's bars (same order as the SDK
   `SimulatedContext`: fills → cash flows → `on_bar`).
2. Expose a read-only portfolio baseline (holdings value, sector map, sector caps) on
   `self.ctx`, populated from `tantra.client` portfolio methods or a caller-supplied
   value.
3. Then add the three `catalog_steps` twins and `registry.json` entries in
   `tantra-strategies` (its gap `0020` tracks the consumer side).
