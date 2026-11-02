# V3 implementation working context

Current state only. Update this file before a long step or handoff; preserve accurate
verified gates. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `5dabb275`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-02

- Branch `feat/v3-implementation`: I1–I3 accepted in the isolated HA V3 lab on
  port 18823. I4a–I4c accepted. I4r plan docs commit `3747ff27`; token-economy
  rules docs commit `9074c8ce`.
- I4a: CA4-168 light channel and lab observation path; duplicate casa composer
  removed (test-only modules 70 → 69).
- I4b: direct routine Reaction staging and core light translation; first-install
  preview/apply, query and restart lab passed. Presentation and descriptor-label
  modules are consumed by I4i automation-state names.
- I4c: Reaction authority, resident consent, Person binding and typed HA
  governance; full suite 4,574 passed, isolated lab accepted (69 → 69).
- Trusted HA manual-origin proof remains open for I5 at CA4-171. I4d uses
  unknown/none for every non-Heima change and emits no manual-control event.
  Two I2b manual-forwarding mutants stay deferred until manual ingress exists.
  `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md` is closed for I4.

## Current slice — I4i accepted; stop for developer review before I5 planning

I4i was finished by Claude as fallback implementer (2026-11-02) while Codex was out of
quota; Codex should review `144fc83f`, `d684f664`, `16c39064` and `a3035d64` on resume.

- Codex slices: occupancy entities `aee073dc`, health `80bd703c`, automation state
  `47af2723`, minimal exact-base successor (Room rename, unreferenced removal) `640a6913`.
- `144fc83f`: lab tooling now in git. `tests/v3/live_ha/lab_session.py` is the reusable
  session (in-memory temporary admin/resident/Person, config backup and byte-for-byte
  restore, token revocation check); `i4i_acceptance.py` is the scenario. Its change sets
  are dry-run in `test_i4i_lab_change_sets.py`. Successor commit cancellation tests added.
  Reuse `lab_session` for every later lab run; do not write /private/tmp scripts.
- `d684f664`: economy baseline ratcheted to 688 guards / 24 no-production-importer
  (`--check` had failed since `640a6913`).
- `16c39064`: a registry-disabled HA entity (the default-disabled automation sensor) raised
  "Attribute hass is None" on publish and aborted active-cycle installation. Entities now
  write only while added; automation activation is isolated; name translations use HA
  `{x}` placeholders (not `{{ x }}`). Tests use a minimal HA stand-in
  (`test_entity_platform_writes.py`) because the V3 venv has no HA package.
- `a3035d64`: a replacement cycle owner after any configuration edit re-tried the closed
  process gap and stayed in `startup_recovery` with health `degraded`; it now inherits
  `process_interruption_closed` from the runtime.
- Lab (port 18823, `python -m tests.v3.live_ha.i4i_acceptance`): health error without
  manifest; room/house entry and exit; automation trial -> awaiting_consent -> automatic;
  rename keeps unique id; aux removal removes the entity; health settles ok after edits;
  after restart the room entity is unavailable until its first committed value; removed
  entity stays removed. Lab closed: tokens invalid, users/Person removed, config restored.
- Gates at `a3035d64`: full V3 4,711 passed (seed 3145), Ruff clean, mypy 304 clean,
  economy `--check` passes (688/24/65).
- Follow-up (not blocking): `ReactionAutomationFeed.__init__` reads its label resources on
  the event loop (HA "blocking call" warning); load them in an executor.

Next action: I4 is closed. The developer approved the post-I4 order (P-17, DEVELOPMENT_PLAN.md):
I5 manual and physical control ingress → I6 minimal admin panel (no map) → I7 home installation
replacing V2 (no V2 data migrated) → I8 minimal notifications → I9 first learned proposal.
Planning HEAD `5dabb275`: CA4-171 (HA direct-command proof) and CA4-172 (device-originated
physical control from HA core context semantics) are DONE; reconcile them in
CA4_RECONCILIATION.md, then decompose I5 into slices and stop for review before code.

## Completed slices

- I4a–I4c: accepted; I4b presentation/descriptor-label modules are consumed by I4i.
- I4d–I4f: accepted, including writer contention fix `29b965f4`; HA manual origin remains unknown/none until CA4-171 before I5.
- I4r: writer lease, active-cycle and startup refactors accepted (`9c26301b`, `5a3c5f14`); economy did not rise.
- I4r2: named typed cycle phases, relocated decision/apply/hold tests; C-05 relocation exemption; accepted `3b00a0f6`.
- I4g: delayed vacancy off and lab acceptance; accepted `ba962102`.
- I4h: end-to-end two-Reaction HA lab accepted `51c7482c`.
- I4i: HA entities (occupancy, health, automation state) lab accepted at `a3035d64`.

## Open decisions and limitations

CA4-171 owns trusted HA manual origin before I5. Full CA4-161 Layer-4 scope/
slot acceptance, remaining Layer-3–7 consumers, calendar diagnostics and the
Layer-5 catalog beyond this routine remain later work. Source-age expiry has
no staged active consumer; mass eviction latency is accepted (decision S-04).
CT-4 remains a release gate for automatic comfort-trajectory action.
