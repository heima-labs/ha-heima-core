# CA4-117 append cut: queue owner and SQLite interleaving

Planning source: Layer 0 §4.6 at planning HEAD `9b93c16`, CA4-117. The
implementation race review is `docs/v3/reviews/GLOBAL_CLOSURE_COMMIT_RACE_20261017.md`.

## Behavior and boundary

`FactRetryQueue.begin_global_closure` accepts the completed cycle's full append
boundary only when the old global marker has been acknowledged, no worker attempt
is active, and no fact at or before B remains queued. The caller must first have
the complete intake, full producer inventory and matched durable accounting proof
required by `compose_global_epoch_closure`; this fact-only queue cannot infer them.
The old marker stays in `closing_global_loss` while admission continues. The first
discard after B creates a separate global marker even when stream-only overflow
would normally suffice. `lease_through` refuses all facts until the old close is
settled and the new marker-only opening is acknowledged after its SQL COMMIT.
An uncertain old close remains in-flight at the queue until its exact SQL retry
settles. The host has one worker, so that retry precedes the new opening.

This slice adds no HA lifecycle/coverage publication, continuity-watermark owner,
durable epoch-id allocator, or live diagnostics. The future composition must bind
the queue cut to the same snapshot as the closure SQL, give the new epoch a stable
ID, settle exact writer attempts, and enforce the existing interruption-gap rule
on restart. The queue's `acknowledge` and `complete_global_closure` are trusted
settlement calls, not independent proof of a COMMIT.

## Five-method test evidence

| Technique | Contract cases and tests |
|---|---|
| Decision table | Prefix unsettled/active/clean; later loss absent or present; ordinary or irreducible loss; close COMMIT or rollback; opening retry or acknowledgement. `test_closure_cannot_start_with_unsettled_prefix_or_active_attempt`, `test_closure_cut_keeps_later_overflow_in_a_new_global_epoch`, `test_ordinary_later_eviction_becomes_global_and_facts_wait_for_opening`, `test_held_close_commit_forks_later_loss_and_opens_before_fact_leases`. |
| Boundary values | Completed B with zero and one append; pending fact at B rejects; a later fact at B+1 enters the new epoch; rejected late admission at B. Tests above and `test_closure_rejects_late_prefix_admission_and_requires_commit_settlement`. |
| MC/DC | `begin`: active attempt independently rejects while clean marker/prefix hold; pending prefix independently rejects while idle/clean hold; dirty marker independently rejects in `test_closure_requires_durable_old_marker_and_later_completed_cycle`. `lease_through`: closing alone and opening alone independently reject; after both clear a retained fact leases. |
| Property testing | `test_generated_later_loss_never_extends_closing_epoch`: Hypothesis varies the later cycle 3–100 and state/event kind, seed 3145. It checks old marker identity, new loss extent/invalidation, and queue budget. |
| Mutation testing | `tests/v3/mutation_global_closure_cut.py` ran four isolated targeted mutants: pending-prefix bypass, failure to globalize later ordinary loss, bypass of opening gate, and missing opening requirement. All four were killed by the focused contract tests. |

The new regression test failed on the previous queue with `AttributeError` for the
missing closure-cut API, before implementation. The real SQLite worker test holds
the close inside its transaction while admission causes the later loss, then
checks old receipt/slot and new open slot. Its rollback branch retries the same
closure before opening. It does not simulate a power loss or live HA restart.

Verification: focused runtime/storage tests 77 passed; full V3 suite 2,365 passed
with Hypothesis seed 3145; Ruff lint and mypy passed. No live HA or hardware test.
