# Gaps Index — `tantra-ffi`

Per workspace rule `.agents/rules/gap-tracking.md`:
- **Gaps** (`docs/gaps/XXXX-*.md`) are individual missing features, endpoints, or stubs.
- **Plans** (`docs/plans/XXXX-*.md`) are collections of gaps or multi-phase architectural features.
- When a gap is implemented and verified, remove the document from this
  directory and add its number to the "Closed Gaps" list below
  (details stay in the commit).

## Open Gaps

| # | Title | Scope | Status |
|---|-------|-------|--------|
| [0017](0017-time-helpers-and-paper-ts-option.md) | Unified `tantra.time` naive-datetime guard and `Option<&str>` `ts_iso` in `PaperExchange` | `tantra-ffi-py`, `python/tantra` | open (2026-12-26) |
| [0018](0018-complete-generated-python-client-async-and-stream-api.md) | `tantra.client.Client` wraps only 15 of 110 `/api/v2` paths with `Any` returns, lacks `AsyncClient`/`stream()`, and exports `API_VERSION = "v1"` (plan `0007`, root plan `0037`) | `python/tantra/client`, `scripts/gen_client_models.py` | partially closed (2027-01-01) |
| [0019](0019-typed-pyo3-domain-bindings-arrow-pycapsule-and-rust-broker-ffi.md) | Stringly-typed JSON `_tantra` functions, JSON-serialized `InprocRuntime` bar reads, and missing Rust L2 broker FFI bridge (plan `0007`, root plan `0037`) | `crates/tantra-ffi-py`, `python/tantra/adapters` | open (2026-12-30) |
| [0020](0020-python-extension-decorator-sdk-and-artifact-bridge.md) | Missing `@tantra.extension` Python decorator SDK and Arrow IPC `ArtifactBlock` / `OrderBasketProposal` bridge (root plan `0038`) | `python/tantra/extensions`, `crates/tantra-ffi-py` | partially closed (2027-01-01; Python SDK + stdio worker done; runtime 0083 + PyCapsule fast path open) |

## Closed Gaps

Closed and merged gaps are not listed here. Their records (closing commits, follow-ups) live in git history: `git log -p -- docs/gaps/README.md`. Numbers used so far, never reused: 0001, 0002, 0003, 0004, 0005, 0006, 0007, 0008, 0009, 0010, 0011, 0012, 0013, 0014, 0015, 0016.

## Related

- [`docs/design/architecture.md`](../design/architecture.md) — crate topology and module map.
