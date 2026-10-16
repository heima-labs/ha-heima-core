# Critical review after code commit 4bb9480

Reviewed after the source commit on 2026-10-16. Scope: pending_facts.py, existing
writer lease tests, new snapshot/property tests, mutation scripts, callers and
L0 §4.2/§4.4/§4.6. No correctness defect found in the implemented bounded API.

Checked every state mutation rotates the token only after successful validation;
foreign/old identities reject, equal content does not revive snapshots, drained
queues preserve append/time high-water, and snapshots share immutable prepared
objects. New revision work is O(1) per mutation; allocating a snapshot is O(n)
only on request, with no payload serialization/copy and no I/O. This is a source
complexity assessment, not a hardware throughput benchmark.

Ran a post-commit adversarial combined sequence against the actual worktree:
append two items, lease first, capture snapshot, append third, reject old snapshot,
acknowledge first prefix, preserve second/third with exact byte count, reject the
duplicate acknowledgement and confirm that rejection leaves a current snapshot
valid. Passed. git show --check passed. Full pre-commit gates: 1936 tests green,
Ruff lint/format and mypy green; mutation evidence in PENDING_FENCES_MUTANTS.md.

Remaining integration obligations (not implemented or claimed complete):

- Jointly fence stream/global marker and durable-ref state with the pending queue.
- Validate and apply a plan without yielding between the two operations.
- Define lifetime and byte accounting for evicted data still held by a writer;
  invalidating a snapshot does not release a worker's references.
- Reconcile stale receipts with invalidation generations and loss declarations;
  a lease/snapshot is never proof of durable current validity or global closure.

There is no live caller or discard API yet, so these are next-slice requirements,
not hidden guarantees supplied by require_snapshot. No source correction needed.
