# C1 Actuator channel-state active admission

Owner: planning `b74eb49b`, Layer 0 §3.5/§4.2/§5.1.1.1. This bridge binds every exact staged Actuator channel-state claim to a fixed-source producer of one prepared generation. During an active `CycleLease` it admits the pure projector's bounded value through `StateAcceptanceCoordinator.accept` with the candidate's own `when`. It uses the candidate's canonical bytes to materialize a plain bounded mapping for the Layer-1 fact builder; no HA object or raw payload enters.

## Decision table

| Candidate | Cycle/generation | Result |
| --- | --- | --- |
| First valid observation | active exact generation | available initial fact at barrier instant; unchanged repeat suppressed |
| Normalized changed edge | active exact generation | changed fact at assigned edge instant and same manual join id when manual |
| Availability loss | active exact generation | unavailable fact with undefined value at barrier instant |
| Missing fixed-source registration | staging | reject before cycle |
| Unknown Actuator/channel, out-of-interval edge, stale lease | any | reject before allocation |

The caller must forward each returned transition before another admission. It must pair a separately authenticated `actuator.manual_control` event with a manual changed fact in the same ordered durable batch; this bridge does not claim that pairing or durability has occurred.

## Five methods

- **Decision table:** Dedicated tests cover every row and the canonical value/source/claim/time fields.
- **Boundary value analysis:** An edge at the interior instant 0.5 seconds before the barrier is retained; an edge at the prior-cycle floor rejects. Duplicate initial value consumes no new order, while unavailable after available consumes one. The pure projector's 8 KiB bound and invalid facet cases remain covered by its tests.
- **MC/DC:** Admission chooses confidence and value independently from the candidate's availability: available facts retain bounded value/confidence 1; unavailable facts use undefined value/confidence None. The active-generation and exact claim guards are independently exercised by live/stale and registered/missing cases. No new compound Boolean guard is introduced.
- **Property-based testing:** Twenty seeded Hypothesis examples round-trip distinct canonical scalar facet texts through projection, JSON materialization and the fact builder, preserving exact text and barrier instant.
- **Mutation testing:** `.venv-v3/bin/python tests/v3/mutation_actuator_channel_state_admission.py` runs in an isolated copied tree. Three selected mutants were killed: replacing edge time with barrier time, dropping the bounded value, and incorrectly assigning confidence to unavailable state. No selected mutant survived.

## Verification

- Regression first: the new test module failed collection with `ModuleNotFoundError` before the bridge existed.
- 66 focused bridge/projection/coordinator tests passed with seed 3145.
- Ruff lint/format on three changed Python files, mypy on 242 V3 sources and diff check passed.
- Full V3 suite: 4,493 passed with seed 3145.

No live HA test, planning edit, push or merge.
