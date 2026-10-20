# A2 in-flight eviction settlement — 2026-10-19

`InFlightEvictionOwner` connects the existing queue snapshot SQL and cycle probe to original `AccountingInventory` obligations for two completed fact-only cycles. It registers every first-cycle fact and marker before the first dispatch. While that worker is active, it registers next-cycle facts and a separate loss obligation for each admission that discards queue work. If the first worker returns a successful matched receipt, its facts and marker settle as written; its late queue acknowledgement does not remove the newer loss marker. If the first worker fails, the next dispatch probes its original cycle batch on the SQLite worker. An exact batch resolves the original fact and marker as written. A completely absent batch resolves each original fact as `loss_declared`, writes the old cycle's empty marker and the newer retained batch, and resolves the original marker as written. The follow-up transaction rechecks the probed status before any loss write, so a changed durable result aborts atomically. Only its matched success resolves the remaining identifiers and acknowledges the newer queue lease.

The first regression failed at import. Real SQLite tests hold the original write across a later eviction and exercise pre-COMMIT failure, post-COMMIT receipt loss, and ordinary matched success. The cases verify the original fact's exact disposition, two cycle markers, the retained newer fact, one stream loss declaration and queue/inventory state before and after settlement. A failed first batch with only part of its facts evicted is refused; an independently registered audit is refused. Hypothesis varies one through five next-cycle facts and checks every original disposition, the final retained ordinal and the compact stream-loss row.

Five-method evidence: the three old-write outcomes form the decision table; one versus two old facts and one through five next facts exercise boundaries; separate failures cover the old-failed/all-evicted, missing-loss and independent-obligation gates; Hypothesis checks varying next-cycle lengths; seven selected semantic mutants were killed (lost cancelled-probe handle, forced exact probe, omitted old empty marker, false written disposition, partial-old acceptance, ignored audit and omitted final queue acknowledgement). A cancelled coordinator wait retains the original shielded probe attempt; a later call resumes and settles that exact worker completion before dispatching follow-up SQL.

Verification: 7 focused tests and 2,737 full V3 tests passed with seed 3145; Ruff lint/touched-file format, mypy on 79 sources and diff check passed. No live HA or process-kill test ran.

This is an intentionally narrow coordinator, not full A2 acceptance. It starts with an empty queue, accepts a loss-free first cycle and one following cycle, handles stream loss only, requires every original first-cycle fact evicted after a failed old write, and fails closed after a failed follow-up write. It does not own active producer/audit authority, global overflow, baseline seeds, arbitrary retry chains, bounded accounting metadata, watermark or gap closure. The process gap stays open.

## Follow-up receipt recovery

The owner now retains the original follow-up SQL batch and accounting resolutions when its receipt is uncertain. A read-only transaction probes every cycle marker/fact, stream loss row and binding. Complete absence permits an original-guarded replay; exact durability is rechecked in the final accounting callback before the same queue lease is acknowledged. Mixed state fails closed. The exact path compares retained fact and loss objects and rejects a newly introduced global marker. Cancellation retains the probe worker handle. A pre-COMMIT failure and post-COMMIT lost receipt are covered by real SQLite tests; the direct probe test rejects a deleted loss row. The full V3 suite passed (2,740 tests), mypy passed on 79 sources, and 19 selected queue/owner mutants were killed. This does not remove the other narrow-owner limits above; the prior statement that every failed follow-up blocks is superseded by this section.

## Partial first-cycle eviction

The old receipt probe now also handles a first cycle with both discarded and retained facts. If the original old batch is absent, the follow-up writes exactly the retained old references with its original marker, the loss declaration, and the next cycle in one transaction. If the original is exact, it rechecks that full batch but does not rewrite a partial old batch; the retained queue references remain in the lease until matched settlement. The old obligations resolve individually: omitted facts are `loss_declared` only in the absent branch, while retained facts and every original fact in the exact branch are `written`. Exact and absent follow-up receipts are recoverable in both branches. Real SQLite tests cover the six old/follow-up combinations and the direct compositor probe; 2,747 full V3 tests, mypy on 79 sources, Ruff and 21 selected queue/owner mutants passed. The full-old-eviction limit stated above is superseded here. Global loss, broader cycle ownership, baseline/audit authority and bounded metadata remain open.

## Global loss during the old write

The owner now accepts a stable caller-assigned epoch id and allows a global marker to cover discarded old and next-cycle facts. The composed follow-up writes the epoch, facts and cycle markers atomically. A receipt recovery probe checks the full persisted epoch tuple as well as the cycle batches and bindings; a changed epoch fails closed. The queue acknowledges the original snapshot only after the exact accounting completion. Four real SQLite combinations cover old COMMIT absent/exact and follow-up COMMIT absent/exact, with a global marker that first drops an oversized next fact and then evicts the older in-flight fact. The direct probe rejects a changed epoch. Full V3: 2,752 passed; mypy: 79 sources; Ruff and 24 selected owner/queue mutants passed. The earlier stream-only limit is superseded. Global baseline invalidation is durable, but baseline seed/recovery and broader cycle/audit ownership remain open; no coverage closure is claimed.

## Multiple completed cycles behind the old write

The owner now admits and seals several subsequent fact-only cycles while its first worker is in flight or before the follow-up dispatch. Each completed cycle has its own original marker and accounting obligation; the follow-up transaction writes the retained facts in their original cycle batches, including empty batches for fully evicted cycles. The single original old-cycle exact/absent guard and the uncertain follow-up probe still apply to the whole composed transaction. Real SQLite tests cover three and five total cycles with a pre-COMMIT follow-up failure or post-COMMIT lost receipt; all intermediate markers and obligations must settle. Full V3: 2,760 passed; mypy on 79 sources, Ruff and 15 selected owner mutants passed. Admission after a follow-up attempt has failed/turned uncertain is refused until that exact attempt is reconciled; further in-flight retry chains, active producer authority, independent audits, baseline admission and bounded metadata remain open.
## Continued admission during uncertain follow-up, 2026-10-20

The owner now accepts and seals later fact-only cycles while its follow-up worker
is active or after a failed/uncertain receipt. It freezes fact, marker and loss
counts at dispatch. If the follow-up is absent, the next lease recomposes all
still-pending cycles and loss coverage under the original old-cycle guard. If
the follow-up is exact, the next transaction proves its complete original
batch inside SQLite and writes only later cycles. A successful follow-up with
later admission settles its original membership and retains the later cohort
for a separate write. Queue acknowledgement uses the original attempt, so a
newer global marker remains pending.

Decision table: before-COMMIT failure, after-COMMIT lost receipt and matched
success, crossed with later admission during the worker or after its receipt;
the successful receipt with no later admission closes normally. Boundary: three
and five completed cycles before the follow-up, then one later cycle. The
compound gate for later cohort presence is exercised with zero and one later
cycle, while active/failed/settled writer states independently change the
allowed transition. Existing generated cycle-length tests cover the ordering
invariant; selected mutations that restore the admission block or retain
already-settled accounting are killed by these cases. The regression failed
first because `admit_next` rejected the new cycle.

This owner still retains per-cycle metadata and finalizes after a successful
write with no later admission. It is not yet the long-lived bounded A2 owner.
Verification: 2,775 V3 tests passed (seed 3145), mypy passed on 79 sources,
Ruff passed and 16 selected owner mutants were killed. No live HA or
process-kill test ran.

## Reusable ordinary cycle owner, 2026-10-20

After an exact matched write with no later admitted cohort, the owner now
retires its completed cycle records and keeps the last cycle id as the next
ordering boundary. It accepts subsequent sealed cycles with no overflow or
loss metadata, handles an ordinary lost receipt through the cycle-only batch
probe, and returns to the same reusable state after settlement. A later cycle
admitted while a prior follow-up succeeds need not find that follow-up's
already acknowledged loss marker in the queue; it checks coverage only for
its own newly discarded facts, while the exact predecessor probe proves the
older loss is durable.

The first ordinary-cycle regression failed at the overflow-loss-only gate;
the separate late-cycle regression failed because it demanded the acknowledged
old stream marker again. Decision table: clean success versus lost receipt,
and late cycle with versus without fresh loss. Boundaries: no loss metadata,
one later cycle, and a cleared prior marker. Existing generated cycle-count
tests cover increasing order; new branches are independently exercised by
the direct SQLite cases. The selected owner mutation set checks queue ack,
exact probe, loss coverage and accounting membership; full results are in the
checkpoint below.

Verification: 2,780 full V3 tests passed (seed 3145); mypy passed on 79
sources, Ruff passed and 18 selected owner mutants were killed. No live HA,
process-kill or deployment test ran. The reusable owner still retains one
identifier per unresolved obligation during a long storage outage and does
not own independent audits or baseline admission.

## Independent audit event obligations, 2026-10-20

The in-flight owner now accepts an explicitly marked event audit in either
its first or later cycle. It registers an `audit` obligation at the original
append position before bounded queue admission. A state fact cannot claim
audit accounting. An evicted audit is `loss_declared` only after the matching
stream/global loss COMMIT; an exact old audit batch resolves it as `written`.
The first real SQLite regression failed because the owner had no audit
admission parameter. Decision table: absent versus exact old COMMIT, early
versus later audit and event versus state input. Boundary: one audit and
generated one through five audits in a cycle; the generated test requires
each append ordinal and audit resolution exactly once. The old/later audit
classification mutations are killed by their matching SQLite tests. Full
V3: 2,785 passed (seed 3145); mypy 79 sources, Ruff and 20 selected owner
mutants passed. No live HA or process-kill test ran. Audit construction and
producer completeness remain outside this storage owner's authority.
