# Layer-3 PointOutcome staging prerequisite

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 3 §4.2
requires `PointOutcome` to read an exact typed state claim at the anchor instant
or a positive future horizon. The pure stager checks the `Window` contract,
resolves the same exact state `FactSlot` used by features, and returns a result
that callers cannot construct directly.

This is one outcome declaration. Complete SampleBinding admission still has to
enforce the cross-anchor rule that a transition or event anchor needs a strictly
positive point horizon. Historical coverage, family validation and learner
retention are not claimed by this result.

## Test design and evidence

| Technique | Evidence |
|---|---|
| Decision table | State claim with `None` or positive horizon stages; event kind, unknown fact, wrong exact location and invalid horizon type reject. |
| Boundary values | Anchor-instant `None`, 0.001-second positive Window and long Window; a mutated zero-second Window is rejected by revalidation. |
| MC/DC | Declaration type, horizon presence, horizon type, exact state kind and location each have valid and invalid cases. |
| Property based | Thirty positive generated horizons retain the declared exact source. |
| Mutation | Isolated copy runner killed declaration guard, horizon type and Window revalidation mutations; no selected survivors. |

Focused tests: 15 passed at Hypothesis seed 3145. The full V3 suite and static
checks are recorded in the associated WORKING_CONTEXT checkpoint. No live HA
test, planning edit, push or merge.
