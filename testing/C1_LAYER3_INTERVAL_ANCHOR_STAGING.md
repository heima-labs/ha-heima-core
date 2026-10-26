# Layer-3 interval anchor staging prerequisite

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 3 §4.2
requires an `IntervalAnchor` to use a positive `Window` of at least five
minutes. The pure stager revalidates the Window, enforces that floor and
returns a result that cannot be constructed directly. It schedules no
engine-cycle timer and does not admit a complete SampleBinding.

| Test technique | Evidence |
|---|---|
| Decision table | Concrete `Window` at or above the floor stages; absent, scalar, boolean, text and arbitrary object intervals reject. |
| Boundary values | 299.999 seconds rejects; 300 seconds and 86,400 seconds stage; a mutated zero-second Window rejects. |
| MC/DC | Declaration type, Window type, Window validity and five-minute floor each have independent valid and invalid cases. |
| Property based | Thirty seeded positive intervals at or above 300 seconds retain their exact duration. |
| Mutation | Isolated copy runner killed floor, Window revalidation and Window type mutations; no selected survivors. |

The new test failed at collection before implementation because the module
did not exist. Ten focused tests passed at Hypothesis seed 3145. Full-suite
and static results are recorded in WORKING_CONTEXT. No live HA test,
planning edit, push or merge.
