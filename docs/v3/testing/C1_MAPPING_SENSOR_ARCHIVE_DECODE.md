# C1 Mapping Sensor archive decode — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §§2.5/3–4 and CA4-151. The Layer-2
archive reconstructs typed Sensors with `MappingInterpretation`, State or
Attribute binding, Location, source-age gate and recovery observation role.
The decoder rejects other interpretation shapes and does not activate a
candidate. Fresh Sensor staging checks spatial references and producer claims;
the resumed generation handoff rebuilds the CA4-151 observation set. Full
restart composition and HA live-source validation remain future C1 work.
Numeric interpretation and Formula claim/unit validation remain outside this
block pending Claude's answer.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | State/attribute reads and absent/explicit defaults decode; power-evidence and observed roles produce their respective members. Unknown tags, fields, payloads, unit contracts and duplicate map keys reject. |
| Boundaries | One Sensor, one mapped raw value, `NO_DEFAULT` versus `False` versus `None`, 30-second source-age gate and one Recovery member. |
| MC/DC | Valid tagged mapping accepts; unknown interpretation tag alone or non-null unit contract alone rejects; changing read kind changes the observation role. |
| Property | Hypothesis generates nonempty mapping keys and verifies exact lookup after archive reconstruction. |
| Mutation | Ignoring unit-contract rejection, accepting duplicate map keys and discarding recovery role each failed focused tests. |

Focused tests: 13 passed. Full V3 suite: 3,725 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint and focused format passed; mypy 183
sources passed. Repository-wide Ruff format still reports two previously
committed Fusion files (`runtime/fusion_staging.py`,
`tests/v3/runtime/test_fusion_staging.py`), outside this change. Diff check
passed. No live HA run or whole Layer-2 bootstrap.
