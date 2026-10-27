# C1 candidate Layer-2 contracts for semantic staging

Planning source: read-only `b74eb49b`, Layer 4 §4.2 and §9.1–9.2. The
semantic staging caller now obtains one frozen exact `(fact_type, Location)`
value-contract mapping from a staged `RegistryCandidate`. Its keys must
match the candidate's Layer-2 state claims exactly; a Layer-0 Actuator
channel-state claim never acquires a fabricated Layer-2 contract. The
returned mapping is detached from the candidate and immutable.

## Decision table and five techniques

| Candidate | Result |
| --- | --- |
| Empty Layer-2 definitions | Three exact core household contracts |
| One registered room Sensor | Its exact room contract joins the inventory |
| Unstaged object | Reject |
| Claim/contract mismatch or non-contract value | Reject |

- **Decision table:** all four rows are covered.
- **Boundary values:** zero and one custom Sensor, absent contract, and
  wrong-type contract.
- **MC/DC:** candidate type, exact key equality and value type guards are
  independently toggled.
- **Property based:** seeded Sensor fact-type names preserve one exact room
  contract and the three core household contracts.
- **Mutation testing:** three isolated mutants bypassing the three guards
  were all killed by focused behavioral tests.

Regression first: test collection failed because the inventory module did
not exist. Five focused tests passed with seed 3145. Full V3/static gate
results are in WORKING_CONTEXT. No live HA test, planning edit, push or
merge.
