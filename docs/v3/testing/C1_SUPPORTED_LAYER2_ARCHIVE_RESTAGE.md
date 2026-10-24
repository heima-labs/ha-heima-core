# C1 supported Layer-2 archive restage — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and Layer 2 §§2.5/3–6.
The spatial, context, Mapping Sensor, non-Formula Fusion and Actuator archive
decoders now feed one fresh `stage_registry_candidate` pass. The resulting
canonical definition bytes and fingerprint must exactly match the stored
definition and resolved-execution projection. Changed HA entity/core channel
bindings reject. This is a supported-subset restart validator, not a complete
Layer-2 bootstrap or activation path. Other Sensor interpretations and Formula
Fusion reject pending their typed decoders and, for Formula claim/unit binding,
Claude's answer.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Three recovery policies restage to the expected set; missing HA entity/core channel and changed stored execution digest reject. |
| Boundaries | One Room, one power-evidence Sensor, one Direct Fusion and one Actuator channel; zero or one Actuator recovery member. |
| MC/DC | Matching archive/live bindings accepts; removing the HA entity alone, removing the core channel alone or changing the archived Sensor digest alone rejects. |
| Property | Hypothesis samples all three power recovery policies and checks the policy and overall fingerprint survive restart. |
| Mutation | Skipping archive byte comparison, discarding core bindings and dropping decoded Sensors each failed focused tests. |

Focused tests: 6 passed. Full V3 suite: 3,741 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint and focused format passed; mypy 185
sources passed. Repository-wide Ruff format still reports the two previously
committed Fusion files identified in `C1_MAPPING_SENSOR_ARCHIVE_DECODE.md`.
Diff check passed. No live HA run, push or merge.
