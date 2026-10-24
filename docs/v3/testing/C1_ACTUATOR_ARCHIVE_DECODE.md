# C1 Actuator archive decode — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §§2.5/6 and CA4-151. A stored
Layer-2 archive now rebuilds typed Actuator definitions, including Location,
channels, hold duration and power recovery policy. The rebuilt declarations
are staged against current HA entity names and core channel bindings before
they can supply a RecoveryObservationSet. An absent HA entity or removed
core binding rejects staging. Policy `never` omits its channel; `reconcile`
and `require_confirmation` include it. This is still a portion of a future
complete RegistryCandidate restart rebuild.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Three recovery policies decode and yield the expected observation membership; missing HA entity or core binding rejects; malformed tags, fields, channels and Location reject. |
| Boundaries | One Actuator, one channel, 30-second hold, zero versus one Recovery member, absent versus present live HA entity/binding. |
| MC/DC | Valid tag, channels and policy accept; wrong tag alone or malformed channels alone reject; changing policy alone changes Recovery membership. |
| Property | Hypothesis samples all three policy values and verifies each survives archive decoding. |
| Mutation | Accepting an unknown tag, discarding channels or forcing policy `never` each failed focused tests. |

Focused Actuator tests: 9 passed. Full V3 suite: 3,712 passed with seed
3145 and two benign pytest rewrite warnings. Ruff lint/format, mypy 182
sources and diff check passed. No live HA run or whole Layer-2 bootstrap.
