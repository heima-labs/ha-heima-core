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

## Current slice — combined I4d–I4f WIP

Spec digest (planning `6726a51d`; use these anchors on resume):
- L0 §6.1/§6.1.1: one hold per channel, immutable admission view; unknown/none origin is valid.
- L0 §6.2: only a new differing edge after physical target confirmation opens a hold; deadline stays fixed; convergence, expiry and supersession release it.
- L0 §6.3/§6.4: observation break and restart clear live hold; audit transition uses one operation id and ordered durable event.
- L5 §6.0: consent/authority, hold, ownership and current observation gate the whole routine bundle.
- L5 §6.0.1: service completion is not physical confirmation; newer coherent match before deadline confirms; timeout/unavailable is terminal unconfirmed; later match may anchor a new expectation.
- L5 §7.0.4: Initial-V3 routine bundle is room scoped, finite, ordered and all-or-nothing; fixed-duration hold.
- L5 §4.2 authority modes/consent and L4 §5.1 snapshot: use committed authority and frozen inputs at decision, then recheck dispatch fence.

Preserve all uncommitted I4d–I4f files. `divergence_hold.py` and its event emitter
own fixed-duration holds, expiry, observation breaks and frozen views.
`routine_decision.py` freezes current inputs and evaluates room entry/casa guard;
`reaction_decision_claims.py` persists decisions. `routine_apply.py`,
`light_apply_service.py`, `target_lifecycle_event.py`, `apply_outcome_event.py`
and `active_cycle.py` admit one core-light step, send one HA call, wait for a
newer physical match and anchor later divergence. The recent edits add due
ordering, terminal apply outcomes, append-once lifecycle keys and dispatch
fences. A temporary diagnostic was removed from source. Configured focused
tests passed 121; the full V3 suite passed **4,618** with `pytest-v3.ini` and
Hypothesis seed 3145. An earlier invocation omitted the required config and
rejected unmarked async tests; it was a command error, not a code failure.
Ruff lint and changed-file format passed; mypy passed 294 modules. Code-economy
passed at 684 guards and 26 modules without a production importer. The final
named mutmut scope generated 355 mutants: 355 killed, zero survivors/no-tests.
Only the post-commit isolated lab acceptance remains.

The exploratory I4d–I4f live lab was closed **before further code work**:
both temporary tokens returned `auth_invalid`; V3 was stopped, the original
33-file config was restored byte-for-byte, then V3 restarted on port 18823.
The restored auth and Person stores contain no temporary users or Person.
`/private/tmp/heima-i4df-lab-backup` (credentials and debug DBs) is deleted.
There are no live temporary lab credentials. The exploratory run supplied no
I4d–I4f acceptance result; run one fresh lab acceptance only after commit.

Approved one-time exception: commit this combined I4d–I4f WIP as one commit.
From the next slice, one slice = one commit. Fixed gate order: focused tests,
full V3 suite once (`-q`, no coverage report, last ~30 lines), named scoped
mutmut for changed hold/decision/apply/authority-fence functions (survivors
only), commit, then one lab run. A live failure first gets a deterministic
reproducing test; do not debug against HA. If a test flakes under mutmut,
make it deterministic rather than rerun. If progress must pause before green,
make a `wip(v3):` commit listing exact gates not run. Never carry live lab
credentials across a pause. Stop after I4f for developer code-economy review;
then I4r before I4g.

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
