# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `2b111b3f`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-23

- Branch `feat/v3-implementation`. I1–I3 and I4a–I4i accepted in the isolated HA
  V3 lab; I5a–I5c and I6a–I6c accepted. I4h covers the two-Reaction lab house.
- R1 and R2 typed staging failures complete. R2b is `96a174b6`; see
  `testing/R2B_STAGING_ERROR_EVIDENCE.md`. Full V3 at R2b: 5,187 passed.
  C-08 (commit `28d1bb6a`) replaces typed-error mutmut with full-quadruple
  table checks and fuzz guards; do not restart mutmut for those errors.
- Preserve the unrelated untracked `docs/assets/heima-avatar-kit/`; S3 left it untouched.
- Before each new slice, `AGENTS.md` and `v3-slice-start` now classify Luna High versus
  Sol Medium from the task; the developer only changes the VS Code model when needed.
- IMb-r review corrections verified: 5,392 V3 tests, Ruff format/check, mypy
  (315 files), economy, diff and CA4-181/188 coverage passed. Isolated HA V3
  guided sequence and preview/apply probe passed; see
  `testing/IMB_R_REVIEW_EVIDENCE.md` for C-08 triage and lab limits.
- I6d verified: 5,401 V3 tests, Ruff format/check, mypy (317 files), economy,
  diff and CA4-190/S1–S8 coverage passed. Node: 23 passed. The isolated HA V3
  lab passed four first-start applications and the governance grant/revoke path;
  C-08 triaged 178 selected mutants; see `testing/I6D_GOVERNANCE_EVIDENCE.md`.
- CF verified (2026-11-14): Heima starts from a single config entry; 5,447 V3
  tests and all gates passed; developer added the entry on lab 18824.
- I6f (1) verified (2026-11-14): panel graphics pass accepted by the developer's
  visual check on lab 18824; 5,447 V3 tests, Node 33, all gates passed; see
  `testing/I6F1_GRAPHICS_EVIDENCE.md`.
- AD-r1 verified (2026-11-15): Layer-2 editable definitions use CA4-193 JSON;
  5,492 V3 tests, Node 34, all blocking gates and both isolated lab sequences
  passed. C-08 selected mutants: 78 checked, 72 killed, 6 equivalent/message-only.
  See `testing/AD_R1_DEFINITION_EVIDENCE.md`.
- AD-r2 verified (2026-11-16): Layer-5 editable definitions use CA4-193 JSON;
  5,498 V3 tests, Node 34, all blocking gates and isolated HA acceptance passed.
  C-08 fingerprint mutants: 22 checked, 21 killed, one equivalent cast. See
  `testing/AD_R2_DEFINITION_EVIDENCE.md`.

## Current slice — CA4-204a complete, review corrected (2026-11-24)

Implementation base `193bb9f5`; planning HEAD `2b111b3f` (CA4-204 spec
`255f10e4`). Sensor vacancy stages `None` as `required`, persists in Layer-2
archives and JSON, appears in the panel, and changes the Sensor and generated
Fusion fingerprints. The Room rule has one unbound last previous-cycle self
input. Formula version `2` applies the sufficient-False shortcut and Room
continuation; continued facts carry evidence and Layer 4 uses the
`physical_continued` route. Legacy archived Sensors without the field decode
as unset for bootstrap restage. Generated Stability edits still rederive.

Focused formula, Sensor, Fusion fact, room and successor tests passed. Full gate:
5,798 passed, one opt-in skip; Ruff format/check, mypy (328 files), economy and
diff passed. Node: 40 passed; panel bundle rebuilt. CA4-204 coverage is
informational, S1–S11 and S13–S15, S17–S20 covered. S12 needs deferred health
ratios; S16 needs Layer-3 I9. CA4-196 prior uncovered S14–S20 and S22 remain
outside this slice. C-08 selected compute mutants: 117 killed, 24 message-only,
17 others; six behavioral survivors killed in manual checks after new tests;
the rest are unchanged lines or equivalent false/cast substitutions. No live
lab or deployment.

Spec digest: L2 §2.4/§3 defines Sensor vacancy `required|sufficient`; default
is `required` for evidence and `None` for other Sensors. L2 §5.3 step 2 needs
no retained True/conflict; a sufficient False or all required groups and the
false threshold concludes. Step 3 continues the previous Room value only with
a retained vote, no conflict and available self input; support is agreeing
score. Room shape requires an unbound last self input; casa has none. L2 §2.5/§9
fingerprints include vacancy and formula version. L4 §9.1 routes continued
physical occupancy normally with distinct provenance. Deferred: L2 §2.6.2,
L8 §14 (no consumer), L3 I9 censoring and D2 suggestion prefill.

Review correction CA4-204a-r (2026-11-24): `FusionCycleOwner` rebuilt the
committed Fusion fact without its evidence, so `continued` never reached the
stored fact or Layer 4; the commit and baseline paths now pass a thawed copy
(`prepare_evidence` rejects a frozen mapping). New durable kitchen test
(mmWave `sufficient`, camera `corroborating`) covers S2, S3, S5 through
Stability and fails on the prior code. Legacy archive decode is now tested
(None for non-evidence, `required` for evidence, same fingerprint). The panel
shows the vacancy choice only for a non-null value. Gates: 5,801 passed, one
opt-in skip; Ruff, mypy (328 files), economy, diff passed; Node 40 passed.

Deployment D1 (2026-11-24): home-copy restart test passed on `8fb954dc`
(`cucina_physical` invalidated, all Layer-5/4 impact `semantic_only`); the
developer deployed `8fb954dc` with `scripts/deploy_heima_v3.sh` (`f4fcccd0`).
Post-deploy: removing the casa `occupancy` binding from `cucina_spegnimento`
failed ("validation unavailable"): a guard-profile replace used by a Reaction
raises an unbound `conflict`; workaround = revalidate `luce_cucina_spegnimento`
and `luce_cucina_finestra_spegnimento` in the same session first. Specified as
CA4-207 (planning `96477d6f`); CA4-206 build info specified (`76bbf643`).

Exact next action: slice ADOPT-1 (CA4-207, DEVELOPMENT_PLAN "Post-D1 fix"),
then block D2 from SUG-1; INFO-1 (CA4-206) closes D2.

## Previous slice — CA4-200-B1-r complete (2026-11-19)

`2c1efc93`: generic producer impact; S1/S6/S9 green, full gate 5,724 passed,
one opt-in skip. B2 owns remaining scenarios. No deployment.

## Previous slice — CA4-196a generated Room occupancy (2026-11-19)

Planning `69cdfbab`: core-generated Room `occupancy.physical` derives same-Room
evidence Sensors once per correlation group, reserves `room_occupancy.` IDs and
feeds casa derivation. Full gate: 5,677 V3 tests, Ruff, mypy, economy and diff
passed. C-08 triaged 347 selected mutants. The post-I7 panel Fusion form still
needs its Room-rule default corrected; no home deployment during I7 acceptance.

## Previous slice — I7a-r offline audit correction (2026-11-16)

Planning HEAD `25e6f517` is unchanged. The approved mini-spec is
`docs/v3/testing/I7_AUDIT_MINI_SPEC.md`. Corrected `scripts/v3_audit_offline.py`
to derive ordinal gaps from all stored rows, including rejected rows, detect
leading gaps from 1, and require accepted neighbour times for loss explanation.
The script uses `mode=ro&immutable=1` for a copy without `-wal`, or `mode=ro`
when `-wal` exists. `tests/v3/test_audit_offline.py` has 109 passing focused
tests. All 5,607 V3 tests and Ruff, mypy, economy and diff gates pass; C-05/C-08
mutation results and survivor equivalences are in `testing/I7A_AUDIT_EVIDENCE.md`.
The unrelated untracked `docs/assets/heima-avatar-kit/` remains untouched.
The script opens a coherent copy only; no home database or HA installation
was accessed. Target lifecycle facts require same-cycle canonical operation
bytes. Only recorded loss intervals explain ordinal or cycle gaps. Append-once
operations do not explain gaps; a failed cross-cycle re-emission has no durable
trace. The `sqlite_cycle_batch.py` drop branch has no production trigger and
remains a P-13 candidate for the next drift review, outside I7.

I7a-r2 (2026-11-17): the lab run on lab 18824 found decision `expected_facets.power`
checked as `on`/`off`; L5 CA4-168 requires canonical JSON `true`/`false`. Fixed;
5,609 V3 tests and all gates pass; lab rerun has 0 anomalies and 19 matched chains
(`testing/I7A_AUDIT_EVIDENCE.md`). Run the script with `PYTHONPATH=.` from the root.
Panel labels (2026-11-17): 23 form-starter fields rendered without a caption
(L8 §12); en/it `field.*` labels added, Node test checks every starter key; bundle
rebuilt. Node 35, 5,609 V3 tests and all gates pass.
Panel/backend contract (2026-11-17): Layer-5 definitions use the full CA4-193
`Location` field object; a pytest contract test now stages panel-built payloads
end to end. See `testing/I7_PANEL_CONTRACT_EVIDENCE.md`. 5,624 V3 tests, Node 37.

No new spec decision or open spec question arose. Exact next action: I7 home
install awaits explicit approval.

Spec digest (I7): L0 §§4.1–4.4 owns committed fact rows, retention and durable
observation continuity; cycle facts and `CycleCommitMarker` commit atomically.
State is write-on-change and events append occurrences; retained count is not
an intake or cycle count. L0 §4.4 separates retention truncation from observation
gaps and treats unknown metadata as incomplete. L0 §5 owns `FactSource` and
correlation origins; provenance is not authorization proof. L1 §§3.1,4 owns
`HouseFact` event/value and provenance envelopes. L5 §5.2 owns per-Reaction
decision state; §6.1 owns `actuator.target_lifecycle` decision/observation/close
phases keyed by `apply_step_id`; L0 §4.2 owns append-once event behavior.

## Previous slice — I6f (2) avatar done (2026-11-14)

House avatar from committed casa facts (CA4-189), `avatar {state, season}` in
`overview`, 96 px header (72 px under 600 px) accepted on 18824. Open planning
notes in `testing/I6F_HOUSE_AVATAR_EVIDENCE.md`.

## Previous slice — I6g-r3 done (2026-11-14)

Frontend only: object reference of cross-object and preview errors (§6.3),
translated `reference_kind` (§12). 5,413 passed; developer verified on 18824;
see `testing/I6GR3_ERROR_OBJECT_REFERENCE_EVIDENCE.md`.

## Previous slice — I6g-r2 done (2026-11-14)

D-I6-6: successor Reaction generation ids hash the prior durable
`configuration_generation_id`. Fixed F1–F3 of `testing/I6GR_CLAUDE_REVIEW.md`.
5,413 passed; see `testing/I6GR2_SUCCESSOR_ID_EVIDENCE.md`.

## Previous slice — I6g-r done (2026-11-11)

I6g-r re-added removed Reaction/guard-profile ids as successor generations,
bound stored-Reaction staging errors to the causative guard edit, checked
guard-profile drift and showed the complete saved definition. 5,412 passed.
Claude review F1 (successor id collision) fixed by I6g-r2.

## Previous slice — I6g done (2026-11-10)

I6g implemented seven object detail/edit forms and Layer-5 guard-profile
replace/remove. Node 27, focused Python 133, full V3 5,405, Ruff, mypy,
economy, diff and CA4-181/188 passed; lab Fusion edit and Reaction rename
passed. See `testing/I6G_OBJECT_DETAIL_EVIDENCE.md`. Visual panel check remains
outside I6g-r. Next planned slice after I6g-r is I6f.

## Previous slice — I6d done (2026-11-09)

IMb-r committed as `d57fd62f`. I6d adds HA-role-filtered `overview` and `todo`
reads, exact promotion/consent-authority/consent heads, confirmed immediate
commands, and first-start guidance through the existing change-set forms. The
changed areas are HA registration/startup, runtime governance snapshot and
projection, panel source/locales/bundle, behavior and lab tests, reconciliation,
evidence and this context. Planning HEAD `369b3aa5` clean. No open spec question.
Avatar kit untouched. Next action after this DCO commit: I6e in a new chat;
do not start another slice here.

Spec digest (I6d): Layer 8 §4 resolves independent administrator/resident axes;
§6.1 confirms immediate actions and keeps them outside change sets; §11 resumes
first start from applied objects, each step using ordinary preview/apply. Layer 8
§13 CA4-183 gives consent requests only to authority residents with exact
Reaction generation and transition ids; CA4-184 gives automations to admins and
residents, with revoke preconditions only for authority residents and granted
Reactions. CA4-190 adds admin governance preconditions to `overview`, including
current authority list/grants. Layer 5 §4.2 fences promotion and consent to current generation/head;
authority-list changes require dispositions for every grant by a removed actor.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` §I6 and `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the
  frontend toolchain, tests, command limits, form scope and layout.
- S1 adds `add`/`replace`/`remove` after first start for Room, Sensor, Fusion,
  Actuator and Person with expected fingerprints. S2a/S2b do the same for Layer 5;
  S3 tests the guided sequence over websocket. This is an implementation gap,
  already sized and approved 2026-11-04, not a new specification question.
- I6c owns the change-set bar, preview, apply, rebase and exit warning. I6d
  owns first-start guidance, promotion and consent. CF creates the integration
  before I7. No V2 migration.
- Developer approved automatic signed-off commits after each verified block.
  Do not push, merge, publish or deploy by implication. Preserve the untracked
  avatar kit. Do not modify `AGENTS.md` or the Mutation rule for C-08; Claude owns them.
- Remaining Layer-3–7 consumers, calendar diagnostics, the Layer-5 descriptor
  catalog beyond the routine and CT-4 release gate remain later work.
