# Plans Index — `tantra-ffi`

Per workspace rule `.agents/rules/gap-tracking.md`:
- Gaps are individual features (`docs/gaps/XXXX-*.md`).
- Plans are collections of gaps (`docs/plans/XXXX-*.md`).
- When implemented, plan documents are cleaned up from `docs/plans/` and recorded in this index.

## Active Plans

| # | Title | Target Scope | Status |
|---|-------|--------------|--------|
| [0007](0007-typed-polyglot-python-client-arrow-ffi-and-adapter-bridge.md) | Full Typed Python `/api/v2` SDK (`Client` & `AsyncClient`), Zero-Copy Arrow PyCapsule FFI, and Rust-Backed Broker Bridge (`C12`) | `tantra-ffi-{codegen,py}`, `python/tantra/{client,adapters}` | Proposed (2026-12-30; root plan `0037`) |

## Implemented Plans

Implemented, retired and superseded plans are not listed here. Their records (closing commits, follow-ups) live in git history: `git log -p -- docs/plans/README.md`. Numbers used so far, never reused: 0001, 0002, 0003, 0004, 0005, 0006.
