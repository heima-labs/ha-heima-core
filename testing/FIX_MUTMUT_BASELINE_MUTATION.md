# FIX-MUTMUT-BASELINE mutation evidence

The 40 ms `fast_room_exit` fixture let generated Room vacancy mature when a
mutmut cycle exceeded that time. The six marked tests retain the generated
120 s dwell. Before the fix, `MUTANT_UNDER_TEST=stats` reproduced 4 calls
instead of 3 in `test_failed_active_batch_retries_all_cycles_in_one_write`.
The original three marked tests then passed 5 of 5 runs (15 test passes).
Claude's deterministic census used an autouse wrapper that delayed 100 ms
before every `HAActiveCycle.run_once` in each `fast_room_exit` test file except
`live_ha`: three more tests failed. With those tests marked, `test_active_cycle.py`
passed 105 of 105 in two delayed runs; all other delayed files passed.

Mutmut copies of `pytest-v3.ini`, `conftest.py`, `test_active_cycle.py`, and
the two survivor-resolution test files were refreshed. Both clean baselines
passed before mutant execution.

| Target and base | Initial status | Changed-line survivors and resolution |
|---|---|---|
| `failing_edit_recovery.*`, `d3af7408` | 65: 56 killed, 6 survived, 3 timed out | Five behavioral survivors (4, 9, 10, 53, 55) killed by initial-failure retry, matched missing-identity and unknown-reference decision rows. Mutant 38 changes only the runtime-neutral `cast` type argument. |
| `x_decode_layer5_definition*`, `48a98747` | 262: 192 killed, 70 survived | 44 unchanged-line survivors excluded; 7 message-only equivalents. The changed default-validation mutant (1) and 18 error-construction mutants were killed by two reaction decoder validation rows, checked individually in `mutants/`. |

Recovery decision tests: 12 passed. Decoder and recovery focused tests: 23
passed. No non-equivalent changed-line survivor remains after those tests.
