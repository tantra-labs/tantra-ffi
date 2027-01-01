# 0020 — Missing `@tantra.extension` Python decorator SDK and Arrow IPC `ArtifactBlock` / `OrderBasketProposal` bridge

**Status**: open (2027-01-01)  
**Plan**: root [`0038`](../../../docs/plans/0038-research-workbench-dynamic-ui-and-broker-bridge.md)

## What's stubbed or hardcoded

1. **No `@tantra.extension` introspection or manifest export**: `python/tantra/` exports standalone `Strategy` and `run` helpers (`python/tantra/__init__.py`), but provides no decorator/protocol for user Python scripts to declare typed `ExtensionManifest` schemas (`screener`, `study`, `allocator`, `deployment_policy`, `strategy`) discoverable by `tantra-runtime` (`runtime 0083`) and rendered dynamically by `tantra-ui-web` (`ui-web 0098`).
2. **No structured `ArtifactBlock` / `OrderBasketProposal` IPC serialization**: Python scripts cannot emit typed `Decimal`-exact `DataGridBlock`, `ChartOverlayBlock` (`OverlayScene`), `MetricStripBlock`, or `ActionProposalBlock` payloads over zero-copy Arrow `PyCapsule` / IPC frames back to `tantra-runtime`.

## Why

`tantra-ffi` initially focused on running Python backtests offline via `StrategyRunner` rather than serving as a live bidirectional extension SDK inside `tantra serve`.

## How to close it

1. Add `tantra.extensions` (`@tantra.extension`, `Param`, `DataGridBlock`, `ChartOverlayBlock`, `MetricStripBlock`, `ActionProposalBlock`, `OrderBasketProposal`) in `python/tantra/`, enforcing strict `decimal.Decimal` (zero `float`) validation and generating `tantra_core::ExtensionManifest`-compatible JSON Schemas.
2. Add an Arrow IPC / `PyCapsule` worker entrypoint (`python -m tantra.worker`) consumed by `tantra-runtime`'s supervised `ResearchWorker` (`runtime 0083`) with read-only zero-copy Lakehouse/universe/portfolio access and `mypy --strict` + `pytest` coverage.
