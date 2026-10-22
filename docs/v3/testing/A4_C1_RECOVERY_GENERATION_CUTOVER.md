# A4/C1 Recovery generation cutover — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1/7.3/7.4 and Layer 2 §2.5. `RecoveryGenerationCutover` pushes the same frozen set from the C1 handoff to the A4 cycle owner and checkpoint owner and removes target snapshots whose resolved channel fingerprint/policy no longer match. It validates the prepared critical entries against the handoff, confirms both A4 owners were on the same prior set, and rejects an unsettled checkpoint before any owner changes. The checkpoint accepts the target owner's current coalesced snapshots as one cutover input, so a newly accepted target is not lost because it was not yet periodically staged. The caller must invoke this only after the composed manifest commit, between cycles; that active activation host remains outstanding.

Five-method evidence:

- **Decision table:** matching fingerprint retains the target across a generation id change; changed fingerprint removes it; mismatched entries reject before mutation; active write rejects before mutation; settled write permits cutover.
- **Boundary values:** one channel, no stored baseline, one pending worker attempt and one settled attempt, identical versus changed fingerprint, exact prior and successor checkpoint instants.
- **MC/DC:** the entry/set equality condition independently blocks a cutover with otherwise valid owners. The active-write condition independently blocks an otherwise valid cutover. Fingerprint equality independently controls target retention with the member and policy fixed.
- **Property based:** six seeded Hypothesis examples generate matching/nonmatching fingerprints in isolated SQLite databases and assert both in-memory and durable target counts agree.
- **Mutation testing:** isolated-copy `mutation_recovery_generation_coordination.py` killed 4/4 selected mutants: accept mismatched entries, omit checkpoint update, retain stale targets, and retain the old cycle set.

Focused 14 and full V3 3,287 passed with the session-local Hypothesis no-deadline profile for pre-existing SQLite timing variability. Ruff lint/format, mypy 135 sources and diff check passed. This mechanism does not itself prove the manifest commit, complete Actuator staging or active HA cycle invocation.
