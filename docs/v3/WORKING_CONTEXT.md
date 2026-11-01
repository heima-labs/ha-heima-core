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

## Current slice — I4d–I4f accepted; writer fix awaiting review

Spec digest (planning `6726a51d`; use these anchors on resume):
- L0 §6.1/§6.1.1: one hold per channel, immutable admission view; unknown/none origin is valid.
- L0 §6.2: only a new differing edge after physical target confirmation opens a hold; deadline stays fixed; convergence, expiry and supersession release it.
- L0 §6.3/§6.4: observation break and restart clear live hold; audit transition uses one operation id and ordered durable event.
- L5 §6.0: consent/authority, hold, ownership and current observation gate the whole routine bundle.
- L5 §6.0.1: service completion is not physical confirmation; newer coherent match before deadline confirms; timeout/unavailable is terminal unconfirmed; later match may anchor a new expectation.
- L5 §7.0.4: Initial-V3 routine bundle is room scoped, finite, ordered and all-or-nothing; fixed-duration hold.
- L5 §4.2 authority modes/consent and L4 §5.1 snapshot: use committed authority and frozen inputs at decision, then recheck dispatch fence.

I4d–I4f code is committed as `08a17fee` (121 focused; 4,618 full V3;
355/355 scoped mutants killed; Ruff/mypy/code-economy green). Post-commit
isolated lab phase 1 failed on admin promotion with `commit_failed`. The failure
was reproduced by a deterministic writer-contention test. The failed lab was
closed: both temporary tokens returned `auth_invalid`, temporary users and
Person were removed, the original 33-file config was restored byte-for-byte,
V3 restarted on 18823, and both lab backup directories were deleted. There
are no live temporary credentials.

Current follow-up is a **separate** writer-contention fix. The shared HA
`SQLiteWriterHost` requires its exclusive lease for every dispatch. The lease
covers dispatch→wait→settle, rejoins a cancelled owner and releases only after
settlement. Startup, governance, active cycle, clock, Recovery checkpoint,
orderly stop and history use it. Storage-only eviction has no production
importer; a future HA caller cannot dispatch through the shared host without
the lease. Composition lock protects active configuration/authority; active
cycle lock protects cycle/gap state shared with clock; Recovery lock protects
checkpoint/confirmation state. These owner-state locks remain. The old writer
`wait_idle()` mechanism is removed.

Gate results: focused HA/writer tests 313; final full V3 4,626 passed with
`pytest-v3.ini` and seed 3145; Ruff lint/changed format, mypy 294, code-economy
684 guards/26 no-production-importer modules, diff check passed. One unrelated
Hypothesis disk timing flake was fixed with `deadline=None` and the full suite
then passed. Mutmut on the changed host lease: 22/23 killed, one equivalent
private-field value mutant (`None`→`""`); host dispatch 72/83 killed, 11
survivors on existing code/equivalent casts. The earlier exploratory broad
owner-function scope found 151 killed and 100 surviving mutants, mostly on
unchanged branches.

C-06 isolated V3 lab acceptance PASSED after the fix commit: notification-only,
promotion alone and awaiting consent made no command; authorized resident
consent made one light call with physical confirmation; external divergence
opened an unknown/none hold, blocked override and expired at fixed duration;
restart cleared the hold without a false first-observation hold; post-restart
call confirmed; stale, non-admin and unauthorized requests were denied;
disablement blocked a new call. Cleanup revoked both tokens (`auth_invalid`),
deleted the temporary Person and resident user, removed the admin user by
restoring the original 33-file config byte-for-byte, restarted V3 on 18823
and deleted the private
backup. No temporary lab credentials remain. Stop for developer code-economy
review now; I4r follows before I4g.

I4d acceptance: confirmed target → external differing light edge opens
unknown/none hold, blocks override, expires after fixed duration; restart clears
it and first observation creates no false hold. I4e: exactly one absent→present
trigger; notification-only, unavailable recovery, guard/authority failures
abstain. I4f: consented entry calls `light.turn_on` once and confirms physical
power=True; stale generation, hold, missing consent and unavailable observation
prevent dispatch, with terminal audit/failed confirmation.

## Next slices

- I4r: behavior-preserving refactor of `adapters/ha/active_cycle.py` after I4f
  review and before I4g.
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
