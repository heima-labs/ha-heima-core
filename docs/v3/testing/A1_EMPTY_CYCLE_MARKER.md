# A1: completed empty cycle has a durable marker

Date: 2026-10-19. Authority: planning Layer 0 §4.1, which places one
`CycleCommitMarker` in each successful end-of-cycle batch with its facts.
`CycleFactBatchWrite` already accepted an empty fact tuple, but the fact-only
owner rejected it and could not dispatch without a last queued fact. The new
test failed first on that explicit refusal. This is a bounded A1 extension,
not producer or HA-intake completion.

The owner now registers one `continuity` accounting item for the marker before
sealing the final append boundary. It sends zero or more original fact refs to
the same SQLite transaction. For zero refs it has no queue lease; settlement
still requires the exact writer attempt and SQL membership before retiring the
marker obligation. A failed or uncertain write retains that item for exact
replay. An uncompleted cycle still has no marker.

| Scenario | Fact refs | SQLite outcome | Expected |
| --- | ---: | --- | --- |
| No completed boundary | 0 | No attempt | No marker |
| Completed empty cycle | 0 | COMMIT | One marker, zero facts, item accounted |
| Completed state cycle | 1–4 | COMMIT | Same facts plus one marker, all items accounted |
| Empty or state cycle | 0/1 | Lock before COMMIT | Pending item(s), retry exact batch |
| Empty or state cycle | 0/1 | COMMIT, receipt lost | Retry is SQLite no-op, then settle originals |
| Any cycle with known queue loss or independent audit | Any | No attempt | Fail closed |
| Empty cycle, stream/global loss opens after seal | 0 | No attempt | Dispatch refuses late loss |

Boundary analysis covers zero versus one fact, first and last append,
pre-COMMIT failure and lost post-COMMIT receipt. The new queue-lease and ack
conditions each have one atomic predicate (`queue_attempt is not None`), so
MC/DC has no compound Boolean decision in the lease/ack branch; the zero- and
one-fact cases each switch that predicate while other conditions are held
fixed. The two late-loss checks are separate atomic predicates: tests switch
each with a stream-only or global-only loss after seal. The existing
Hypothesis cycle-length property now ranges from zero to four and checks one
marker and exactly `count + 1` accounted obligations. A targeted mutation
omitting marker accounting and two mutations bypassing late-loss guards were
killed by pytest failures; five earlier owner mutants also remained killed.
The mutation harness checks a green
baseline before trying each mutant and requires a test failure.

Verification: 19 focused tests and 2,668 full V3 tests passed (seed 3145),
eight targeted mutants killed; Ruff lint and full format passed on 205 files,
mypy on 76 sources, and `git diff --check` passed. No live HA or process-kill
test was run. The actual active-producer inventory, event/audit writer, loss
composition and fresh HA intake are still missing; the process gap stays open.
