# C1 Layer-4 room occupancy definition staging

Planning source: read-only `b74eb49b`, Layer 4 §9.1 and §4.2. A fixed
`room_occupancy` definition now stages one `occupancy` state claim per
registered room, with categorical `absent|present` output. Its required
`occupancy.physical` input must be the exact same-room Layer-2 boolean claim.
The staged DAG and output contracts are immutable. This block validates
definitions; live resolution and optional indirect signals remain separate.

## Decision table and five techniques

| Candidate | Result |
| --- | --- |
| Valid one/two room definitions | Exact room claims and contracts |
| Disabled definition | No output claim |
| Unknown room, kind or version | Reject |
| Missing, wrong-location or wrong-type physical input | Reject |
| Duplicate resolver id or exact output | Reject |

- **Decision table:** all rows are covered by the focused tests.
- **Boundary values:** zero, one and two definitions; absent input; disabled
  output; duplicate exact output.
- **MC/DC:** kind, version, room membership, binding count and value contract
  guards are independently toggled by valid and invalid candidates.
- **Property based:** seeded permutations of two rooms preserve exact claim
  order and membership.
- **Mutation testing:** three isolated selected mutants, removing registered
  room admission, changing the required binding and bypassing value-contract
  validation, were all killed by behavioral failures.

Regression first: test collection failed for the absent staging module;
11 focused tests passed after implementation. The shared V3 suite passed
4,416 tests with seed 3145. Ruff lint/format, mypy 236 sources and diff
check passed. No live HA test, planning edit, push or merge.
