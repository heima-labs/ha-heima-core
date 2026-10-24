# C1 Layer-2 archive envelope — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and Layer 2 §2.5. Before
bootstrap restaging, a persisted Layer-2 record now has a strict envelope
reader. It verifies the Layer-2 ref and SHA-256 digest, canonical JSON,
the exact `RegistryDefinitions` wrapper and field inventory, and four
resolved execution fingerprint maps. It returns detached canonical bytes
for declarations and resolved fingerprints. It does not yet reconstruct
typed Sensor inputs or a validated `RegistryCandidate`; core conversion
registrations and fresh HA snapshots are needed for that step.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Valid empty and Sensor-bearing candidates accept; unknown root/type/field/inventory/execution shape reject even with matching recomputed digest. |
| Boundaries | Empty and one Sensor fingerprint map, one Room, changed Room display name, wrong layer and wrong digest. |
| MC/DC | Valid shape and digest accept; valid shape with wrong digest rejects; matching digest with unknown definition type rejects; matching type with missing execution field rejects. |
| Property | Hypothesis generated 15 Room display names; canonical declaration bytes preserve each name. |
| Mutation | Removing the digest, definition type or execution field guard each failed focused tests. |

Focused archive tests: 10 passed. Full V3 suite: 3,685 passed with seed
3145 and two benign pytest rewrite warnings. Ruff lint/format, mypy 178
sources and diff check passed. No live HA run or active bootstrap restaging.
