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

## Current slice — I4r2 in progress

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

Writer lease work is saved in WIP commits `73684be7` and `22e19482`.
Storage tests use `host.exclusive()` across dispatch→wait→settle; cancelled
read-only eviction probes clear their owner handle after host settlement.
The 1,001 focused storage tests pass with seed 3145.

Current uncommitted active-cycle refactor: `active_cycle.py` is 345 lines.
Runtime configuration, persistence, and execution modules now own the non-HA
registration/queue/baseline, durable retry, Fusion/semantic, decision and
admission paths. The adapter owns HA reads, subscription, timers and calls.
One runtime baseline test was added; the existing 37 active-cycle tests remain
HA integration tests. Focused active/clock/Recovery tests: 58 passed; runtime
baseline: 1 passed. Mypy (297 V3 source files), Ruff and code-economy pass.
Economy before/after: 684 guards, 26 no-production-importer modules, 69
test-only reachable. First full suite found seven old tests dispatching without
the now-mandatory writer lease (4,621 passed); those tests were migrated and
their focused group is green (29 passed). Repeat full suite passed (4,628).
Scoped mutmut: writer lease exit/dispatch 90 killed, 12 equivalent or unchanged
survivors; eviction dispatch_next 230 killed, 58 survivors on unchanged lines,
none on the changed cancellation cleanup. Relocated active-cycle logic has
C-05 exemption. Active-cycle slice committed as `9c26301b`.
Startup refactor WIP: HA adapter is 350 lines; the new runtime owner contains
composition, governance, authority and startup state. Three HA boundary read
methods stay in the adapter, preserving exact result checks and economy counts.
Focused startup/recovery/governance/apply tests pass (44), Ruff and mypy pass.
Economy before/after: 684 guards, 26 no-production-importer, 69 test-only.
Full V3 suite after the boundary adjustment passed (4,629); C-05 relocation
exemption recorded. Startup slice committed as `5a3c5f14`. Final isolated HA
V3 lab passed on port 18823: motion-derived occupancy and light lifecycle
facts were read from durable SQL, consented Reaction calls physically
confirmed, and restart preserved operation. The acceptance also passed
hold/expiry, stale and unauthorized denials, and disablement. Both temporary
tokens were revoked and verified `auth_invalid`; temporary users/Person were
deleted, original config restored byte-for-byte, V3 restarted, and private
backup deleted. No temporary credentials remain. I4r was accepted on
2026-11-01.

I4r2 is developer-approved before I4g: split the 520-line runtime
`_run_once_locked` into named intake, Fusion, semantic, decision, apply and
persistence phases under about 80 lines each, with typed inputs/outputs.
Move only decision/apply-confirmation/hold tests that I4g will touch into
`tests/v3/runtime/`. C-05 relocation exemption; full suite, Ruff, mypy and
economy before/after with no rise. One behavior-preserving commit, then I4g
and its lab acceptance before developer review. Baseline economy is 684
guards, 26 no-production-importer modules, 69 test-only reachable. The cycle
orchestrator is 41 lines; named phases/helpers are at most 75 lines, with typed
cycle context and intake result. Six decision/apply/hold tests moved into
`tests/v3/runtime/`; focused group passes (38). Full suite passed (4,630),
Ruff and mypy (298 source files) pass, and economy remains 684/26/69.
C-05 relocation exemption applies; no behavior-adjacent rule changed, so no
I4r2 lab run is required. Commit I4r2, then implement and lab-check I4g.
No temporary lab credentials exist.

## Next slices

- I4r2: split phases and move targeted tests, then complete gates.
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
