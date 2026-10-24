# C1 spatial archive decode — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and Layer 2 §§2.5–2.6. The
known Layer-2 archive now reconstructs typed Room, Zone, ZoneRoleBinding
and Opening declarations from canonical bytes. Tagged record types and
field sets are exact; Zone membership keeps canonical unique set semantics.
The declarations can be staged again against a fresh HA area snapshot, so
an area removed since commit fails bootstrap validation. Sensor, Fusion,
Actuator and declared-context definitions still need typed reconstruction
before a whole RegistryCandidate can be rebuilt.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Valid spatial records decode and restage; unknown tag, missing field, malformed or duplicate Zone membership, duplicate JSON key and unknown root type reject. |
| Boundaries | Two Rooms including exterior, one Zone/role/Opening, and HA area present versus absent at restart. |
| MC/DC | Correct tag/fields accept; wrong tag alone, missing field alone and duplicate membership alone reject; fresh HA area presence independently controls restaging. |
| Property | Hypothesis generated 15 Room display names; each survived byte archive, typed decode and equality check. |
| Mutation | Disabling tag, exact field or Zone uniqueness checks each failed focused tests. |

Focused spatial tests: 8 passed. Full V3 suite: 3,696 passed with seed 3145
and two benign pytest rewrite warnings. Ruff lint/format, mypy 180 sources
and diff check passed. No live HA run or whole Layer-2 bootstrap.
