# C1: Actuator candidate inventory — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§2.4/2.7/6 and Layer 0 §7.1. `stage_actuators` validates immutable candidate endpoint ownership, Location and optional Opening references, exterior exposure, explicit-name collisions and logical channels. Live HA fallback names are read at render time and do not constrain staging. A channel must match one supplied core binding for its HA domain; `changed_facets` requires that binding's complete-facet declaration. The staged output freezes derived `weather_exposed` and sorted `ResolvedRecoveryChannel` identities, including a semantic fingerprint over endpoint, place, weather, hold policy and channel binding semantics. A zero-channel observation-only Actuator is valid.

Five-method evidence:

- **Decision table:** observation-only versus channel Actuator; room/exterior Opening; missing/passage/wrong-room Opening; compatible/missing/wrong-domain core binding; channel/changed-facet hold.
- **Boundaries:** duplicate endpoint, id, channel and explicit name; interior versus exterior exposure; valid versus absent HA entity snapshot. An explicit name may match a separate endpoint's live HA fallback name.
- **MC/DC:** the independent Room-exterior and Opening-exterior conditions admit an exterior claim; channel kind/contract/adapter and HA domain determine binding; changed-facet scope and proof jointly determine admission.
- **Property based:** generated 1–15-character channel ids change the execution fingerprint except for the identical id.
- **Mutation:** four selected mutants killed: shared endpoint, interior exterior claim, unproven changed facets and weather omitted from the recovery fingerprint.

Focused 14 and full V3 3,385 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 147 sources and diff check passed. One test composes staged channels into CA4-151/152's `RecoveryGenerationHandoff` without a live registry lookup.

This is candidate staging only. The supplied binding registry is not yet the installed, closed core registry with complete facet-size proof or concrete Layer-5 translation. C1 still needs Fusion, cross-registry names and full generation composition; C3 must not activate this candidate by itself.
