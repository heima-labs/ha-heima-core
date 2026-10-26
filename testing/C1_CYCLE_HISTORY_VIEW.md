# C1: active-cycle frozen history view

Planning reference: clean read-only `b74eb49b`, Layer 0 §4.1 and §13.

`Layer01CycleRunner.frozen_history_view` now invokes the previously verified
window certifier and exact buffer capture from the active cycle's captured
`CycleInputBarrier`. The continuity input is an explicit synchronous port from
the owner of process and exact-stream gap metadata. A successful capture is
held for that lease and returned unchanged on retry. A failed snapshot or
capture publishes nothing. Changed declarations, a closed lease, or a
declaration change during the port read fail closed. The port is called only
once for a successful view.

This is a runner composition boundary, not a source of durable gap proof.
The caller must supply a truthful exhaustive in-process snapshot and serialize
the call with append and buffer maintenance immediately after intake. The
runner does not query SQLite, Home Assistant, or a durable watermark.

## Five required test techniques

- **Decision table:** before barrier rejects without reading metadata; after
  barrier with clean evidence returns a complete empty event slice; a known
  process gap or untrusted metadata yields `None`; a failed metadata read
  publishes no view; a successful read is stable on retry; changed declarations
  and ended leases reject.
- **Boundary values:** no event gives a complete empty tuple; 0–5 accepted
  events at the barrier are captured; an event accepted after the barrier is
  invisible to a retry. First capture before versus after the barrier, and
  first versus second cycle, exercise the lifecycle boundaries.
- **MC/DC:** the compound input-port guard is exercised with valid ports,
  invalid declarations alone, and invalid reader alone. The active lease and
  captured-barrier guards are exercised independently of continuity content.
- **Property based:** for 0–5 generated intake event counts, the first view
  contains exactly those facts in append order and the retry returns the same
  object. Hypothesis uses seed 3145.
- **Mutation:** temporary edits with guaranteed restoration killed three
  selected mutants: bypassing successful-view caching (2 focused failures),
  ignoring changed declarations (1 failure), and skipping the active-lease
  recheck after the continuity port (1 failure). No selected mutant survived.

Eight focused and 4,323 full V3 tests passed with seed 3145. Ruff lint and
changed-file format, mypy 228 sources and diff check passed. No live HA
test, planning edit, push or merge.
