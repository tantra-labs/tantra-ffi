# 0020 — Missing `@tantra.extension` Python decorator SDK and Arrow IPC `ArtifactBlock` / `OrderBasketProposal` bridge

**Status**: partially closed (2027-01-01; Python SDK + stdio worker done)  
**Plan**: root [`0038`](../../../docs/plans/0038-research-workbench-dynamic-ui-and-broker-bridge.md)

## What's stubbed or hardcoded

1. **No `@tantra.extension` introspection or manifest export**: `python/tantra/` exports standalone `Strategy` and `run` helpers (`python/tantra/__init__.py`), but provides no decorator/protocol for user Python scripts to declare typed `ExtensionManifest` schemas (`screener`, `study`, `allocator`, `deployment_policy`, `strategy`) discoverable by `tantra-runtime` (`runtime 0083`) and rendered dynamically by `tantra-ui-web` (`ui-web 0098`).
2. **No structured `ArtifactBlock` / `OrderBasketProposal` IPC serialization**: Python scripts cannot emit typed `Decimal`-exact `DataGridBlock`, `ChartOverlayBlock` (`OverlayScene`), `MetricStripBlock`, or `ActionProposalBlock` payloads over zero-copy Arrow `PyCapsule` / IPC frames back to `tantra-runtime`.

## Why

`tantra-ffi` initially focused on running Python backtests offline via `StrategyRunner` rather than serving as a live bidirectional extension SDK inside `tantra serve`.

## How to close it

1. Add `tantra.extensions` (`@tantra.extension`, `Param`, `DataGridBlock`, `ChartOverlayBlock`, `MetricStripBlock`, `ActionProposalBlock`, `OrderBasketProposal`) in `python/tantra/`, enforcing strict `decimal.Decimal` (zero `float`) validation and generating `tantra_core::ExtensionManifest`-compatible JSON Schemas.
2. Add an Arrow IPC / `PyCapsule` worker entrypoint (`python -m tantra.worker`) consumed by `tantra-runtime`'s supervised `ResearchWorker` (`runtime 0083`) with read-only zero-copy Lakehouse/universe/portfolio access and `mypy --strict` + `pytest` coverage.

## Progress

Done (2027-01-01, root plan 0038 Wave R3 step 2): `python/tantra/extensions/` and `python/tantra/worker.py`; `schema/domain_schema.json` synced to core `SCHEMA_VERSION` 32.

**API** (`tantra.extensions`, also `tantra.extension`): `extension(id, version, kind, title, description, params, outputs)` decorator (attaches `fn.manifest`, registers process-wide; duplicate id raises); `manifests()`, `get(id)`, `run_extension(id, params_wire, inputs) -> list[dict]`; `ExtensionContext(extension_id, params, inputs).table(name)` (memory-mapped Arrow IPC, `KeyError` on unknown name); `Param.{integer,decimal,boolean,choice,text,instrument,universe,date}`; `Instrument.parse("NSE:INFY")`; `GridColumn`, `DataGridBlock`, `SeriesPoint`, `OverlaySeries`, `ChartMarker`, `ChartOverlayBlock`, `Metric`, `MetricStripBlock`, `BasketLeg`, `OrderType.{market,limit,stop_loss,stop_limit}`, `OrderBasketProposal`, `ActionProposalBlock`; `ArtifactBlock` union; errors `ExtensionError` > `ManifestError`, `ParamError`, `BlockError`, `UnknownExtensionError`. Every type has `to_wire()` producing the core JSON (tests validate against `domain_schema.json`). Decimals are `Decimal` only and travel as strings; `float`/`bool` rejected; naive datetimes rejected; core limits mirrored client-side (core re-validates). Basket `side` is `"buy"|"sell"` in Python, `"BUY"|"SELL"` on the wire. A basket's `extension_id` must equal the running extension.

**Worker protocol** (`python -m tantra.worker --script PATH`; newline-delimited JSON, stdin/stdout, logs and tracebacks on stderr; fd 1 and `sys.stdout` are redirected to stderr while user code runs, with frames written to a private dup of the original fd 1; `SystemExit`/`KeyboardInterrupt` from user code become `extension_failed` and serving continues):
- Request per line (max 4 MiB; oversize gets `bad_request` with `id: null` and is skipped): `{"id","op":"describe"}`, `{"id","op":"run","extension_id","params":{},"inputs":{name:"/abs/path.arrow|.feather"}}`, `{"id","op":"shutdown"}`.
- Response per line, flushed, `sort_keys` and compact separators: `{"id","ok":true,"manifests":[...]}`, `{"id","ok":true,"blocks":[...]}`, `{"id","ok":true}` (shutdown, exit 0), or `{"id": id|null,"ok":false,"error":{"kind","message"}}`.
- `kind` is `bad_request` | `unknown_extension` | `invalid_params` | `invalid_output` | `extension_failed` (exception type and message only).
- JSON floats (fraction, exponent, NaN/Infinity) in any request are refused at parse time as `bad_request` with `id: null`. Relative or non-`.arrow`/`.feather` input paths are `bad_request`.
- Exit codes: 0 on shutdown or EOF; 2 if the script fails to import (stderr message).

## Still open

- Runtime-side supervised `ResearchWorker` (runtime gap 0083) consuming this protocol.
- Optional Arrow C-stream `PyCapsule` fast path for inputs larger than memory-mapped files.
