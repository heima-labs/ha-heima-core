# Dedicated SQLite writer host and settlement — 2026-10-16

## Contract, implementation choice and scope

Parent 5397c0c; planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty). Layer 0 §4.2 owns deferred serialized
writes, §4.4 owns receipt-based continuity accounting, and §10.1/CA4-110 owns actual
write outcomes and excluded reads/no-op/closed refusals. Existing queue leases and
SQLiteTransactionWriter already provide bounded refs and WAL/FULL transactions.
This slice implements their dedicated-worker dispatch/settlement transport, not the
complete inventory, source-ref/loss storage, HA lifecycle or global recovery.

Chosen mechanism: standard-library ThreadPoolExecutor with max_workers=1 and one
unsettled request. A new executor/thread per transaction, the ambient HA/default
executor, unbounded executor submissions, automatic retries and another payload
queue were rejected: they weaken ownership, lifetime or admission accounting.
The executor starts lazily; its connection factory runs on the dedicated worker,
with explicit existing path/timeout settings supplied by the caller. No dependency,
new timing threshold, retry cadence, schema, public HA API or spec change.

## Operation and lifecycle

storage/writer_host.py defines frozen TransactionResult(value,mutated), factory-only
WriterAttempt/WriterCompletion, and SQLiteWriterHost:

- Construct on the owning coordinator event loop with an explicit connection factory.
  All public state access/dispatch/wait/settlement/close is loop-fenced. Factory,
  SQLite transactions, connection reuse and connection close run on one worker.
- dispatch returns an original typed handle synchronously. Reject closing/closed
  host, an unsettled prior request and invalid inputs before adding work. Busy means
  both running and completed-but-unsettled: the executor never becomes another
  admission queue. The domain queue can still admit/overflow while a write runs.
- Trusted callbacks compose immutable prepared refs into SQL and return mutation of
  the whole transaction. Returning a malformed envelope or reporting mutation from
  a request declared read-only rejects inside the transaction, before COMMIT.
  write_pending must be True whenever an operation may mutate, including retries
  that can resolve to an exact already-committed no-op. Arbitrary callbacks that lie
  about mutations or bypass trusted SQL rules are outside this internal interface.
- wait shields the worker future. Cancelling a waiter neither cancels nor releases
  the attempt. active retains the handle so the owner can wait again. Repeated waits
  yield the same completion. No success is returned before SQLite run finishes.
- settle is synchronous on the coordinator. It checks current attempt identity,
  token, completed future and exact original completion object. Foreign, duplicate,
  early and copied results reject without releasing the current attempt. The owner
  supplies its *current* retained-failed-work flag, not a captured dispatch-time flag.
- Failure to start the executor cancels its queued WorkItems and permanently closes
  this host, preventing a later orphaned write. Dispatch still returns a matched
  completed failure attempt (failed only when a durable write was pending); bare
  startup/read failure has no health outcome. After settlement a fresh host is
  required. Failure while starting close is surfaced without accepting further work.
- Connection setup failure with a pending write emits failed. Exceptions after entering the
  existing writer API emit uncertain conservatively, because that API deliberately
  does not expose COMMIT-stage details. Both count as failure under CA4-110. No
  payload success is inferred after any exception, including BaseException.
- The failed writer is discarded. Later ordinary requests receive a closed refusal,
  with no setup/SQL and no health outcome. retry_failed=True explicitly starts a
  fresh connection for that next request; no timer/probe/automatic retry is added.
- Successful actual mutation emits committed. Reads and successful exact no-ops emit
  no health outcome. Setup/read failures without pending durable writes also emit
  no health outcome; their errors remain visible for diagnostics. Non-writing success
  can reconcile exact work, but cannot clear persistence health without a later
  genuine commit as required by CA4-110.
- aclose requires explicit settlement first. A single shielded worker-close future
  supports repeated/cancelled close waiters. Executor shutdown never joins a thread
  on the event loop. The owner must await/rejoin close during actual lifecycle stop;
  this is not a clean-shutdown/bootstrap marker or automatic shutdown recovery.

TransactionResult values must be immutable domain results, never SQL cursors,
connections or HA objects. Failure exceptions are transient diagnostics, not
persistable projections or payload history; consumers must not retain their raw
tracebacks as a journal. Handle/future state carries only one active operation and
its original refs. Successful completion alone does not acknowledge any queue,
advance a watermark, close an epoch or prove complete independent accounting.

The future coordinator consumes settle's DurableWriteOutcome with PersistenceHealth,
then evaluates RuntimeHealthTracker outside cycles. Tests exercise that composition;
no Layer6/8 callbacks, automatic queue settlement, DAG phase observer or HA services
are introduced. For whole-transaction mutation flags, a final CycleBatchResult.inserted
or WatermarkResult.advanced alone cannot describe earlier writes in the same callback.

## Decision table and BVA

38 focused instances cover the following rows:

| Conditions | Outcome |
| --- | --- |
| fresh, pending write, mutating commit | committed; original value visible after COMMIT |
| pending retry, exact no-op | success, no health outcome |
| read-only request, non-mutating commit | success, no health outcome |
| declared read, returned mutation | reject before COMMIT, no legitimate write outcome |
| executor/connection setup fails, pending write | matched failed, retained flag from settlement |
| setup/read fails, no pending write | error, no health outcome |
| transaction fails, pending write | conservative uncertain, no success/queue ack |
| failed writer, ordinary new request | refusal, no factory/SQL/outcome |
| failed writer, explicit retry | open fresh writer; normal new attempt |
| busy or completed-but-unsettled | reject second dispatch/close |
| foreign/early/copied/duplicate result | reject without releasing active attempt |
| cancelled transaction waiter | worker continues, original handle remains |
| cancelled close waiter | rejoin same close; no new dispatch |
| close error | visible failure, executor shutdown, no further dispatch |

BVA: zero/one/two active submissions; before/after COMMIT and before/after settlement;
first failure vs repeated refusals; empty vs nonempty kind; primitive boolean vs
None/int/string; foreign loop, wrong handle/result types, original vs copied token/
result; close before any connection and repeated close. A bounded test-time event
wait prevents mutated lifecycle paths from hanging forever; it is not a product
latency/retry policy.

MC/DC on `result.mutated and not write_pending`: declared read+mutation => TT rejects;
pending write+mutation => TF commits; declared read+no mutation => FT succeeds as
non-write. Each atomic condition changes the decision independently. Other production
decisions are nested single predicates; no branch-coverage claim substitutes for MC/DC.

Properties: Hypothesis seed3145, 25 generated mutation/no-op sequences, real on-disk
SQLite. Each original completion can be waited repeatedly but settles once; exactly
one slot is active; each actual insert appears once and no-op contributes none.
Shrinking enabled; no performance deadline. The property uses a separate expected
row history, not the host's algorithm as an oracle.

## Real integration evidence

- A blocked SQLite callback leaves the coordinator responsive. Cancelling its waiter
  leaves the future alive; release yields one committed row and original completion.
- Real FactRetryQueue lease records are written with their original canonical bytes
  and CycleCommitMarker through CycleFactBatchWrite. They remain queued through wait;
  only matched committed settlement is followed by the owner's queue acknowledgement.
- An uncertain real successful COMMIT is reconciled by exact cycle replay on a fresh
  connection. That no-op leaves persistence health failing. Failed work release alone
  still leaves the no-commit-since-failure condition; a genuine later insert clears it.
- Overflow can remove the failed payload while its attempt is in flight. Settlement
  uses the owner's current retained=False and queue retry never resurrects the loss.
- Malformed result return, SQL exception and BaseException roll back on disk.

Initial fixture issue: positional Hypothesis argument targeted the wrong parameter;
changed to a named generated argument before the green baseline. Mutation review
strengthened executor capacity/non-joining shutdown and bounded event waiting.
A subsequent new-slice review reproduced a thread-start failure leaving a queued
WorkItem that a later submission could execute without its handle. The regression
failed before cancellation/permanent-close handling was added. Both dispatch and
close startup failures, callback/payload release and pending-write vs bare-setup
outcome distinction are now tested. This was uncommitted new code, not a defect in
the preceding production commit. No new product decision is claimed.

## Verification

- Focused tests: 38 passed, seed3145.
- Final mirror full V3: 2,236 passed in 15.98 s, seed3145. Actual-worktree final
  verification: 2,236 passed in 16.56 s, seed3145; Hypothesis storage in /private/tmp,
  no fallback warnings. Ruff/format/mypy and diff check also passed there.
- Ruff lint/format: passed, 133 files; mypy: passed, 50 sources.
- Mutmut final source scope: 317 total, 216 killed, 101 reviewed equivalents.
  Final status has no timeout/error/skipped. Eleven supplementary mutations killed,
  clean baseline. Details in WRITER_HOST_MUTANTS.md.
- No live HA/Pi test, complete receipt inventory, durable loss/ref mapping, recovered
  baseline, global closure, clean shutdown, planning edits, push or deployment.
  Accepted mass-eviction latency remains deferred.

Next: assign and match complete accounting obligations to these settlements, covering
facts, independent audits and continuity/loss metadata, before wiring actual watermark
and recovery ownership. Host match identity is necessary, not proof of a full prefix.

Final planning check: HEAD remains 907fdf2; Claude has uncommitted CA4-111 changes in
Layer8/registry/backlog (phone/accessibility/map list views). Read the new review and
normative Layer8 diff; no Layer0 writer/health/accounting rule changed, no contradiction
with this slice. No planning file was edited by this task.

Factory/owner requirements for integration: open_writer must create a fresh usable
SQLiteTransactionWriter on this worker whenever called; do not return an already
closed or foreign-thread connection. Operation kinds must belong to the receiving
PersistenceHealth inventory. These are trusted internal input contracts, not
additional product configuration or public HA behavior.
