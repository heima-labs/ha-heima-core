# Layer-3 future state fraction outcome staging

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 3 §4.2
defines `FutureStateFractionOutcome` over one typed state stream, a strictly
positive horizon and a nonempty closed qualifying-value subset. This pure
stager resolves the exact state claim, reads its staged value contract, and
canonicalizes boolean or categorical qualifying values. It rejects numeric,
structured and event sources because they do not supply a closed state
vocabulary for this outcome.

This result validates a declaration only. Historical reconstruction,
retention/ObservationCoverage and the resulting `[0,1]` fraction remain with
SampleBinding construction and the shared feature resolver.

| Test technique | Evidence |
|---|---|
| Decision table | Boolean and categorical subsets stage; event, numeric, unknown exact location, missing contract, unregistered category and wrong-type values reject. |
| Boundary values | One or both boolean values, empty/duplicate tuple, positive 0.001-second horizon, mutated zero-second Window and non-Window horizon. |
| MC/DC | State-kind, exact claim, contract presence, vocabulary kind, value type, membership and uniqueness have independent valid/invalid cases. |
| Property based | Thirty seeded positive horizons retain the boolean subset and exact declaration. |
| Mutation | Isolated copy runner killed boolean type, closed vocabulary and duplicate-set mutations; no selected survivors. |

The new test first failed at collection because the module did not exist.
Twelve focused tests passed at Hypothesis seed 3145. Full-suite and static
results are recorded in WORKING_CONTEXT. No live HA test, planning edit,
push or merge.
