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

## Current slice — I4r in progress

Spec digest (planning `6726a51d`; use these anchors on resume):
- L0 §6.1/§6.1.1: one hold per channel, immutable admission view; unknown/none origin is valid.
- L0 §6.2: only a new differing edge after physical target confirmation opens a hold; deadline stays fixed; convergence, expiry and supersession release it.
- L0 §6.3/§6.4: observation break and restart clear live hold; audit transition uses one operation id and ordered durable event.
- L5 §6.0: consent/authority, hold, ownership and current observation gate the whole routine bundle.
- L5 §6.0.1: service completion is not physical confirmation; newer coherent match before deadline confirms; timeout/unavailable is terminal unconfirmed; later match may anchor a new expectation.
- L5 §7.0.4: Initial-V3 routine bundle is room scoped, finite, ordered and all-or-nothing; fixed-duration hold.
- L5 §4.2 authority modes/consent and L4 §5.1 snapshot: use committed authority and frozen inputs at decision, then recheck dispatch fence.

I4d–I4f and the separate writer-contention fix `29b965f4` were accepted with
the isolated lab run. The lab was closed: temporary tokens/users/Person removed,
original 33-file config restored byte-for-byte, V3 restarted on port 18823,
and private backup deleted. No temporary credentials remain.

Developer-approved extended I4r plan was committed alone as `37bdbd4a`.
I4r order: writer lease cancellation fix and mandatory lease, then active-cycle
adapter below about 400 lines with non-HA logic in runtime (one commit with
writer), then startup adapter refactor (separate commit). Each commit records
test-only/no-production-importer and guard counts before/after; no increase.
Focused → full V3 once → scoped mutmut → commit. Pure relocation uses C-05
exemption. After final commit, one isolated lab smoke and full cleanup.

WIP commit `73684be7` records the first writer lease change and names unrun
gates. Since that commit, direct storage tests now hold host.exclusive() across
dispatch→wait→settle. `InFlightEvictionOwner.dispatch_next()` clears its
read-only probe handle when cancelled; the host lease joins and settles the
abandoned probe before retry. All 1,001 storage tests pass with seed 3145;
Ruff passes. Active-cycle refactor has not started. Full V3 suite, mypy,
scoped mutmut, final commit and lab have not run. Economy remains 684 guards,
26 no-production-importer modules, 69 test-only reachable. Current changes
are committed in the second I4r WIP (one storage owner and 17 storage test
files). Worktree is clean at this checkpoint; resume from the two WIP commits.

## Next slices

- I4r: finish writer-host test migration and active-cycle refactor, then
  startup refactor; complete gates and lab smoke before review.
- I4g: vacancy delayed power-off using the sole approved permission and
  due-time requalification; lab checks cancellation, unavailable, restart and
  permission changes.
- I4h: isolated end-to-end entry, vacancy, hold, consent, restart and audit.
- I4i: HA automation-state entities; consume or remove the two presentation
  modules named above.

## Open decisions and limitations

CA4-171 owns trusted HA manual origin before I5. Full CA4-161 Layer-4 scope/
slot acceptance, remaining Layer-3–7 consumers, calendar diagnostics and the
Layer-5 catalog beyond this routine remain later work. Source-age expiry has
no staged active consumer; mass eviction latency is accepted (decision S-04).
CT-4 remains a release gate for automatic comfort-trajectory action.
