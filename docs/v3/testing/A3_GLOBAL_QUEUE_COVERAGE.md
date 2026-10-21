# A3 — global overflow coverage, 2026-10-21

**Contract:** planning `e92234c`, Layer 0 §§4.0, 4.4, 4.6 and §13, with
Layer 1 canonical instant and `HouseFact` dependencies. An open global epoch
affects every required stream. Its durable closure ends the global gap; a
state key remains uncertain until its own acknowledged post-invalidation
seed. A later epoch invalidates that key again without rewriting older
historical coverage.

`ReadGlobalQueueCoverage` runs within one SQLite transaction. It reads the
durable epoch and closure receipt, then the per-epoch historical seed for each
required state key. A seed must reference a committed state fact whose
append position, canonical identity, instant and cycle marker agree with the
final invalidation generation. Missing seeds leave a known `queue_overflow`
gap; malformed evidence additionally yields `continuity_metadata_unknown`.
The caller must truthfully declare whether pending opening/closure boundaries
were acknowledged. The returned coverage is **partial**: ordinary stream
loss, process/clock interruption, source availability, retention and records
are composed elsewhere.

| Technique | Evidence |
|---|---|
| Decision table | Open/closed epoch × event/state; seeded/unseeded/wrong-generation state; valid/missing closure; acknowledged/pending boundary; first/second epoch. `test_open_epoch_affects_every_required_stream`, `test_closed_epoch_event_recovers_at_closure_but_unseeded_state_does_not`, `test_seed_recovers_only_its_state_key_at_its_instant`, `test_later_epoch_preserves_earlier_seed_but_invalidates_later_window`, corruption tests. |
| Boundary values | Before/at/after first loss, closure excluded endpoint, seed excluded predecessor and included seed instant, request after opening, seed later than requested end. |
| MC/DC | Pending acknowledgement changes trust with the same epoch; state presence changes the post-closure result while event coverage stays fixed; seed presence changes state coverage with fixed closure; valid versus wrong generation, missing marker, wrong kind and mismatched cycle instant each change seed acceptance while the other proof fields remain fixed. `first > request.end` is exercised by the first epoch before a later request; `seed_when is None or seed_when > request.end` has absent, later and within-request cases. |
| Property | Hypothesis seed 3145 generates 30 seed instants and query starts: every pre-seed interval stays incomplete and every interval starting at the valid seed is complete, under a closed epoch. |
| Mutation | `tests/v3/mutation_global_queue_coverage.py`: 4/4 selected semantic mutants killed (omit global gap, certify unseeded state, ignore fact kind, ignore invalidation generation). |

Focused suite: 13 passed. Full V3: 2,895 passed (seed 3145); mypy checked
83 sources; Ruff lint/format and diff check passed. No live HA or hardware
test ran. The reader does not independently prove the caller's pending-boundary
inventory or the closure writer's live append cut; those are owner obligations.
Historical seed references require retention-aware pruning in a later A3 block.
