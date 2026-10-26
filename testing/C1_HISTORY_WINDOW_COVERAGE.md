# C1: in-process history window coverage

Planning reference: clean read-only `b74eb49b`, Layer 0 §4.1, §4.3, §4.4 and §13.

`certify_history_windows` accepts a staged declaration union, one cycle barrier,
the effective state/event buffers, and explicit continuity evidence from the
in-process owner. It derives an exact request interval on the microsecond grid,
uses the existing `assess_observation_coverage` for process and exact stream
gaps, and combines the partial coverage values. A known observation start after
the request start is an interruption. Untrusted process or stream metadata is
unknown continuity. State transitions marked unavailable create an unavailable
interval, and a state timeline needs an at-or-before-start record. Effective
buffer horizons must still cover the staged horizon. No durable read or HA access
occurs in this function.

The port assumes its caller snapshots all pending process and stream gaps,
serializes certification with append and maintenance at the barrier, and supplies
the true in-process observation start. It cannot acquire or acknowledge that
authority itself. Durable early-pruning markers apply to SQL historical reads;
they do not prune either hot buffer.

## Five required test techniques

- **Decision table:** empty event + trustworthy continuous evidence gives `()`;
  the same empty event with a late observation start, gap, or untrusted metadata
  gives incomplete history. A seeded state with sufficient horizon is complete;
  a missing seed, insufficient horizon, or unavailable state is incomplete.
- **Boundary values:** a point gap exactly at the closed state left edge
  intersects state history, while the same point is outside the event's open
  left edge. A process interruption opened before the event window reports the
  first included microsecond. A late observation start at second 95 truncates
  the window beginning at second 90. A 900-second buffer does not certify a
  901-second staged request.
- **MC/DC:** holding a seeded state fixed, reducing only effective horizon
  changes retention from complete to truncated; holding the horizon fixed,
  removing only the seed has the same effect. With zero gaps, changing only
  process trust or only stream trust changes event coverage from complete to
  incomplete. Holding both trust flags true, moving only `observing_since`
  inside the request changes completeness.
- **Property based:** 15 generated interior seconds each yield an incomplete
  empty event window when a process queue-overflow gap is inserted there.
- **Mutation:** four direct source mutants were each killed by targeted
  regression cases: ignore observation start, ignore state seed, ignore
  unavailable transitions, and close the event left boundary. Original source
  was restored after each run.

Verification: 15 focused tests passed with seed 3145; the shared full V3 suite
passed 4,273 tests with the same seed while this block and the concurrent
Layer-4 declaration block were present. Ruff lint and changed-file format
passed; mypy passed for 226 V3 source files; `git diff --check` passed.
No live HA test, planning edit, push, merge, or runtime caller wiring was done.
