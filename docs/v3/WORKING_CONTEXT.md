# V3 implementation working context

Current state only. Update this file before a long step or handoff; preserve accurate
verified gates. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `6726a51d`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-01

- Branch `feat/v3-implementation`: I1–I3 accepted in the isolated HA V3 lab on
  port 18823. I4a–I4c accepted. I4r plan docs commit `3747ff27`; token-economy
  rules docs commit `9074c8ce`.
- I4a: CA4-168 light channel and lab observation path; duplicate casa composer
  removed (test-only modules 70 → 69).
- I4b: direct routine Reaction staging and core light translation; first-install
  preview/apply, query and restart lab passed. `reaction_presentation.py` and
  `reaction_descriptor_labels.py` are still unconsumed: use them for I4i entity
  names or remove them during I4i.
- I4c: Reaction authority, resident consent, Person binding and typed HA
  governance; full suite 4,574 passed, isolated lab accepted (69 → 69).
- Trusted HA manual-origin proof remains open for I5 at CA4-171. I4d uses
  unknown/none for every non-Heima change and emits no manual-control event.
  Two I2b manual-forwarding mutants stay deferred until manual ingress exists.
  `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md` is closed for I4.

## Current slice — I4h lab acceptance in progress

Spec digest (planning `6726a51d`):
- L5 §7.0.4: each `routine.actuation_bundle` has one exact room transition trigger and finite ordered bundle. Vacancy delay requires `present→absent`, one off member; entry on requires `absent→present`, hence two staged Reactions under current spec.
- L5 §6.0/§6.0.1: consent, authority, guard, hold, ownership and observation gate dispatch; service completion differs from physical confirmation.
- L5 `ApplyStep` translation: vacancy off uses exact `light_state.power_off.room_vacancy_return_delay.v1` permission; recheck at due.
- L0 §6.1–§6.4: differing edge after confirmed target opens fixed hold; unknown/none origin valid; restart/observation break clears it; durable ordered lifecycle audit.
- L5 §4.2: committed authority and resident consent are required; promote alone sends no command.

I4r2 (`3b00a0f6`) and I4g (`ba962102`) accepted 2026-11-01. I4g
isolated lab passed delayed off physical confirmation, cancellation, restart
fresh wait and unavailable suspension/requalification. Full V3: 4,664 passed;
Ruff and economy gates passed. Previous lab closed: both tokens revoked and
verified invalid, temporary users/Person removed, original config restored
byte-for-byte, V3 restarted on port 18823, backup deleted. No credentials
remain.

I4h uses two admin-direct Reactions, per developer answer and docs-only
plan correction `cf46023a`: A entry on immediately, B vacancy off after
Fusion dwell plus 60 s seed, same room/channel. Both were promoted and given
resident consent. Isolated HA V3 acceptance passed on port 18823: one entry
`light.turn_on` and one delayed `light.turn_off`, each physically confirmed;
return before due canceled off; external divergence after A confirmation
opened hold, blocked A and due B, then expired. B's vetoed identity stayed
pending without timer spin and was re-evaluated on a later fresh casa change.
With A consent withdrawn, B still executed after a fresh full wait following
restart; with B disabled, A still executed. Restart restored neither the hold
nor the old timer. Durable decision, apply outcome and target lifecycle facts,
governance transitions and CA4-166 source provenance were verified; no
`actuator.manual_control` was emitted. The simultaneous eligible claim test
blocks both on `command_ownership_unavailable`; the two-Reaction local cycle
test passes. Ruff and full V3 suite: 4,666 passed. No production function
changed, so scoped mutmut is inapplicable. Lab closed: both tokens revoked and
verified `auth_invalid`, temporary resident user and Person deleted, admin
user removed by restoring original config byte-for-byte, V3 restarted, private
backup deleted. No credentials remain. I4h complete; stop for developer
review, then I4i.

## Completed slices

- I4a–I4c: accepted; I4b presentation/descriptor-label modules remain unconsumed and must be used or removed in I4i.
- I4d–I4f: accepted, including writer contention fix `29b965f4`; HA manual origin remains unknown/none until CA4-171 before I5.
- I4r: writer lease, active-cycle and startup refactors accepted (`9c26301b`, `5a3c5f14`); economy did not rise.
- I4r2: named typed cycle phases, relocated decision/apply/hold tests; C-05 relocation exemption; accepted `3b00a0f6`.
- I4g: delayed vacancy off and lab acceptance; accepted `ba962102`.

## Open decisions and limitations

CA4-171 owns trusted HA manual origin before I5. Full CA4-161 Layer-4 scope/
slot acceptance, remaining Layer-3–7 consumers, calendar diagnostics and the
Layer-5 catalog beyond this routine remain later work. Source-age expiry has
no staged active consumer; mass eviction latency is accepted (decision S-04).
CT-4 remains a release gate for automatic comfort-trajectory action.
