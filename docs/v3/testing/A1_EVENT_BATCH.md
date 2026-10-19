# A1: ordered event-fact admission to a loss-free cycle batch

Date: 2026-10-19. Authority: planning Layer 0 §§4.0–4.2 and 4.6, Layer 1
§§3–4. An event is a complete `HouseFact` occurrence, not a current state;
every admitted occurrence enters the ordinary ordered queue and end-of-cycle
batch. The existing SQL schema already stored `kind='event'`, but
`LossFreeCycleOwner` had no route for an accepted event and could only persist
state transitions. The new mixed-cycle regression first failed because
`admit_prepared_event` did not exist.

The owner now accepts a `PreparedPendingFact` with event semantics from a
producer-owned upstream path. It registers one append accounting item before
queue handoff, preserves the original prepared bytes and append order, and
settles only from matched SQLite COMMIT. Repeated equal event values are
written as separate occurrences. A wrong type/kind, ordinal hole, queue
overflow or closed cycle fails closed. No generic event deduplication is added:
manual-hold operation ids and other family-specific keys remain owned by
their specified producers and durable writers.

| Input / state | Result |
| --- | --- |
| State and repeated event occurrences in one completed cycle | All rows in append order plus one marker |
| Event-only sequence | Every occurrence persists; no current-state slot inferred |
| Wrong prepared type or state kind | Block admission and cycle completion |
| Missing append ordinal | Reject; no accounting item skipped |
| Event exceeds queue budget | Retain pending obligation and loss marker; no loss-free commit |
| SQLite fails before COMMIT | Original event ref remains for explicit retry |
| COMMIT succeeds but receipt is lost | Exact replay is a no-op; original ref settles once |
| Blocked, sealed or committed owner | No further event admission |

Boundary analysis covers zero/one/multiple event occurrences, consecutive
ordinals versus a gap, and the before/after COMMIT failure boundary. The
admission guard's blocked and sealed conditions independently reject an event;
the committed state necessarily implies sealed in this owner, so it cannot
form an independent MC/DC pair, but a committed rejection is exercised.
Type and event-kind gates each have true/false tests. A Hypothesis property
generates mixed state/event sequences of one to five appends and checks exact
row order and `count + 1` accounting items, including the marker. Ten targeted
mutations were killed, including bypassing the event-kind check and dropping
an event before accounting; the harness requires a passing original baseline
and a pytest assertion failure for each kill.

Verification: 32 focused tests and 2,680 full V3 tests passed (seed 3145);
Ruff lint/full format passed on 205 files, mypy on 76 source files, and diff
check passed. No live HA, process kill or planning/V2 edit occurred.

**Authority boundary:** the test uses a synthetic storage-only event. This
method does not validate an active `FactTypeClaim`, authenticated source,
family-specific deduplication, short-term buffer delivery or the complete
producer inventory. No runtime event producer calls it yet. Those must be
implemented before any active cycle or historical completeness claim. An
independent audit/outbox obligation still cannot be resolved by this fact
batch; the earlier fail-closed guard remains in force.
