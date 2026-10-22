# C1 Recovery generation handoff for A4 — 2026-10-22

Contract: planning `0ca57a3`, Layer 2 §§2.5/3/6 and Layer 0 §7.1. The staging composer takes a validated `SensorCandidate` and the resolved channel output of Actuator staging. It includes every Sensor marked `observed` or `power_evidence` and every channel with a policy other than `never`, then builds one canonical frozen `RecoveryObservationSet`. It also hands Layer 0 exact channel fingerprint/policy identities for target cutover. Duplicate and semantically inconsistent Actuator channels are rejected; ambiguous concatenated member keys collide and reject the candidate. This is the narrow handoff composer. Full Actuator staging and atomic composed-generation activation still need implementation; passing an incomplete channel tuple would remain a caller error.

Five-method evidence:

- **Decision table:** Sensor roles none/observed/power-evidence map to excluded/sensor/power-evidence; Actuator policies never/reconcile/require-confirmation map to excluded/active/active; duplicate channel, inconsistent same-Actuator semantics and colliding member key reject.
- **Boundary values:** empty Sensor and Actuator candidates; one member; multiple channels on one Actuator; one Sensor per declared role; a slash-containing ID collision.
- **MC/DC:** Sensor inclusion changes with role while other inputs stay fixed; Actuator inclusion changes with policy while fingerprint stays fixed; same-Actuator policy and fingerprint consistency each independently trigger rejection.
- **Property based:** 30 seeded Hypothesis lists of 0–20 distinct channels assert both the frozen member count and active identity count equal the number opted in.
- **Mutation testing:** isolated-copy `mutation_recovery_generation_handoff.py` killed 4/4 selected mutants: omit declared Sensors, include `never` channels, allow mixed Actuator semantics, and omit active target identities.

Focused 7 and full V3 3,284 passed with the session-local Hypothesis no-deadline profile for existing SQLite timing variability. Ruff lint/format, mypy 134 sources and diff check passed. No active generation commit or HA cycle is claimed by this composer.
