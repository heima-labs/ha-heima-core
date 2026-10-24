# C1 Person and Actuator fingerprint snapshots — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §§2.5, 2.8 and 6. Person staging now
exposes a frozen SHA-256 fingerprint of the specified semantic tuple
`(ha_person_id, household_role, ha_user_id)`. Actuator staging exposes the
execution fingerprint it already calculates for Recovery channels, including
Actuators with no channels. The maps are candidate metadata for later impact
classification; no active generation or impact record is created here.

## Five-method evidence

- **Decision table:** unchanged Person identity and changed role/user cases;
  unchanged Actuator semantics with a display rename and changed endpoint;
  zero-channel Actuator still has one fingerprint; all maps are immutable.
- **Boundary values:** empty Person inventory and zero versus one Actuator
  channel, including policy `never`; the latter must still expose a semantic
  fingerprint even without a Recovery snapshot.
- **MC/DC:** this slice adds no compound Boolean decision. Existing staging
  validation decisions are unchanged; tests exercise its new result values.
- **Property-based:** generated Person id sets preserve exactly the declared
  fingerprint keys; generated channel ids change the Actuator fingerprint
  exactly when the controlled-channel identity changes.
- **Mutation testing:** replacing the Person role and user fields in its
  fingerprint projection, and replacing the Actuator exposed fingerprint with
  a constant, each failed focused tests. Probes disabled and purged bytecode.

Focused Person/Actuator/registry tests: 32 passed. Full V3 suite: 3,619
passed with seed 3145 and no-deadline Hypothesis profile; two benign pytest
rewrite warnings. Ruff lint/format, mypy for 173 source files and diff check
passed. No live HA test was run.
