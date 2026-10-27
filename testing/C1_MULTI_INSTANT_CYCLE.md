# C1 ordered multi-instant cycle admission

Owner: planning `b74eb49b`, Layer 0 §3.5, §4.0–4.2 and §5.1.1.1. The active runner passes `CycleTick.previous_when` to the state coordinator, which rejects a clock/coordinator mismatch. A coordinator may also receive the durable floor at construction for direct use. Accepted state facts and event occurrences may use distinct nondecreasing instants in `(previous_cycle_instant, cycle_instant]`; equal instants remain concurrent. The coordinator's shared order serializes both fact kinds. The two short-term buffers retain this order and no longer demand one instant for the entire cycle.

Trusted ingress can call `normalize_ingress_instant` before constructing an edge or fact: source time at/before the previous cycle floor rises to floor + 1 µs; a time behind an already assigned ingress or allocated fact rises to the latest assigned instant, even when an intervening edge produced no fact; a future source time rejects. The original source timestamp is not retained. The runner binds its clock floor at begin so a post-restart edge cannot bypass the durable lower bound.

## Decision table

| Candidate time | Prior accepted time | Result |
| --- | --- | --- |
| strictly after previous cycle, at/before barrier | absent or no later | accept with exact time and next order |
| equal to prior accepted time | same | accept as concurrent fact |
| earlier than prior accepted time | later | reject before order |
| at/before previous cycle instant | any | reject direct admission; ingress normalizer raises it to floor + 1 µs |
| after barrier | any | reject direct admission and ingress normalization |
| clock previous instant differs from coordinator seed | any | runner begin rejects |

## Five methods

- **Decision table:** State, event and runner regression tests exercise every row, including mixed admitted times, no order after rejected state candidates and two normalized ingress edges without an intervening fact.
- **Boundary value analysis:** Previous instant, previous + 1 µs, barrier and barrier + 1 µs; equal versus decreasing same-cycle times; first post-restart cycle with durable floor; same-cycle increasing records in both buffers.
- **MC/DC:** Coordinator interval guard independently rejects upper and lower violations while an in-range time passes. Its order guard independently rejects a regression. Buffer guards distinguish same-cycle increasing from decreasing and later-cycle strict advance. The runner's mismatch guard distinguishes matching/absent/mismatched floor.
- **Property-based testing:** Twenty seeded Hypothesis examples generate sorted unique microsecond offsets within one cycle and assert exact preserved instants and increasing append ordinals. Existing state/buffer properties remain green.
- **Mutation testing:** `.venv-v3/bin/python tests/v3/mutation_multi_instant_cycle.py` copies the package/tests to an isolated temporary tree and kills seven selected mutants: upper bound, lower bound, normalized-ingress cursor, both buffer time restrictions, event allocator losing the event time, and runner losing the clock floor. No selected mutant survived.

## Verification

- Regression first: `test_fact_instants_preserve_order_inside_cycle_and_reject_bounds` failed with `TypeError` for missing `when` support before implementation; event and buffer tests likewise failed under their old one-instant checks.
- 128 focused coordinator/event/buffer/runner/fusion tests passed with `--hypothesis-seed=3145`. The two existing fusion deadline fixtures now seed their fresh clock from the prior completed cycle instant.
- Ruff lint/format on 12 changed Python files, mypy on 240 V3 sources, and `git diff --check` passed.
- Full shared V3 suite: 4,459 tests passed with `--hypothesis-seed=3145`.

No live HA test, planning edit, push or merge. The trusted HA adapter still must use the normalized assigned instant when constructing its edge and the verified manual-control event; the durable batch owner must pair the resulting facts atomically.
