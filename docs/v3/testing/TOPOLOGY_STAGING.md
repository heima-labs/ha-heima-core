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
