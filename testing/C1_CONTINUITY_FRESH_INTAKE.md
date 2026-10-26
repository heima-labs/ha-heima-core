# C1 continuity anchor from complete fresh intake

Planning source: clean `b74eb49b`, Layer 0 §§4.1/4.4. The process-local
continuity owner is now bound to one staged generation and accepts its first
observation anchor only from `CompleteIntakeEvidence`. A bare
`CycleInputBarrier` has no source-health or binding-availability proof and is
rejected. An intake sealed by `HAIntakeCollector` contains one current-cycle
result for each staged binding, including an explicit unavailable result, and
a valid source-health decision. The owner rejects a foreign generation before
changing its observation anchor. The HA adapter remains responsible for
actual freshness, active-generation identity and complete producer reporting;
this change does not grant durable-boundary authority or connect the port to
the cycle runner.

## Five-method test evidence

- **Decision table:** bare barrier → reject; complete intake from other
  generation → reject; failed health or missing binding → no evidence issued;
  matching complete intake with `available=False` → establish observation;
  repeated establishment → reject. Cases are in
  `test_bare_barrier_and_other_generation_*`,
  `test_failed_health_or_missing_binding_*`, and
  `test_no_fresh_intake_*`.
- **Boundary values:** zero accepted availability values before collection,
  one required binding absent versus present, false availability as a valid
  result, matching versus mismatching generation, and an already established
  anchor. Existing `test_empty_staged_generation_*` checks that a staged zero
  binding generation still needs valid health.
- **MC/DC:** the new admission uses sequential type, generation, and
  one-shot guards; no new compound Boolean decision exists. Each guard is
  independently toggled by the decision-table tests while the preceding
  guards succeed. The existing process-trust compound remains covered by the
  prior `C1_IN_PROCESS_CONTINUITY.md` evidence.
- **Property testing:** Hypothesis generates 30 nonempty foreign generation
  suffixes; none can establish observation. Existing generated gap properties
  still pass with intake evidence. Seed 3145.
- **Mutation testing:** isolated
  `tests/v3/mutation_in_process_continuity.py` killed two newly selected
  mutants, bypassing the intake type and generation guards. Four prior
  selected owner mutants also remained killed; no selected survivor.

Focused: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
tests/v3/runtime/test_in_process_continuity.py
tests/v3/runtime/test_intake_evidence.py tests/v3/runtime/test_active_intake.py
--hypothesis-seed=3145` → 45 passed. Full V3
`.venv-v3/bin/python -m pytest -q -c pytest-v3.ini tests/v3
--hypothesis-seed=3145` → 4,374 passed. Ruff lint/format on three changed
Python files, mypy on 232 V3 sources,
and `git diff --check` passed. No live HA test, planning edit, push or merge.
