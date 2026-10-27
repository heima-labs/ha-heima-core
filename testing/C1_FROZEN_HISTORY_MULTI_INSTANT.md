# C1 frozen-history multi-instant barrier

Owner: planning Layer 0 §3.5 and §4.1. The capture adapter and immutable frozen-view validator previously required every same-cycle record to have `fact.when == barrier.when`. A valid observed edge in `(previous_when, barrier.when)` was therefore rejected even when its append ordinal was included in the barrier.

Both boundaries now accept a same-cycle interior instant if the record is at or before the barrier instant and its ordinal is at or before `max_append_ordinal`. They still reject future time, future cycle and post-barrier ordinal independently. The state and event window inclusion rules remain unchanged: state uses a closed start with one predecessor; events use an open start. The coordinator and trusted buffers remain responsible for enforcing the prior-cycle lower bound and ordered append instants. This block does not grant observation completeness; callers still supply explicit coverage evidence.

## Five methods

- **Decision table:** A current-cycle state and event at an interior instant are visible; a barrier-time event is visible; a future-time record, a future-cycle record and a post-barrier ordinal each reject.
- **Boundary value analysis:** The tests cover the open start at second 90, interior seconds 91–99 and barrier second 100; the state predecessor at second 90 remains in the closed-start timeline.
- **MC/DC:** Time `> barrier`, cycle `> barrier.cycle_id` and ordinal `> max_append_ordinal` are independently exercised with the other conditions false. Their separate rejection paths remain in place.
- **Property-based testing:** Nine generated interior seconds preserve the same-cycle event through capture; the existing generated state-predecessor test verifies retention of the latest predecessor.
- **Mutation testing:** `tests/v3/mutation_frozen_history_multi_instant.py` killed three isolated mutants: reinstating exact barrier time in capture, reinstating it in frozen-view validation, and allowing future-time capture.

## Verification

- Regression first: both new same-cycle interior tests failed with `History buffer crossed the barrier ordinal` / `History capture crosses the intake ordinal` before the fix.
- Focused frozen-history capture and view tests: 23 passed, seed 3145.
- Ruff lint/format on the five block files, targeted mypy on both changed modules, and diff check passed. Repository-wide mypy reported three errors in concurrently edited `semantic_static_candidate.py` and `composed_semantic_state_generation.py`; neither belongs to this block. Repository-wide Ruff lint reported two import-order errors in the semantic tests, and its format check reported semantic-file drift plus one pre-existing mutation script.
- Full shared V3 suite: 4,528 passed with Hypothesis seed 3145.

No planning edit, push or merge.
