# I6e panel checklist — isolated HA V3 lab

Reference: I4h acceptance at `51c7482c`; the reproducible HA identifiers and
definitions are in `tests/v3/live_ha/i3_prepare_composition.py` and
`tests/v3/live_ha/i4i_acceptance.py`. Use a **fresh** V3 database in the
isolated lab at `http://127.0.0.1:18823/heima`. Enter every object through the
panel form, then review the three preview blocks and apply each step. The
temporary resident's HA Person and user IDs must come from the lab session.
After "Mantieni la modifica in questa sessione", the object is only staged:
the change-set bar below the section tabs must show its ID and "Anteprima".
Only "Applica modifiche" saves it. A browser reload loses staged edits.

## 1. House

- [ ] Add Room `lab_room`: name `Lab Room`, floor `0`, enclosure `interior`, no HA area. Preview and apply.

## 2. Devices

- [ ] Add Sensor `lab_motion`: entity `binary_sensor.heima_v3_motion`, room `lab_room`, fact type `occupancy.evidence.motion.lab_motion`, mapping `on=true`, `off=false`, default `false`, admission `immediate`, correlation group `lab-pir`, recovery `observed`.
- [ ] Add Sensor `lab_casa_motion`: entity `binary_sensor.heima_v3_casa_motion`, scope `casa`, fact type `occupancy.evidence.motion.lab_casa_motion`, same mapping/default/admission/recovery, correlation group `lab-casa-pir`.
- [ ] Add Actuator `lab_light`: entity `light.heima_v3_light`, room `lab_room`, hold duration `75` seconds, one `on_off` light channel with `light_state_v1`, `ha_light_v1`, hold scope `channel`.
- [ ] Add Fusion `lab_room_physical`: input `occupancy.evidence.motion.lab_motion` in `lab_room`; one primary binding at index `0`, weights `1/1`, required for false; true/false thresholds `1/1`; room `lab_room`; `to_true` empty, `to_false=1`, unavailable grace empty.
- [ ] Add Fusion `lab_casa_physical`: input `occupancy.evidence.motion.lab_casa_motion` in `casa`; otherwise the same binding, thresholds and stability, with `casa` as output scope. Preview all five and apply.

## 3. People

- [ ] Add Person with the temporary HA Person ID and temporary resident HA user ID; household role `resident`. Preview and apply.

## 4. Automations and authority

- [ ] Add guard profile `lab_occupancy`: subject room `lab_room`; one occupancy binding, version `1`, fact type `occupancy`, scope `casa`, pass value `present`.
- [ ] Add Reaction `lab_entry_on`, display name `Lab entry lights`: descriptor `routine.actuation_bundle` version `1`; subject room `lab_room`; `occupancy` transition in that room `absent→present`; empty-axis canonical envelope; one member `lab_light/on_off`, intent `light_state`, `power=true`; guard `lab_occupancy`; no timing path or delay.
- [ ] Add Reaction `lab_vacancy_off`, display name `Lab vacancy lights`: same descriptor, subject, envelope and guard; transition `present→absent`; one member `lab_light/on_off`, `power=false`; timing path `room_vacancy_return_delay`, minimum/seed/maximum delay all `60` seconds. Preview all three and apply.
- [ ] In the panel, add the temporary resident Person to consent authority, promote **both** Reactions, and sign in as that resident to grant consent to **both**. Confirm each immediate action. Both automations must reach `automatic`.

## 5. Independent verification and behavior

- [ ] Claude reads the committed composition through `objects/list` or `objects/get` and compares each full saved definition and object ID against the reference above, including empty/null fields, not merely the object count. Record the generation, mismatches and final verdict. Also inspect the authority/consent heads.
- [ ] Repeat I4h: entering the room with casa present turns the light on once; leaving produces an off only after room Fusion dwell plus the 60-second seed; return before due cancels off; after a physically confirmed command, external light divergence opens the channel hold and Heima does not overwrite it until expiry.
- [ ] Revoke one Reaction's consent and verify that Reaction stops while the other can still act; disable the other and verify it stops. Restart: old hold and timer do not resume, and a new vacancy transition waits the full interval. Record physical confirmation and durable decision/apply/target facts, plus any deviations.
- [ ] Close the isolated session: revoke temporary tokens, remove temporary users and Person, restore the prior lab config byte for byte, and verify the tokens are rejected. Do not touch `docs/assets/heima-avatar-kit/`.
