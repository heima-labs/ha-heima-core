# CA4-118–126 people model: critical contract review

Reviewed planning `feat/v3-planning` at clean HEAD `bea1204`, the authoritative Layer 0, 2–6 and 8 contracts, CA4-118–126 reviews, and `docs/specs/v3/contract_registry.json`. This is a request for developer decisions; the planning worktree was not edited. `python3 scripts/check_v3_specs.py` passed: 8 layers, 149 mapped contracts, 126 issues (0 open), 102 reviewed slices. That checker reports structural consistency, not the semantic cases below.

## P1 — calendar horizon is not proved sufficient

- **Contracts:** Layer 2 §2.9 `household.planned_absence`; Layer 5 §7.1 minimum absence and recovery; Layer 3 §6 thermal parameter; registry `L2-DECLARED-CONTEXT`, `L5-COMFORT-TRAJECTORY`.
- **Gap:** Layer 2 fixes the horizon at 14 days and says it must exceed the seven-day minimum ceiling plus the largest recovery duration. Layer 3 only requires a finite positive recovery-duration bound; no cross-layer stage rule caps it below seven days. Layer 5 separately allows `conservative_recovery_duration > 7 days` and emits `recovery_beyond_horizon`, which still permits a duration over 14 days.
- **Failure:** A valid parameter with a ten-day conservative recovery duration makes `7 + 10 > 14`; a long calendar absence is clipped at day 14 and the stated horizon invariant is false. Depending on timing, the descriptor may mistake an unknown real end for a usable boundary.
- **Decision requested:** Either bound admissible recovery duration so the horizon inequality is always true, or replace the absolute sufficiency assertion with a conservative clipped-end rule and an explicit abstention case. Add a parameter-at-boundary and clipped-end acceptance case.

## P1 — last-resort recovery answer depends on Layer-6 reachability without a snapshot contract

- **Contracts:** Layer 0 §7.4.1 and §5.1.3; Layer 6 §5.1–5.3; registry `L0-RECOVERY-CONFIRMATION` → `L6-RECIPIENTS` → `L5-REACTION-AUTHORITY`/`L2-PERSONS`.
- **Gap:** The registry graph has no formal cycle, but Layer 0 must inspect the *active Layer-6 generation* at the response's cycle input barrier. Layer 6 resolves recipients at delivery time. The contract does not say how the response barrier obtains an atomic reachability snapshot, or what happens before a Layer-6 generation is active during restart/recomposition.
- **Failure:** A non-resident administrator answers minutes after restart while the recipient generation is not yet restored. Treating the missing generation as “no resident endpoint” grants the last-resort exception early; treating it as reachable forever can reject the only available administrator.
- **Decision requested:** Define a typed, generation-bound reachability projection supplied to the response owner, its barrier consistency rule, and an explicit unavailable/restart outcome. Test response racing a recipient edit and response before Layer-6 activation.

## P2 — `presence.evidence.*` remains contradictory across Layer 2 sections

- **Contracts:** Layer 2 §2.4 Sensor cardinality, §2.7 physical-evidence quality, §2.8.1 Person-derived evidence.
- **Contradiction:** §2.4 says exactly `occupancy.evidence.<kind>.<sensor_id>` is administrator-staged with physical evidence policy and *every other Sensor* leaves those fields absent. §2.7 still says “either reserved evidence namespace” and “every sensor” there declares both fields. §2.8.1 creates core-derived `presence.evidence.person.*` Sensors, without saying that the §2.7 staging/policy rule excludes them.
- **Failure:** An implementation may admit an administrator-staged household-person evidence Sensor, or reject core-derived presence evidence for lacking physical-admission settings.
- **Decision requested:** State that administrator Sensor staging reserves only `occupancy.evidence.*`; core-derived `presence.evidence.person.*` has its own fixed contract. Remove the “either namespace” statement and add acceptance/rejection cases for each producer path.

## P2 — person-classification admission lacks a checkable staged attribute

- **Contracts:** Layer 2 §2.4 and §2.7, `occupancy.evidence.<kind>.<sensor_id>`.
- **Gap:** A `<kind>` containing person is allowed only when the interpretation maps an explicit person classification. The staged Sensor has a generic mapping interpretation and no declared normalized classification field or validation rule tying the HA state vocabulary to `<kind>`. The text calls `<kind>` opaque in the physical evidence formula.
- **Failure:** A camera mapping from generic `motion` to `True` can claim `occupancy.evidence.vision_person.front_camera`; staging cannot distinguish it from an explicit `person` classification using the contract fields.
- **Decision requested:** Define the staged interpretation metadata or precise mapping validation that proves explicit person classification, or state this is administrator responsibility and adjust the purported staging guarantee. Add a generic-motion masquerade acceptance case.

## P2 — live behavior egress checks less household context than training

- **Contracts:** Layer 3 §4.2 household-context censoring and live egress; registry `L3-HOUSEHOLD-CENSORING`.
- **Contradiction:** Historical behavior samples are censored when a guest stay overlaps *any feature, outcome or member slot* in a guest room. Live egress abstains when context “would censor its subject” only. The subject may be a living room while a declared feature reads a guest bedroom.
- **Failure:** Training excludes that binding's stay-period samples, yet live inference can emit a household-behavior prediction from the guest-bedroom feature during the same stay.
- **Decision requested:** Make live egress apply the same bound-slot predicate as historical construction, or explicitly define a narrower live policy and justify its calibration. Add the cross-room subject/feature case.

## P2 — physical-control forgery is absent from explicit acceptance list

- **Contracts:** Layer 0 §5.1.1 and §13 source non-forgeability acceptance; CA4-119.
- **Gap:** §5.1.1 requires a core-approved physical adapter and fresh non-forgeable edge identity. §13 lists propagated user context, unregistered channel and duplicate identity, but no attempted spoof of the `physical` actor type or adapter identity. A structurally valid `FactSource` is not proof of authority.
- **Failure:** A plugin or raw HA event supplies `actor_type="physical"` and a novel edge id; an adapter that trusts shape can emit `actuator.manual_control` and create a hold or learner evidence.
- **Decision requested:** Add an acceptance case requiring the adapter registration/ingress proof to be re-derived at the trusted Layer-0 boundary, rejecting forged physical provenance even with a valid channel and new id.

## Checked without a further finding

- Layer 0 §5 expressly permits `kind="user_response", actor_type="physical"` with no `UserActor` for a verified physical adapter; its user-actor presence invariant is compatible with this.
- Layer 2 §2.8.1 uses full tracked-resident availability weight, a positive true dwell, and diagnostics for untracked residents; those are coherent with Layer 5's return-confirmation gate. The untracked-resident limitation is an explicit approved behavior.
- Layer 0 §4.1 stages Layer-2 calendar requirements before the barrier; Layer 2 §2.9 keeps panel declarations outside the generation. Layer 5 §3.2/§7.1 reads the Layer-2 fact; the 14-day arithmetic issue is above.
- Layer 4 §2 uses declared same-cycle upstream slots and topological resolver order, covering `occupied_without_residents` after casa occupancy and household presence.
- Layer 5 §3.2 defines pause as `not_ended` and names `occupancy.departure`/`presence.return` reevaluation. §7.1 names `recovery_beyond_horizon`; the numerical bound issue is above.
- Layer 6 §4.2/§5.2–5.3 limits `house` to occurrences carrying `house_delivery`, never applies fallback to empty `house`, gates guests on an active stay, and gives house endpoints no buttons. Layer 8 §4.1/§9.8.1/§13 states text registers, control-scope precedence, declaration commands and read-only context entities.
- Layer 5 §7.5 gives per-instance posture activations, weather-protected opening exclusion, check-specific delay bounds and a casa `check_alarm` subject without an endpoint. No additional contradiction was established in those rules.
