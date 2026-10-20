# A2 canonical cycle boundary preparation — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `84f5263`, via
`L0-RETRY-QUEUE` and its state-history/observation-coverage dependencies.
`PreparedPendingCycleMarker` now binds a completed allocator boundary to its
actual `CycleCommitMarker` canonical bytes. Its internal queue position is
immediately after the last accepted fact ordinal of that cycle; this position
is not a newly allocated fact ordinal. Its earliest known loss instant is the
cycle intake instant. The existing pure overflow planner receives this real
marker as a protected individual boundary, not a synthetic test entry.

Five-method evidence:

- **Decision table:** valid marker admits; foreign-cycle and early marker
  reject; ordinary event overflow drops the event and retains the marker;
  irreducible global overflow drops the oldest individual marker and carries
  its earlier cycle-start loss instant.
- **Boundary values:** completed cycles with zero and 20 fact ordinals;
  canonical capacity one byte below, at and above a marker's size after the
  global reserve; one versus two queued boundaries.
- **MC/DC:** this slice adds only independent type, cycle and time checks;
  no new compound Boolean decision exists. The underlying planner's
  ordinary/global decisions remain covered by its own tests.
- **Property-based:** Hypothesis generates 0–20 fact append counts and
  verifies exact end position, canonical bytes and the conservative loss
  start for each completed cycle.
- **Mutation:** four selected preparation mutants were killed: omitted
  end position, later loss start, undercharged canonical bytes and accepted
  foreign cycle.

Full V3: 2,837 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint, touched-file format and diff check passed. No live HA
or process-kill test ran. This block prepares and exercises a real marker
through the pure planner. `FactRetryQueue` still does not store or charge this
marker; owner SQL/receipt composition remains the next A2 block.
