# A2 compact pending accounting primitive — 2026-10-20

`AccountingInventory.forget_discarded` releases the Python object for a
discarded fact or audit while its sequence remains implicitly pending. The
serialized owner must already have registered coverage in the bounded queue
loss metadata; it may not forget an item in the active writer membership.
An attempted `forgotten_through` boundary is checked against the exact value
returned by the trusted SQL callback before COMMIT. After a matched success,
the inventory resolves only missing pending sequences through that boundary
as `loss_declared`; explicit retained items remain pending, and previously
accounted runs remain accounted. Failure or callback mismatch leaves every
forgotten sequence pending. `ranges`, orderly drain and retirement use these
exact runs, never infer completion from an absent Python item.

Decision table: forgotten versus retained item, active versus idle writer,
callback boundary match versus mismatch, and pre-settlement versus matched
COMMIT. Boundaries: zero retained objects among 10,000 discarded items;
interleaved retained and forgotten positions; one loss item after the
forgotten prefix. Hypothesis generates mixed retained/discarded membership
and checks that only a matched loss callback settles the missing positions.
The four new selected mutants remove compaction, skip the callback boundary
check, forget an active item or treat a retained item as loss; all were killed.
Five previous orderly-drain mutants also remain killed. The first 10,000-item
regression failed because the compaction API did not exist. Full V3:
2,793 passed (seed 3145); mypy 79 sources, Ruff and nine selected inventory
mutants passed. No live HA or process-kill test ran.

This primitive does not itself prove queue loss coverage. The long-lived A2
owner must call it only after actual eviction and bind a complete queue loss
batch to `forgotten_through`; it must also bound pending cycle markers and
coalesce loss obligations. Until those connections are verified, A2 remains
open and no continuity watermark or gap closure authority is granted.

## Single-cycle overflow owner connection

`OverflowCycleOwner` now removes each actually evicted fact/audit record,
forgets its accounting item and retains only the discarded prefix boundary
plus min/max lost instant per stream. It registers at most one pending loss
obligation per stream and one for the global epoch. Its SQL callback and
inventory dispatch carry identical `forgotten_through` membership; the
existing matched-commit gate resolves those missing positions only after
loss coverage is checked. `CycleAppendAccounting` uses a sequential count
instead of a set of every ordinal. A 1,000-append single-cycle outage test
first failed with 1,000 retained owner records, then passed with one retained
fact, at most two loss obligations and a bounded explicit inventory.
Decision cases include an evicted audit, a global epoch, an unrelated
independent audit, rollback and lost receipt. The full V3 suite passed
2,795 tests (seed 3145); mypy checked 79 sources; Ruff and 12 selected
overflow owner mutants passed. No live HA/process-kill test ran. The
long-lived in-flight owner and cycle-boundary queue budget remain open.

## In-flight unattempted cohort

`InFlightEvictionOwner` now forgets next-cycle facts actually evicted while
the first writer is active, but keeps facts referenced by an active or
uncertain follow-up attempt explicit. It tracks the total accepted append
count independently from retained records, merges lost instants per stream,
and binds the forgotten prefix to the exact SQL callback. Repeated discards
before a follow-up create one pending loss obligation for that cohort. A
1,000-append held-writer regression first failed with 1,000 owner records;
it now passes with one next fact, at most five explicit inventory items,
and a durable global loss epoch plus both retained cycle facts. Generated
old-cycle exact/absent and uncertain-follow-up tests still pass. Full V3:
2,796 tests (seed 3145); mypy 79 sources and 22 selected owner mutants pass.
This does not yet compact previously attempted cohorts over repeated failed
follow-ups or bound pending cycle markers. No live HA/process-kill test ran.

## Settled follow-up and late loss

When a follow-up succeeds after later admission, the owner now releases its
already accounted fact records. It keeps the later cohort's lost stream
bounds separately while the worker runs, then uses those bounds for the next
lease after acknowledgement. The trusted SQL callback uses the frozen
forgotten boundary captured at dispatch, so a later eviction cannot enlarge
the earlier attempt's accounting membership. A held follow-up test covers
both a loss-free later cycle and two large later state transitions that
discard one another. The first callback reports no forgotten membership;
the second reports the later forgotten prefix and commits the second stream
loss interval. The regression first failed because confirmed records stayed
in the owner. Full V3: 2,797 tests (seed 3145); mypy 79 sources and 24
selected in-flight owner mutants passed. Repeated uncertain follow-up
cohorts, cycle boundary budget and baseline seed composition remain open.
