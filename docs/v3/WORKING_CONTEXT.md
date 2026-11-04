# V3 implementation working context

Current state only. Update this file before a long step or handoff; preserve accurate
verified gates. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `f51d2fab`. Read the map, decisions and code/policy rules once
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
- Trusted HA manual origin is defined (CA4-171/172) and implemented in I5. I4d uses
  unknown/none for every non-Heima change and emits no manual-control event.
  Two I2b manual-forwarding mutants stay deferred until manual ingress exists.
  `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md` is closed for I4.

## Current slice — R2b complete (2026-11-04)

R2b typed Routine, guard-profile, light-state and saved Layer-5 staging errors; removed text
heuristics and adapter fallbacks. Layer-5 payload shape and a Sensor Room reference were typed
where the fallback removal exposed untyped errors. See the R2b entry and
`testing/R2B_STAGING_ERROR_EVIDENCE.md`. Full V3: 5,187 passed; gates green.
**R2 complete. Next: I6b-2** in a fresh session.

## Previous slice — R1b complete (2026-11-04)

R1b is restricted to `actuator_staging.py`. The implementation was already typed at
`312116a2`; canonical HA domain extraction now uses `partition`. New
`test_r1b_error_contract.py` covers 53 direct, nested, staged and decoded-edit
cases. Targeted mutmut: 667 generated, 558 killed, 109 message-only equivalent,
0 other survivors. Full V3: 4,931 passed; Ruff, mypy, economy and diff checks
passed. See `testing/R1B_STAGING_ERROR_EVIDENCE.md`. No spec gap. Next: R1c
(`sensor_staging.py`) in a fresh session.

## Previous slice — R1a complete (2026-11-04)

R1a (`room_staging.py`, `person_staging.py`, `registry_candidate.py`) is complete.
Room snapshot names now produce no edit-payload path; Room canonical identifier/name
failures are typed. `test_r1a_error_contract.py` covers codes, paths, params, nested
edit identity and propagated candidate errors. Full V3: 4,878 passed; Ruff,
mypy (309), economy check and diff checks passed. Targeted mutmut: 809 killed,
73 message-only equivalent, 0 surviving. See `testing/R1A_STAGING_ERROR_EVIDENCE.md`.
No new specification decision. Next: R1b (`actuator_staging.py`) in a fresh session.

**Claude review of `70bca554` (2026-11-04): not accepted.** `runtime/staging_error.py` derives
`code` and `field_path` from substrings of English `ValueError` messages and, in preview, falls
back to the first edit; this violates CA4-180 ("each owning layer's validator reports … in this
form") and AGENTS.md rule 7. Mutmut was not run (P-14 applies: public codes are decision
logic). The commit lacks the Co-Authored-By trailer. Kept: `reaction_descriptors.py`,
`reactions/descriptors`, `objects/*` for Fusion and Person.

**Repair (two sessions).** Acceptance for both: each check in the listed validators raises a
typed `StagingFailure(ValueError)` carrying `code`, `field_path` (RFC 6901 with array indexes,
e.g. `/bundle/0/actuator_id`; `None` only for whole-object or multi-field failures) and closed
`params`; the decode loop that knows the edit adds `owner_layer`/`object_kind`/`object_id`; no
code, path or edit attribution is read from exception text; any untyped `ValueError` left in
these validators fails a test. `staging_error.py` keeps only the type and its `as_dict`.
- **R1:** `change_set_staging.py` (29 raise sites), `room_staging.py` (12), `sensor_staging.py`
  (33), `person_staging.py` (7), `actuator_staging.py` (24), `registry_candidate.py` (6);
  `validate_edit` and preview read the typed failure.
- **R2:** `fusion_staging.py` (46), `routine_reaction_staging.py` (23, including the guard
  profile); preview attributes every failure to its edit from the typed failure; remove the
  text heuristics from `staging_error.py`.
Tests per code and path; mutmut on the changed validator functions; gates as in AGENTS.md.

**R1 partial state (2026-11-04).** Codex converted every direct `raise ValueError` in the six R1
validators to `StagingFailure(code, field_path, message, params)` (with `prefix` for nested paths
and `bind_edit` in the decode loop; no text parsing) and stopped under rule 7 when mutmut on two
Room functions alone gave 251 mutants (159 killed, 92 survived). Claude committed this partial
block as an intermediate commit (not accepted): 4,839 V3 passed, Ruff (2 import-order fixes by
Claude), mypy (309). Not yet done: tests per code and path, the "no untyped ValueError" guard
test, propagated errors from called validators, mutation evidence. The text heuristics in
`staging_error.py` remain until R2.

**Mutation rule for R1/R2:** after CA4-180 the `StagingFailure` message is log-only, not a public
contract; a survivor that only changes the message text is equivalent. Survivors that change
`code`, `field_path`, `params` or the bound edit reference need a killing test.
Superseded on 2026-11-04 by C-08 (`DEVELOPMENT_POLICY.md`): typed staging errors are covered by
a full-quadruple test helper, one table case per check and a fuzz guard, without mutmut.

**Remaining R1 slices (one per session, in order):**
- **R1b:** `actuator_staging.py` (24 sites), same acceptance.
- **R1c:** done (Claude, see `docs/v3/testing/R1C_STAGING_ERROR_EVIDENCE.md`). Found for R1d:
  `stage_mapping_interpretation` still raises an untyped `ValueError`. For R2: the cooking
  check's Fusion pointers are temporary `(None, "/where", None)`. Out of R1:
  `_sensor_semantic_fingerprint`/`_categories` mutation gaps (28 survivors).
- **R1d:** done (Claude, see `docs/v3/testing/R1D_STAGING_ERROR_EVIDENCE.md`): successor
  decoding and the HA Person snapshot typed; stale base answers websocket `conflict`; fuzz guard
  over every R1 payload pointer. **R1 complete.**
- **R2 measured (Claude, 2026-11-04, rule 7 stop before code):** the R1d mutation guard applied
  to the lab change set's two `fusion_rule` edits gives 336 cases, 146 untyped: 122 from
  `physical_evidence_formula.py` (configuration compile/declare/binding checks reached through
  the Fusion `/configuration`), 2 from `fusion_staging.py`, 2 from `validate_fact_type` in
  `_physical_fusion`. So R2 also needs the 21 staging checks of `physical_evidence_formula.py`
  (pointers under `/configuration/...`) and, for Routine, the propagated
  `light_state_translation.py` and `Window`/`LearnedWindow` failures: about 69 + 30 sites.
  Proposed split: **R2a** Fusion (`fusion_staging.py`, physical-evidence formula checks, decode
  fact type, cooking pointers `("/fusion_id", "/where", "/configuration")`, guard on
  `fusion_rule`); **R2b** Routine and guard profile (incl. restage binding), propagated light
  translation, guard on `reaction`/`guard_profile`, preview attribution only from the typed
  failure, removal of `staging_error_for_failure`/`failing_edit` and the adapters'
  `except (TypeError, ValueError)`. Split approved by the developer (2026-11-04).
- **R2a:** done (Claude, see `docs/v3/testing/R2A_STAGING_ERROR_EVIDENCE.md`): Fusion,
  physical-evidence formula and formula configuration checks typed with Fusion payload pointers;
  cooking pointers `("/fusion_id", "/where", "/configuration")`; guard over every `fusion_rule`
  payload pointer (failures already bound to the edit). Next: **R2b** in a fresh session.
- **R2b: done** (Codex, see `docs/v3/testing/R2B_STAGING_ERROR_EVIDENCE.md`): Routine and
  guard-profile checks and propagated light/window failures are typed and bound to Layer-5 edits;
  saved archive failures stay unbound. Preview and validate-edit use only typed attribution;
  text heuristics and adapter `TypeError`/`ValueError` fallbacks are removed. Reaction and
  guard-profile payload mutation guard and per-control error tables pass. Developer removed the
  mutmut requirement on 2026-11-04; AGENTS.md and the Mutation rule await Claude's update.
  **R2 complete; next I6b-2.**

**Open for I6c/I6d (implementation gap, not spec):** `decode_successor_change_set` supports only
Room `replace` and Room/Sensor/Fusion `remove`. The §11 guided first start applies one step at a
time, so from the second step it needs `add`/`replace` for every I6 kind (Layer 8 §6.2 allows
`add`, `replace`, `remove` for each). Sized and approved 2026-11-04 as S1 (Layer 2), S2a/S2b (Layer 5), S3 (lab) in
`DEVELOPMENT_PLAN.md` §I6; a minimal config flow (CF) precedes I7. Approved order: R2 → I6b-2 →
S1 → S2a → S2b → S3 → I6c → I6d → I6e → CF → I7.
Then R2 (Fusion; then Routine, preview attribution and removal of the text heuristics).

Commit `70bca554` added `objects/list|get` for Fusion and Person from the active
registry; the `routine.actuation_bundle` v"1" registration feeds routine staging and the admin
`reactions/descriptors` query. Both change-set validation commands serialize closed
`StagingError` fields without `message`. Focused tests (25) and full V3 suite (4,819) pass;
Ruff with `ruff-v3.toml`, mypy and economy check pass. A targeted mutmut attempt was stopped
after the runner's missing frontend asset was fixed; the changed descriptor and query paths
are registration/data wiring, while the existing routine decision function is unchanged in
behavior. Claude review rejected the staging-error portion, as recorded above. The address-only
change is a separate completed block.

**Answered (no spec change; Claude's prompt had limited the reading ranges):** the values are
already fixed by Layer 5 for `routine.actuation_bundle` version `"1"`:
- `requires_household_consent=True` — Layer 5 §3, paragraph "`requires_household_consent` is an
  exact, frozen descriptor-version property" (`rg -n "Seven of the eight"`).
- `authoring_modes` `admin_direct`, `learner_proposal`; `direct_guard_contract`
  `routine.actuation_bundle.guards.v1` version `"1"`; `max_actuation_members=8` — Layer 5
  §7.0.4 (`rg -n "#### 7.0.4"`, about 30 lines).
- `permitted_direct_envelope`: the zero-axis empty-key envelope (§7.0.4 direct example), i.e.
  `{"axes": [], "supported_cells": [{"axis_values": [], "support": null, "calibrated": null}]}`,
  exactly what `routine_reaction_staging.py` already requires.
- `delay_timer_paths`: `{"room_vacancy_return_delay": ["elapsed_if_requalified"]}` — Layer 5 §3
  (`rg -n "room-vacancy path"`).
- `legal_action_intents`: the intents of the registered core translation entries, today
  `["light_state"]` (CA4-168, `light_state_translation.py`).
- Label key `reaction_descriptor.routine.actuation_bundle.label` (Layer 8 §12).
Representation: canonical JSON of those fields (frozensets as sorted arrays). Implementation
rule (principle 7, one authoritative source): add one runtime descriptor registration for
`routine.actuation_bundle` v"1" holding these values, make `routine_reaction_staging.py` read
its limits from it instead of literals, and serve `reactions/descriptors` from the same object.

**Answered by CA4-180** (planning `6e1b1983`, developer-approved 2026-11-03): Layer 0 §4.7
defines `StagingError {owner_layer, object_kind, object_id, field_path, code, params}`;
`field_path` is an RFC 6901 pointer into the edit payload, `None` for the whole object or
several fields (top of the form); `code` is the closed `StagingErrorCode` vocabulary
(`required`, `invalid_type`, `invalid_value`, `out_of_range`, `unknown_reference`, `duplicate`,
`conflict`, `unsupported`); `params` closed scalars; no `message`. Used by
`change_set/validate_edit` and preview (preview errors today also lack the object reference);
the panel renders `staging_error.<code>`. Layer 5 `validation_failed` stays. Every Layer-2/5
validator used by I6 forms must report at least the first failure per edit in this form.
Claude's pre-check of I6b–I6d found three more gaps, answered by CA4-181 (`ObjectDiff`,
I6c), CA4-182 (`reactions/descriptors`, I6b) and CA4-183 (`todo` consent requests, I6d);
planning `48aa5119`/`eed4212b`, plus CA4-184 (`overview` automations part for resident revoke,
I6d, planning `f51d2fab`). D-I6-3 is revised accordingly. Next: resume I6b in a fresh session. Also for I6b (implementation,
not spec): `objects/list|get` return empty results for `fusion_rule` and `person`.

## Previous slice — I6a complete (2026-11-03)

CA4-178 (planning `0448a47d`) added public `composed_generation_id` to `session`.
`None` drives first-start UI: admin sees Start setup, any other user sees the public
not-set-up notice. I6a added the bundled Lit panel and HA registration, address and
state modules, en/it resources, and the resource-literal test. No backend command or
editing form was added. The disabled Start setup control is a placeholder for I6d.
Changed: `.nvmrc`, `package.json`, `package-lock.json`, `.gitignore`, `frontend/`,
`custom_components/heima/frontend/`, `custom_components/heima/__init__.py`,
`v3/adapters/ha/{panel,session_websocket}.py`, session/panel unit tests, I6a lab test.
Original I6a evidence: Node 3/3; Python 4,818/4,818; mypy (307), economy
`--check`, `git diff --check`; isolated lab showed `get_panels` for both users,
bundle HTTP 200, and admin/non-admin first-start session roles and null generation.
The original Ruff format claim used the wrong configuration; the repair gate is below.
No open I6a specification question.

I6a repair complete (2026-11-03): health lookup now uses `platform=heima` and
`translation_key=health` from the HA display registry; unused automation, warning,
dialog and toast placeholders and the unsupported live chip are removed. Panel
registration failure is logged while Heima setup continues. The lab script imports
`lab_session` by package and runs with `-m`. Changed: bootstrap, frontend source and
`en`/`it` resources, built bundle, Node/Python tests, lab script, this handoff.
Verified: Node 4/4; Python 4,818/4,818; Ruff format/check with `ruff-v3.toml`,
mypy with `mypy-v3.ini` (307 modules), economy `--check`, `git diff --check`;
module-form isolated lab showed the panel to both users, bundle HTTP 200, and
first-start admin/non-admin session roles and null generation. No spec question.
I6a accepted after Claude review of `4d8b131c` (2026-11-03): gates and the I6a lab re-run
by Claude (4,818 passed, mypy 307, Node 4/4, reproducible bundle, lab passed).
I6b question answered by CA4-179 (planning `6f3cbac4`, developer-approved 2026-11-03): §5.1
`automations` gains `guard_profile` → `guard_profile_id`, i.e.
`/heima/automations/guard_profile/<id>` (list without id). Resume I6b with it.

## Previous slice — I5 complete (I5c lab accepted 2026-11-03)

Planning HEAD `28d1623a` (CA4-174/175/176/177). I4i was finished by Claude (2026-11-02) while Codex was out
of quota; Codex should review `144fc83f`, `d684f664`, `16c39064`, `a3035d64` and all I5 commits.

Spec digest (I5):
- L0 §5.1.1 CA4-171 proof: user (not system-generated), no parent, first `call_service` of the
  context is light.* / homeassistant.turn_on|off|toggle with the Actuator in explicit
  `entity_id`, ≤ 60 s, consumed once, not a Heima context, self-check holds.
- L0 §5.1.1 CA4-172 table: 1 Heima ctx / pending match → heima; 2 ctx has calls → proof, else
  automation (user root) / integration (no user); 3 unconsumed explicit call ≤ 120 s consistent
  → rule 2 on that call; 4 parent → automation; 5 none → manual/approved_physical_control.
- CA4-173: diagnostic `(layer0.manual_control_ingress, call_service_not_observed)` once per
  process after a completed call; first-call record per context 120 s; `time_fired` vs
  `last_changed`. Self-check failure → rules 2, 3, 5 fall back to unknown.
- CA4-174 (rule 3): per-entity call queue; expected power from projected power (newest
  unconsumed call, else HA state at call_service); no-op calls not queued; unknown projection →
  ambiguous; oldest consistent call wins; rules 2 and 3 consume; any queued call blocks rule 5.
- CA4-175: queued calls keep derived parent/first-call/actor facts and UserActor, never HA user id.
- CA4-176: an intentionally reused context past 120 s can reach physical rule 5; accepted risk.
- CA4-177: Heima calls enter the same per-entity queue, marked heima but absent from external
  first-call memory; a rule-3 claim is heima/none even after pending timeout, and cannot revise
  Layer-5's unconfirmed outcome.
- Decisions D-I5-1..3 in IMPLEMENTATION_DECISIONS.md; correction event out of I5.

I5a: `adapters/ha/control_context_ingress.py` (process-scoped, created in `async_setup`);
`HALightApplyService` runs each call under a minted Context and returns the self-check;
`active_cycle_execution` records the diagnostic; `HAActiveCycle._classify_origin` applies rule 1
(Heima context or `RoutineApplyOwner.expects`), so Heima confirmations now project
`origin="heima"` (was `unknown`). Reader takes `classify_origin`. mutmut `also_copy` now includes
the HA platform modules (stats collection had failed since `16c39064`).

Review of I4i/I5a delivered to the developer on 2026-11-03. Findings: the manual-ingress
diagnostic is lost on owner replacement; an unbounded timed-out apply can claim a later edge as
Heima; a touched internal callable guard violates P-12; I5a property evidence and I4i C-05
evidence are incomplete. HA 2026.6.3 core confirms the callback sees `call_service` before a
blocking `async_call` returns. Developer approved D-I5-3 (required control with shared test
stand-in) and a separate formatting commit. `df380149` cleaned 46 V3 files and E731; Ruff
format/check passed and 16 delay tests passed. D-I5-3 now requires `control` on every
`HAActiveCycle`, with `NoBusControlIngress` for bus-free tests; 52 focused tests passed.
The CA4-172 meaning of "consistent with the edge" for rule 3 (toggle and contrary later calls)
has been sent to the developer for clarification before implementing that branch.
`c23d9d38` commits D-I5-3. I5a repair in progress: a failing regression showed the
process-wide failure diagnostic missing from a replacement owner's ledger; another failing
regression showed a timed-out target still claimed a later edge as Heima. Both are now fixed
in code, and the touched internal callable guard was removed under P-12. The repair gate:
4,739 V3 tests passed; Ruff format/check, mypy (305 source files), economy --check and
diff --check passed. mutmut on `expects` (5) and `note_failure` (2): all 7 killed.
`3c9e90bb` commits the review repairs. Next: complete I5b and I5c after the rule-3
clarification; independently prepare the edge-to-hold origin and actor forwarding. The hold
model now carries verified edge origin/proof/manual actor into lifecycle facts; the reader
forwards the classified UserActor into the existing ordered manual-event path, and the
active cycle derives the hold's ControlActor from it. A synthetic manual classifier in the
reader tests proves both direct-user and physical branches. Codex's I5b work (pure classifier, call queue and first-call memory, actor resolution,
edge-to-hold origin) was committed by Claude on 2026-11-03 after review, with the
missing test import, `ruff-v3.toml` reformatting and D1 (developer-approved: `turn_on`
always expects `on`, per CA4-174; brightness 0 is no longer ambiguous). The two gaps sent
to the developer are closed by CA4-175 (queued calls keep parent/first-call/actor) and
CA4-176 (reused context past 120 s reaching rule 5 is accepted). Gate: 4,791 V3 passed,
Ruff, mypy (306 files), economy --check passed. I5b-2 done: classifier mutmut 89/89 killed, edge-before-call boundary and
cross-rule Hypothesis invariants added. I5b-3 done: rule 2 consumes its context queued call; only first and
registered-target calls retained; edge time is always `last_changed`; HA Event fields read
directly, payload still validated; mutmut consume/on_call_service 176 killed, 7 equivalent.
I5b-4 done: lookup skips expired/missing/system users without stopping;
resolve_actors mutmut 30/30 killed. I5b-5 done: internal actor guards removed from `DivergenceHold.observe`
(P-12; single producer in `active_cycle_execution`); the 102 survivors came from a stale
`mutants/mutmut-stats.json` (only 5 tests mapped) — delete it before a mutmut run after
adding tests. Fresh: observe 149/149 killed, whole ingress module 364 killed + 13
equivalent. The two deferred I2b forwarding mutants (manual state must carry its own
`control_edge_id`) are killed; `ActuatorObservationCycleOwner.changed` has only
message-only survivors. **I5b complete.** Next: I5c lab (`lab_session.py` in background).
Follow-up (not blocking): `ReactionAutomationFeed.__init__` reads label resources on the event loop.
I5c (Claude, 2026-11-03): `probe_component/light.py` adds `light.heima_v3_lab_device` with a
configurable confirmation delay (HA keeps the call context ≤ 5 s, drops it beyond) and a
call-free `device_update`; `manual_origin_probe.py` installs the I3 Room with that light and
reads committed facts per path. The lab found two real defects: `async_setup` failed because
`ha_core.callback` cannot mark a bound method; a `partial` is unwrapped by HA to the unmarked
method, so the listener then ran in the executor and `request_cycle` raised before queueing.
Fixed with a marked closure; the test stub now mirrors HA (marks and unwraps partials).
D-I5-4 records CA4-174's lab-confirmed rule (zero `brightness`/`brightness_pct` expects off;
every other `turn_on` expects on). A proposed D-I5-5 contradicted Layer 0 §5.1.1 rule 2 and was
withdrawn: a userless call is `external_integration`, also for an HA automation. `lab_session`
empties `config` in place (replacing it left Docker Desktop's bind mount stale). Final lab
(`manual_origin_probe.py`), 15/15 per spec: dashboard admin/resident, toggle,
homeassistant.turn_on, Assist → manual with UserActor; script, scene → external_automation;
automation → external_integration (no user); device_update on/off → physical; late 7 s
automation → external_integration, script → external_automation, dashboard → manual resident;
zero brightness at 0 s and 7 s → off, manual resident. `manual_ingress_selfcheck_probe.py`:
a Heima call confirmed after 20 s is claimed `heima` by rule 3 (CA4-177); with `light`
call_service events hidden, the self-check warns once, the Heima edge stays `heima` and a later
resident edge is `unknown` with no manual-control (CA4-173). A template light's own
`input_boolean` call carries Heima's context and satisfies the self-check, so the probe uses the
call-free probe light. Gate: 4,817 V3 passed, Ruff, mypy (306), economy --check; mutmut
`start` 12 killed; after the spec realignment `_expected_power`/`_call_decision` 60/60 killed.
Resolved (not I5): the resting lab database blocked the active cycle with "Configured Reaction
has no authority projection". It was a stale 2026-10-30 composition (I3/I4b era) with a Layer-5
Reaction but no `reaction_configurations_v1` / authority rows, which I4c introduced on
2026-10-31; current first-start apply writes them (I4i reads them). Fail-closed blocking is
correct. The stale database was removed from the isolated lab; restart showed no Heima error.

## Completed slices

- I4a–I4c: accepted; I4b presentation/descriptor-label modules are consumed by I4i.
- I4d–I4f: accepted, including writer contention fix `29b965f4`; HA manual origin remains unknown/none until CA4-171 before I5.
- I4r: writer lease, active-cycle and startup refactors accepted (`9c26301b`, `5a3c5f14`); economy did not rise.
- I4r2: named typed cycle phases, relocated decision/apply/hold tests; C-05 relocation exemption; accepted `3b00a0f6`.
- I4g: delayed vacancy off and lab acceptance; accepted `ba962102`.
- I4h: end-to-end two-Reaction HA lab accepted `51c7482c`.
- I4i: HA entities (occupancy, health, automation state) lab accepted at `a3035d64`.
- I5a–I5c: manual and physical ingress; I5c lab accepted 2026-11-03.

## Open decisions and limitations

Developer approved D-I5-3 on 2026-11-03; recorded in `IMPLEMENTATION_DECISIONS.md`.

CA4-171 owns trusted HA manual origin before I5. Full CA4-161 Layer-4 scope/
slot acceptance, remaining Layer-3–7 consumers, calendar diagnostics and the
Layer-5 catalog beyond this routine remain later work. Source-age expiry has
no staged active consumer; mass eviction latency is accepted (decision S-04).
CT-4 remains a release gate for automatic comfort-trajectory action.
