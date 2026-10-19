# Layer-1 Zone candidate staging

Owner: planning Layer 1 §§6–6.1 and Layer 2 §2.7. Zone membership resolves
against a candidate Room inventory. A role binding changes only the derived
thermal-envelope membership; no manifest or active pointer is created.

## Decision table

| Member IDs | Role | Zone target | Exterior member | Result |
| --- | --- | --- | --- | --- |
| Registered, nonempty | None | N/A | Any | Accept; default all interior Rooms |
| Registered, nonempty | Thermal | Registered | No | Accept; use selected Zone membership |
| Registered, nonempty | Security | Registered | Any | Accept; thermal default unchanged |
| Unknown/empty | Any | Any | Any | Reject |
| Registered | Any | Unknown or duplicate role | Any | Reject |
| Registered | Thermal | Registered | Yes | Reject |

**Boundary values:** zero Zones, one member, empty membership, unknown member,
one and duplicate ids/roles, interior/exterior membership. The common name rule
is reused and the test covers names equal after trim and casefold.

**MC/DC:** in thermal validation, a registered target with an interior member
accepts, while an exterior member alone changes acceptance; an unknown target
alone rejects. A duplicate role alone rejects an otherwise valid binding.

**Property:** generated nonempty subsets of three registered Rooms retain exact
membership, including the exterior Room when no thermal role is bound.
Hypothesis uses `--hypothesis-seed=3145` for the full suite.

**Mutation:** `tests/v3/mutation_zone_staging.py` changed the unknown-member,
exterior-thermal and duplicate-role guards independently. All three mutants
were killed by the targeted test subset.

Verification: 12 targeted tests and 2,610 full V3 tests passed with seed 3145;
Ruff lint, touched-file format, mypy on 74 source files and diff check passed.
The repository-wide format check still reports four older files outside this
slice. No live HA or crash test was run for this pure candidate staging slice.
