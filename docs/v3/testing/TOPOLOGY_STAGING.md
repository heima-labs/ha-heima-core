# Layer-1 Topology candidate staging

Authority: planning Layer 1 §7 and Layer 2 §2.7. Only Opening records are
authored. Connections, exposures, enclosure and floors are derived from the
candidate Room inventory. This value is not an activated RegistryGeneration.

## Decision table

| Type | Other side | Floors | Passage constraints | Result |
| --- | --- | --- | --- | --- |
| Door | Room or outside | Same or different | N/A | Connection |
| Window | Room or outside | Same | N/A | No connection; exterior orientation contributes exposure |
| Door-window | Room or outside | Same | N/A | Connection and possible exposure |
| Passage | Interior Room | Same or different | Owner interior, no orientation | Connection, never exterior |
| Window/door-window | Room | Different | N/A | Reject |
| Passage | Outside or exterior Room | Any | Any | Reject |
| Any | Unknown Room or duplicate Opening ID | Any | Any | Reject |

**Boundary:** empty topology, one and duplicate IDs, same and different floors,
interior/exterior and outside, orientation absent/present, repeated orientations.

**MC/DC:** passage rejection independently changes with outside, owner enclosure
and orientation; cross-floor rejection independently changes with floor mismatch
and opening type. The tests hold the other predicates in valid configurations.

**Property:** all permutations of three exterior window orientations produce
the same sorted exposure set, independent of declaration order.

**Mutation:** `tests/v3/mutation_topology_staging.py` independently removed the
passage, cross-floor and exposure rules; all three mutants were killed.

Verification: 11 targeted and 2,621 full V3 tests passed with seed 3145;
Ruff lint, touched-file format, mypy on 75 sources and diff check passed.
The repository-wide format check was not repeated after this slice; its
previous check reported four older files outside the touched set. No live HA
or crash test ran for this pure candidate staging slice.

## Follow-up: explicit Opening-name collisions (2026-10-19)

Layer 2 §2.7 also requires effective Opening names to be unique within their
owning Room. Three new regressions first failed on the committed staging code:
trim/casefold, Unicode NFC and ASCII case collisions were all accepted. The
stager now rejects duplicate **explicit** names after the shared Room-name
normalizer, keyed by owning Room.

| Explicit names | Room | Result |
| --- | --- | --- |
| Both present, equal after normalization | Same | Reject |
| Both present, distinct | Same | Accept |
| Both present, equal after normalization | Different | Accept |
| Missing names | Any | Prior structural validation only |

- **Decision table:** the rows above have direct tests.
- **Boundary:** explicit length 64 accepted and 65 rejected; empty topology,
  absent names, same/different Room and NFC-equivalent strings are exercised.
- **MC/DC:** holding the normalized names equal while changing Room changes
  collision to acceptance; holding Room equal while changing the name does the
  same. Absent names bypass the explicit-name branch.
- **Property:** Hypothesis generates uppercase ASCII names of length 1–10;
  the same-room lowercase form always collides (seed 3145).
- **Mutation:** a fourth targeted mutant disables the collision test and is
  killed by the regressions under the stricter mutation-result gate.

This is a **partial** §2.7 fix. The repository has no authoritative renderer
for composed fallback Opening names in every shipped locale. Collision checks
between fallback and explicit names, and between fallback names, remain open.
No manifest activation or HA runtime behavior is inferred from this candidate.
