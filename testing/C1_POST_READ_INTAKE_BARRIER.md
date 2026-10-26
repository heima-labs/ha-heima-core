# C1 input barrier after complete HA intake

Planning source: clean `b74eb49b`, Layer 0 §§4.1/4.4. The prior
`collect_active_intake` API accepted an already captured `CycleInputBarrier`
and only then read the staged HA bindings. That ordering could label a
pre-read barrier as a complete fresh intake. A regression test first failed
because no post-read capture port existed. The coordinator now takes an
explicit cycle id and a `capture_barrier` callback. It checks source health,
reads each staged binding once, rechecks source health and inventory identity,
then captures the barrier. A second identity check rejects a generation swap
during capture. The collector seals exact availability against the captured
barrier, so a foreign-cycle result is rejected. The returned evidence can
anchor `InProcessContinuity` for that generation. The callback is intended
to be `Layer01CycleRunner.capture_after_intake(lease)` in the trusted owner.
The HA adapter and active lease remain responsible for freshness and atomic
serialization; this block does not yet invoke `frozen_history_view` or claim
an exhaustive gap inventory.

## Five-method test evidence

- **Decision table:** healthy complete read with stable inventory → barrier
  once after all results and evidence issued; invalid source health before or
  after reads → no capture; visible inventory replacement during reads or
  capture → reject; wrong-cycle captured barrier → reject. Covered by
  `test_barrier_capture_follows_*`, `test_unhealthy_source_*`,
  `test_replacement_with_*`, `test_inventory_replacement_during_*`, and
  `test_capture_for_another_cycle_*`.
- **Boundary values:** zero staged sensors still requires two health checks
  and one barrier capture; one unreadable binding reports explicit false;
  capture at the exact cycle id succeeds and adjacent foreign id fails.
  The existing empty-inventory and mixed-intake tests cover these edges.
- **MC/DC:** no new compound Boolean decision was introduced. The sequential
  guards for health, inventory identity and barrier cycle each have an
  independent success/failure pair in the decision table. The owner makes no
  completeness decision from an empty read alone.
- **Property testing:** the existing Hypothesis property generates finite
  staged sensor dictionaries; every binding is read exactly once and
  `binding_count` matches the generated inventory. Seed 3145, 25 examples.
- **Mutation testing:** isolated `tests/v3/mutation_active_intake_barrier.py`
  killed three selected mutants: early barrier capture, omitted post-capture
  inventory fence, and ignored late source-health failure. No selected
  survivor.

Focused: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
tests/v3/runtime/test_active_intake.py tests/v3/adapters/ha/test_binding_reader.py
tests/v3/runtime/test_in_process_continuity.py --hypothesis-seed=3145` → 37
passed. Full V3: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini tests/v3
--hypothesis-seed=3145` → 4,397 passed. Ruff lint/format on four changed
Python files, mypy on 234 V3 sources, and `git diff --check` passed.
No live HA test, planning edit, push or merge.
