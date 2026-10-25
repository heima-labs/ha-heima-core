# C1 CA4-153/156 Formula contracts and archive restage

Planning `aa8ed5b` (read only), Layer 2 §§2.3, 5.3, 9. The core Formula
registry now requires a pure output declarer. Candidate staging resolves
non-self contracts in Fusion DAG order, compiles configuration, declares the
output with `None` self slots, then validates with those slots filled. It
rejects a validator that changes the declared contract, structured inputs or
outputs, unauthorized self positions, and mismatched numeric units. The
active plan contains the declared output and runtime Formula results are
checked against it. The typed archive decoder rebuilds Formula configurations
and restages them through the same candidate path.

Regression first: the self-memory/DAG test failed before migration because
`RegisteredFormula` had no `declare_output_contract`; the runtime result test
accepted an integer for a declared boolean output; the archive restage test
failed because the restage entry point had no Formula registry parameter.
Each passed after implementation. The validator output-change and structured
output cases were added as direct contract regressions.

Decision table: numeric difference accepts two matching units and rejects
`°C` versus `%`; hysteresis receives `(numeric(°C), boolean)` after declaring
boolean from `(numeric(°C), None)`; the validator may enrich configuration but
cannot replace that boolean output. Archive decode accepts a canonical
Formula map, rejects duplicate keys, and requires a registered core formula.
Boundary values: zero versus one self-memory slot, same versus different
output contract, registered versus missing Formula, and two identical archive
map keys. MC/DC: the tests vary the independent conditions for self position,
unit equality, output equality and archive registry presence while keeping
the other conditions valid. A new Hypothesis property varies the canonical
numeric source unit across `°C`, `%` and `W/m²` and checks that the difference
output follows it while hysteresis stays boolean. Existing Fusion and archive
properties remained green in the full V3 suite.

Three temporary source mutations were killed by targeted tests and restored:
invert declared-output equality in `fusion_staging.py`; ignore duplicate
Formula configuration keys in `decode_layer2_fusion.py`; invert runtime
output-kind validation in `formula_registry.py`. Each targeted pytest command
exited nonzero. Full V3 suite: 3,862 passed with seed 3145 (two benign pytest
rewrite warnings); focused numeric Formula tests: 5 passed. Ruff lint and
focused format checks, mypy 193 sources, and diff check passed. The two
pre-existing Fusion format-drift files were excluded from the format check.
No live HA run, planning edit, push or merge.
