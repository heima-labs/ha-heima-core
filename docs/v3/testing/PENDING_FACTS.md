# Bounded pending facts and writer handoff — impact before implementation

Parent `7c5eec0` committed at developer request, no push. Upstream `2e51cee`.
Planning `aa4455a` read-only with CA4-106/107 L6/L8/navigation edits; neither
changes L0. Read L0 §4.0/§4.1/§4.2/§4.4/§4.6 plus existing retry policy and
SQLiteTransactionWriter (returns only after COMMIT).

Implement the bounded fact-storage/handoff subcomponent, not the full overflow
controller. Source admission/generation remain the trusted coordinator's job.
PreparedPendingFact factory takes one admitted HouseFact, assigned AppendOrder and
explicit state/event kind; immutable canonical bytes are prepared once, without
value deduplication. Only state builds a state identity. No payload copies per retry.

BoundedPendingFacts has explicit positive capacity and nonnegative reserved
metadata space supplied by the future queue owner. No operational defaults here:
production capacity comes from retry_queue_budget; tiny capacities in tests only.
Reserve is for the future fixed global marker/continuity owner; no actual marker
is fabricated. Capacity update never evicts. try_append returns False without
retaining an item if payload + queued + reserve exceeds current capacity. That
signal must be handled by the future §4.6 controller, never treated as permission
to lose an ordinary fact. This component remains unwired to live acceptance until
loss metadata, global invalidation and closure accounting exist.

Ordered dictionary holds every pending fact including an in-flight prefix, so
bytes are counted until durable success. Each successful append is strictly ordered;
one cycle has one instant and later cycles have later instants. Keep only order /
instant high-water metadata after acknowledgement, not a retired fact payload.
No scan of retained history on ordinary append.

One immutable prefix lease at a time, ending at an existing assigned order. The
owner chooses a complete cycle boundary; the lease does not assert cycle
completion or create CycleCommitMarker. New appends may follow the in-flight
prefix and remain after its acknowledgement. Failure releases only the lease,
retaining facts; retries issue a new object identity. Confirmation/release must
match the active lease by identity, so an old equal-valued lease cannot remove
new pending work. Only the serialized host, after writer COMMIT success, may
call acknowledge: constructing a lease does not prove storage success. No worker
thread mutates this coordinator-owned container.

Scope files: pending_facts.py, tests and semantic mutation supplement, config,
README/working-resume context/evidence. No dependencies/SQL schema/HA contracts.
No automatic drops, event-family append-once policy, marker/baseline recovery,
ordinary admission integration, async worker, cycle grouping or HA wiring.

Five-method plan: capacity/reserve and active-lease/success/failure decision tables;
±1 byte, empty/exact prefix, equal/different context/order/time boundaries; MC/DC
for compound decisions if introduced; generated append/ack/retry capacity/order
invariants and preserved event multiplicity; fresh mutmut and record/identity/
accounting semantic supplements.
## Verification

34 focused and 1809 full V3 tests pass (seed 3145); Ruff lint/format 100 files,
mypy 38 source files. No production bug found. An initial test budget used the
smaller of two differently sized payloads; corrected the fixture capacity to fit
either payload separately while still failing their combined admission.

| Conditions | Result |
| --- | --- |
| queued + item + reserve below / at / above capacity | Accept / accept / capacity signal |
| One item larger than usable capacity | Signal, retain nothing, order not consumed |
| Published budget decreases below queued/reserved bytes | Retain everything, next append checks new capacity |
| No active lease, end order exists | Lease exact prefix, count all bytes until success |
| Lease active | Reject another lease; allow fitting later appends |
| Writer failure / uncertainty | Release lease only; preserve every ordered fact |
| Success for active lease identity | Remove only that prefix and its bytes |
| Equal-valued old / foreign / completed lease | Reject without changing current pending work |
| Same-time state on/off/on / repeated equal events | Keep all assigned appends |
| Old/repeated order, inconsistent cycle instant | Reject before mutation, even after queue becomes empty |

BVA: capacity ±1 byte, reserve zero/equal/greater than capacity, positive/zero/
negative/noninteger capacities, empty/missing prefix, first/last prefix positions,
byte accounting while appending after handoff and one-microsecond cycle boundaries.
Input/prepared/lease records are immutable; failed preparation or admission retains
nothing. Canonical bytes and HouseFacts are shared by identity across retries;
a monkeypatched serializer fails if handoff accidentally serializes again.

One generated operation-sequence property covers append, partial-prefix success,
failure and capacity publication. Its list model preserves event multiplicity,
FIFO references and exact sum of retained canonical bytes, allowing an old queue
to exceed a newly reduced budget until overflow handling. MC/DC N/A: production
uses sequential single-condition guards, no compound Boolean decisions. The local
semantic property has deadline=None, retaining the reproducible seed and shrinking.

Mutation: fresh mutmut 3.8, only pending_facts.py, all tests/v3, seed3145;
199 generated, 130 killed, 69 reviewed equivalent error-detail changes (68 generic
prose and 1 KeyError argument). No errors/timeouts/skipped/untested/interrupted.
Thirteen semantic seeds on a clean 34-test baseline all killed: frozen/slots,
lease value-equality error, prefix deletion, failed retry loss, omitted reserve,
unaccounted in-flight bytes, lost high-water state, wrong acknowledgement bytes,
failed capacity consuming order and budget-update eviction. Every survivor diff
and proof is in [PENDING_FACT_MUTANTS.md](PENDING_FACT_MUTANTS.md). Permanent scope
is 32 modules. No arbitrary score or coverage threshold introduced.

## Integration boundary

try_append(False) is an internal capacity signal, not a product policy to reject
or lose an observation. This container must not be wired into live acceptance
until an overflow controller creates correctly accounted stream/global loss
markers and handles oversized incoming items. It currently offers no discard API.
The owner supplies reserved bytes but no global marker is created by this slice.
Keep in-flight payload lifetime/accounting explicit when adding eviction; a writer
may still hold a prefix when a new loss is declared, and a late acknowledgement
cannot validate a discarded baseline or advance an obsolete continuity boundary.

Lease end is an order reference, not a complete-cycle certificate. Future host
must choose the full completed-cycle boundary, atomically write facts and
CycleCommitMarker, and only dispatch acknowledge after durable writer success on
the coordinator thread. retry is bookkeeping after failure/uncertainty, not a retry
cadence or automatic replay of an uncertain SQLite transaction. No asynchronous
worker/receipt protocol, family-specific append-once policy, continuity projection,
global invalidation/re-seed/closure, fact schema or HA runtime wiring is added.
No HA, crash, disk or slow-hardware throughput test is claimed.
