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

## Closed Gaps

Closed and merged gaps are not listed here. Their records (closing commits, follow-ups) live in git history: `git log -p -- docs/gaps/README.md`. Numbers used so far, never reused: 0001, 0002, 0003, 0004, 0005, 0006, 0007, 0008, 0009, 0010, 0011, 0012, 0013, 0014, 0015, 0016.

## Related

- [`docs/design/architecture.md`](../design/architecture.md) — crate topology and module map.
