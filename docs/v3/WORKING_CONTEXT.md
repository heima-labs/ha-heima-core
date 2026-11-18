# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `e50b720e`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-10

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

## Current state — I7f CA4-195 home-found fixes (2026-11-18)

Planning HEAD checked: `e50b720e`. V3 is installed at home on `12c7a55d` with
the I7 configuration and acceptance week in progress; this slice is not
deployed there. The home smoke test found that entry turns the kitchen light
on and leaving turns it off. The remaining §5 checks are daylight block,
return before due, manual hold and clean restart; then run the offline audit
(`testing/I7_HOME_INSTALL_PROCEDURE.md`).

I7f changes the Layer-5 light safe-direction translation, per-bundle guard
requirements, optional occupancy guard handling in staging, archived plan
loading, due evaluation, delay signatures and consumer impact. It also types
Formula compiler rejection at staging and repairs panel numeric re-entry,
guard occupancy remove/add and draft Cancel alert clearing. The bundle and
en/it labels are rebuilt. CA4-195/S1–S8 and S11 have behavioral tests; S9,
S10 and S12 are exempt for the stated out-of-scope features. Existing
occupancy-bound archive restage has a regression test. No archive shape or
casa occupancy producer changed.

Verified: 5,656 V3 tests, Node 40, Ruff format/check, mypy (323 files),
economy, diff and CA4-195 coverage passed. C-08 selected-function triage
found 193 killed and a redundant branch that was removed; its focused rerun
killed 43, with four runtime-no-op `cast` survivors. Other survivors are
equivalent or outside changed decision lines. No new spec question or
approved implementation decision arose.
The changed code and tests are in the runtime, panel and frontend files named
in the I7f request; evidence is `testing/I7F_CA4_195_EVIDENCE.md`.

Open: C-08 mutmut for CA4-194a remains pending; CA4-194b (stability edit of
generated rules, L8 Devices view) and the mandatory post-I7 form usability
work remain separate slices. Exact next action: continue the I7 home
acceptance procedure in a new session without deploying this change during
the acceptance week.

Spec digest (CA4-195): the registered light translation accepts exactly a
power-off-only target as `safe_direction`; other complete targets derive
`default`. A bundle requires the union of member capabilities: `default`
requires occupancy, `safe_direction` requires none. A bound optional guard
still vetoes. A missing required occupancy binding fails staging; a guardless
routine matches directly to eligible and omits guard values from its delay
signature. Due actions still use common admission. Formula compiler
`ValueError`/`TypeError` maps to typed `/strategy/configuration` `invalid_value`.

## Previous slice — CA4-194a core-generated casa occupancy (2026-11-17)

Planning `71c0665b`: core-generated casa `occupancy.physical` derives Room,
casa Sensor and Person evidence with the approved weights and threshold.
5,640 V3 tests and all gates passed; S1–S12 and S15–S18 covered. CA4-194b
owns stability editing and the Layer-8 view (S13/S14). The pre-194 archive
cannot restage; home began with a fresh V3 database. C-08 for this slice is
pending. See `testing/CA4_194A_CASA_OCCUPANCY_EVIDENCE.md`.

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
