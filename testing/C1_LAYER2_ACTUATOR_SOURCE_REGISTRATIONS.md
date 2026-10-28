# C1 Layer-2 Actuator channel source registrations

Every staged Actuator channel now contributes one fixed state-source
registration. Its exact `actuator.channel_state.<digest>` claim comes from
the same function used by the cycle projector. The source uses the stable
Actuator ID, the existing `system/channel_observation` provenance shape,
and that Actuator's resolved execution fingerprint. This remains a prepared
registration, not active-generation installation or trusted HA origin proof.

## Five methods

- **Decision table:** no Actuator/channel yields no registration; one/two
  channels produce the exact declared claims; a source uses its staged
  execution fingerprint; display-only name changes preserve it while a
  recovery-policy change alters it; unregistered channel rejects.
- **BVA:** zero, one and two channel claims; identity checks on the one-channel
  path and rejection of a channel absent from the Actuator.
- **MC/DC:** no new compound Boolean decision exists. Wrong candidate type
  and missing declared claim are separate guards; source kind, ID, type,
  actor and fingerprint are independently asserted.
- **Property:** Hypothesis permutes three channel definitions and checks the
  sorted registrations and semantic fingerprint are invariant, seed 3145.
- **Mutation:** isolated baseline and three targeted mutants in
  `tests/v3/mutation_layer2_actuator_registrations.py`: wrong source kind,
  wrong source ID and missing execution fingerprint; all killed by behavioral
  assertions.

## Verification

- Focused registration/claim/projector: 25 passed; full V3: 4,796 passed,
  seed 3145.
- Ruff lint/format: passed (729 files); mypy: passed on 268 V3 sources;
  `git diff --check`: passed.
- Composed activation and trusted live HA provenance: not run.
