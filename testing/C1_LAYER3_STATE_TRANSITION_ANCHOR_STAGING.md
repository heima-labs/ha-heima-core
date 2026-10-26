# Layer-3 state transition anchor prerequisite

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 3 §4.2
defines `StateTransitionAnchor` over an exact state claim, with optional
before/after `EvidenceValue` tuples. The pure stager resolves the exact state
source, copies each allowed Layer-1 evidence value into the immutable payload
representation, and seals the staged result. `None` retains the specified
any-available-value meaning. Filter matching, source-contract compatibility,
history reconstruction, retention and complete SampleBinding admission remain
with the later binding/builder owner.

| Test technique | Evidence |
|---|---|
| Decision table | No filters, primitive filters and nested EvidenceValue filters stage; event kind, wrong exact location, unknown fact, non-tuple and unsupported values reject. |
| Boundary values | Empty optional tuple is preserved, one and multiple filters, no filter (`None`), source at room versus casa. |
| MC/DC | Source kind/location, filter presence/type/value support and declaration type are exercised independently. |
| Property based | Thirty seeded safe-integer filter tuples retain their declared order. |
| Mutation | Isolated copy runner killed filter tuple guard, deep-copy removal and declaration guard mutations; no selected survivors. |

The new test first failed at collection because the module did not exist.
Eleven focused tests passed at Hypothesis seed 3145. Full-suite and static
results are recorded in WORKING_CONTEXT. No live HA test, planning edit,
push or merge.
