# Layer-3 time-to-event outcome staging

Date: 2026-10-26. Planning `b74eb49b` was clean and read only. Layer 3
§4.2 defines `TimeToEventOutcome` with an exact event source, positive
horizon and optional matching `EvidenceValue` filters. CA4-159 supplies
the exact event producer inventory. This pure stager resolves that inventory,
revalidates the `Window`, detaches mutable filter values and seals its result.

The first matching event after the anchor and right-censoring at the first
coverage gap remain historical sample-builder work. This declaration alone
does not treat an absent event as observed or censored.

| Test technique | Evidence |
|---|---|
| Decision table | Exact event claim stages with absent/present filter; type-level-only, wrong room, state-kind and unknown fact reject. |
| Boundary values | Positive fractional horizon, one-day horizon, forged zero-second Window, non-Window inputs, empty/one filter and mutable nested EvidenceValue. |
| MC/DC | Exact declaration and event persistence kind reject independently; horizon type and validity reject independently; filter presence, tuple type and value support have separate cases. |
| Property based | Thirty positive seeded horizons retain the exact event source. |
| Mutation | Isolated copy runner killed Window revalidation, filter detachment and exact-event-claim guard mutations; no selected survivors. |

The new test failed at collection before implementation because the module
did not exist. Twelve focused tests passed at Hypothesis seed 3145. Full-suite
and static results are recorded in WORKING_CONTEXT. No live HA test,
planning edit, push or merge.
