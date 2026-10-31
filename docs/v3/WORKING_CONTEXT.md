# V3 implementation working context

Current state only. Overwrite this file rather than append checkpoints; keep it under
~200 lines. Approved implementation decisions live in `IMPLEMENTATION_DECISIONS.md`,
CA4 alignment in `CA4_RECONCILIATION.md`, and acceptance criteria in
`DEVELOPMENT_PLAN.md`. Read archive history only for a specific question.

## How to update (end of every slice, before yielding on unfinished work)

1. Rewrite "Verified state" and "Current slice" in place.
2. Move a finished slice to one line in "Recently completed" (drop oldest beyond 10).
3. Put an approved implementation decision in `IMPLEMENTATION_DECISIONS.md`; a question
   awaiting the developer goes under "Open decisions".
4. Never claim a test ran when it did not; say "not run".

## Verified state — 2026-10-31

- Implementation: `feat/v3-implementation`. I1, I2 and I3 are accepted in the
  isolated HA V3 lab on port 18823. I3 persisted independent room/casa physical
  and semantic occupancy, one observed casa departure after 120-second false
  dwell, and restored absent after restart without a duplicate episode. The
  full V3 suite passed after I3b: 4,543 tests; I3c used focused lab, Ruff,
  mypy and code-economy checks. Both I1 lab users' test tokens remain revoked.
- Current production path: I1 composed websocket first start, I2 active HA
  Sensor/Actuator/Fusion cycle and durable queue, I3 Layer-4 occupancy and casa
  transition episodes. I4a replaced the provisional binary channel with the
  CA4-168 core light row; the isolated lab persisted on/off, availability break
  and recovery baseline through the active cycle. I4b stages a direct
  `routine.actuation_bundle` with its required casa occupancy guard, compiles
  the core power-only light translation and archives/restages the Layer-5
  record. Its first-install websocket preview/apply and object queries passed
  on the isolated lab before and after restart; no HA command path is enabled.
  I4c adds persisted Reaction authority and resident consent transitions,
  consent-authority Person bindings, and typed HA governance commands. The
  final full V3 suite passed: 4,574 tests. Test-only-reachable modules:
  69 → 69. Guard count: 684.
- Planning (read only): `../ha-heima-component-v3-planning`, branch
  `feat/v3-planning`, HEAD `7d5dba97`. CA4-168/169/170 define the Initial-V3
  light channel, translation, sole vacancy-delay permission and eight-member
  routine bundle limit. Their status
  is reconciled in `CA4_RECONCILIATION.md`.
- P-16 order: I1 → I2 → I3 → I4, integrating existing modules before extending.
  The I3 review accepted I3; the I4 decomposition was approved in `0db0931d`.
  I4b and I4c are accepted; I4c's isolated HA lab gate passed. CA4-170 closed
  `clarifications/I4_ROUTINE_MEMBER_BOUND.md`. The approved I4i HA-entity plan
  was committed separately as `bdabfea5`.

## Current slice — I4d trusted manual-origin clarification

The approved decomposition below remains the dependency order. I4c lab
acceptance passed on a fresh, isolated port-18823 generation: admin promotion,
authorized resident consent, disablement, stale precondition, non-admin and
unauthorized denials, idempotent replay, and zero light service calls from
promotion alone. The prior lab database was preserved and restored because
first-start apply cannot add a Person to an existing generation. Both temporary
tokens were revoked and rejected, the temporary Person and users were deleted,
and the private credential files were removed. I4c code verification remains
4,574 V3 tests, Ruff/mypy/code-economy checks, and mutmut 654 generated / 628
killed / 26 reviewed equivalent (`testing/I4C_MUTATION_EQUIVALENCES.md`).
I4d stopped before code changes. Installed HA 2026.6.3 `Context`, service
events and `State` expose no non-forgeable marker for a direct authenticated
device command; `ServiceRegistry.async_call` accepts a caller-supplied
`Context(user_id=..., parent_id=None)`. A matched service/state event therefore
does not meet Layer 0 §5.1.1's trusted manual-origin rule. The concrete gap and
resolution question are in `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md`.
I4e/I4f have not started because the approved order depends on I4d.

1. **I4a — channel catalog and housekeeping complete.** Spec: Layer 2 §6.1 (CA4-168),
   Layer 0 §5.1.1.1, Layer 5 §6.0. Consume `change_set_staging.py`,
   `actuator_staging.py`, `actuator_reader.py`, `active_cycle.py` and
   `semantic_state_generation_staging.py`. Replace
   `FIRST_START_CORE_CHANNEL_BINDINGS` with the one light/light_state_v1/
   ha_light_v1 row, power-only observation and channel-only hold scope; update
   I1/I2 fixtures and lab composition. Remove
   `semantic_casa_claim_composition.py` and its tests: it has no production
   importer and duplicates the composed casa state/event inventory already
   built by `semantic_state_generation_staging.py`. No new mechanism planned;
   the active reader and change-set stager consume the changed row. Lab: the
   staged light produced off→on, an unavailable break, recovered `initial`
   baseline and on→off; focused tests cover unknown and invalid HA states and
   rejection of the old row/changed-facet hold. Test-only modules: 70 → 69.
2. **I4b — direct Reaction staging and light translation complete.** Spec: Layer 5
   §§3.1–3.2, 4.2, 6.0, 7 `routine.actuation_bundle` (CA4-168/169);
   Layer 0 §4.7; Layer 8 §§6.2–6.4, 13. Consume
   `change_set_preview.py`, `change_set_staging.py`, `restart_composition.py`,
   `actuator_staging.py`, `reaction_presentation.py`, Layer-4 claims and the
   existing composed-generation writer. Add the minimal frozen core descriptor,
   typed direct plan and light translation/permission modules only as invoked
   by candidate preview, commit and restart restage. Admit the Actuator's
   positive `hold_duration` in that same candidate for the descriptor's
   fixed-duration hold release. The sole delay permission
   is power-off, path `room_vacancy_return_delay`, maximum 60 minutes; reject
   other facets/targets. Lab: websocket preview/apply one notification-only
   direct room Reaction, then query it and the guard profile after restart;
   wrong target, adapter, permission and base reject in focused tests or lab.
   `reaction_presentation.py` and `reaction_descriptor_labels.py` have no
   production importer. Consume them in I4i automation-state entity names or
   remove them during I4i.
3. **I4c — authority and consent lifecycle complete and lab accepted.** Spec: Layer 5 §4.2 and §4.0,
   Layer 8 §§4, 13; Layer 2 Person §2.8. Consume the existing HA websocket
   admin boundary, `person_staging.py`, composed manifest/storage path and
   I4b Reaction plan. Add exact authority/consent transitions and their
   persistence plus typed websocket governance handlers, consumed by the HA
   command surface and later by the active evaluation fence. Stage only the
   Person/consent-authority bindings required for this Reaction. Lab: admin
   promotion, authorized resident consent, disablement, stale-operation and
   non-admin/unauthorized denials; verify no command from promotion alone.
4. **I4d — trusted manual edge and hold admission (blocked on origin proof).** Spec: Layer 0
   §§5.1.1–5.1.1.1, 6.1–6.4; Layer 5 §6.0. Consume
   `actuator_observation_cycle_owner.py`, `actuator_observation_cycle_ingress.py`,
   `manual_control_edge_bridge.py`, `manual_control_event.py`,
   `event_cycle_ingress.py` and the I4a channel reader. Add only the trusted HA
   origin proof and hold owner/binding needed by `active_cycle.py` and later
   ApplyStep admission. Before enabling manual ingress, kill the two deferred
   I2b failed-forwarding mutants with behavioral tests for continuity failure.
   Lab: a verified manual light change creates the exact event and hold; an
   unknown-origin change does not claim manual authority; a held channel blocks
   Heima action. Restart clears the live hold, and its first observation cannot
   create a false manual edge or hold (§6.3).
5. **I4e — frozen decision and guarded trigger.** Spec: Layer 4 §5.1;
   Layer 5 §§3.2, 5.1–5.2, 6.0 and §7 routine trigger; Layer 0 §4.1.
   Consume `active_cycle.py`, `semantic_occupancy_cycle.py`, the frozen
   history/current-state ports, I4b plan and I4c authority. Add only the
   immutable `DecisionSnapshot` projection and common routine evaluator
   invoked after Layer-4 resolution in the active cycle. It records a decision
   and proposes an ordered step, but dispatch remains fenced by I4f. Lab:
   exactly one absent→present trigger, no command while notification-only,
   no trigger from unavailable recovery, and guard/authority abstention.
6. **I4f — admitted ApplyStep and physical confirmation.** Spec: Layer 5
   §§6.0–6.1, Layer 0 §§5.1.1.1, 6, Layer 2 §6.1. Consume I4b translation,
   I4c authority, I4d hold, I4e evaluator, `actuator_reader.py` and the active
   queue. Add only an ApplyStep admission/confirmation owner and HA light
   service adapter used by the active cycle. Lab: consented room entry calls
   `light.turn_on` once and confirms `power=True`; stale generation, hold,
   missing consent or unavailable observation prevents dispatch, with exact
   audit/failed confirmation as specified.
7. **I4g — vacancy delayed power-off.** Spec: Layer 5 §§6.0, 7 room-vacancy
   path, including `elapsed_if_requalified`, Layer 0 §3.1/§6; CA4-169.
   Consume the I4b permission and I4e/f evaluation and dispatch owners plus
   the existing `AtJobScheduler`/HA monotonic timer. Add only the trigger-delay
   slot and due-time requalification consumed by the active cycle. Lab:
   present→absent waits the staged seed then calls `light.turn_off`; return
   cancels, unavailable blocks, restart starts a fresh full wait, power-on and
   >60-minute targets reject, and changed permission fails closed at due time.
8. **I4h — end-to-end isolated lab acceptance.** Spec: I4 acceptance in
   `DEVELOPMENT_PLAN.md`; Layer 5 §§4.2, 6–7; Layer 0 §6. Consume the I4a–g
   production path; no new runtime module. Lab: one admin-direct Reaction
   turns the room light on at entry and off after vacancy delay with physical
   confirmation; a manual hold prevents override; no consent or enablement
   causes no HA action. Check restart, durable audit and source provenance.

## Next action

Resolve `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md` with the developer/Claude.
Then implement I4d–I4f in order and stop for developer review after I4f.

## Known open work and limitations (not decisions)

- Full CA4-161 Layer-4 scope/slot acceptance, remaining Layer-3–7 consumer
  bindings, calendar upgrade diagnostics and Layer-5 catalog beyond the I4
  routine remain later work; see `CA4_RECONCILIATION.md` and plan.
- Source-age expiry has no staged active consumer. Mass eviction latency is an
  accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04). CT-4 release gate
  remains for automatic comfort-trajectory action.

## Open decisions

I4d trusted manual origin: generic HA event/state contexts do not prove a
direct authenticated device command. See `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md`.
`clarifications/I4_ROUTINE_MEMBER_BOUND.md` is closed by CA4-170.

## Recently completed (newest first)

- I4c: Reaction authority/consent persistence and HA governance commands;
  full suite 4,574 passed and isolated lab accepted (69 → 69).
- I4b: direct Reaction staging and core light translation; first-install lab passed.
- I4a: CA4-168 light channel and lab observation path; casa duplicate removed (70 → 69).
- I4 planning: CA4-168/169 reconciliation and dependency-ordered slice plan; no code.
- I3c: isolated HA V3 room/casa entry, delayed exit and restart acceptance (70 → 70).
- I3b: casa occupancy and transition episodes share the active durable cycle (70 → 70).
- I3a: room physical Fusion stages and runs room occupancy in the durable cycle (70 → 70).
- I2 review consolidation: guard ratchet, persistence mutmut and lab provenance (70 → 70).
- I2e: isolated HA V3 movement, light and restart acceptance (70 → 70).
