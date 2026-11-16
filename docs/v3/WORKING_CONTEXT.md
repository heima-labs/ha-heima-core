# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `25e6f517`. Read the map, decisions and code/policy rules once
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

## Current slice — AD-r2 done (2026-11-16)

Planning HEAD `25e6f517` checked; its two unrelated untracked files were untouched.
AD-r2 implements CA4-193/S9,S11–S13 for Layer 5. Guard Profile public
payload/read definition is `{guard_profile_id, subject, bindings}`, each binding
`{capability, canonical_binding}`. Reaction public definition has its own id,
descriptor id/version, `relation_profile`, subject, descriptor configuration and
`display_name`; trigger, bundle, guard reference and timing are nested inside
`canonical_descriptor_configuration`. The same image drives `add`/`replace`,
`objects/get`, `expected_fingerprint` and diff pointers. `rename` retains its
single-field payload. Existing Layer-5 archives and durable schemas are unchanged.

Changed: `runtime/layer5_definition_json.py`, Layer-5 staging/restaging, object
fingerprint/websocket and successor diff; panel forms/locales/bundle, fixtures,
lab scripts, tests, economy ratchet, CA4 reconciliation and evidence. Full V3
gates passed: 5,498 Python tests, Ruff format/check, mypy 322 files, economy,
diff and CA4-193 coverage. Node 34/34. CA4-192 remains green in the full suite.
C-08: exact error tuple/fuzz tests cover Layer-5 boundary; selected fingerprint
mutants 22, 21 killed, one equivalent type-only `cast`. The isolated HA V3 lab
passed first-start preview/apply, `objects/get` definitions, ambient-dark S1–S4
and restart; it restored config and revoked credentials. No home installation.
See `testing/AD_R2_DEFINITION_EVIDENCE.md`. No AD-r2 spec question or new
implementation decision. Guard ratchet 701 → 704 for three JSON trust-boundary
checks.

I7 remains the next slice. Its approved Q1 is an offline read-only audit of a
copy of `heima_v3.sqlite3`; draft its mini-spec for developer approval before
code. Home install still requires explicit "ok, procedi". Prior I7 plan: full
HA backup plus copy of V2 `custom_components/heima/`, `.storage/heima_*`,
`core.config_entries`, `core.entity_registry`, `core.device_registry`; remove V2
entry, scrub registry, archive V2 storage, restart; deploy tracked V3 from
`git archive`, restart, add entry and run guided first start. Rollback with full
backup or targeted restore while HA is stopped. V2/V3 share domain `heima`;
V3 stores only `heima_v3.sqlite3` and has no `async_unload_entry`. Kitchen
parity needs a lux Sensor and `below` hysteresis for `ambient_dark`; Q3 binds
V3 Persons to existing HA users/Persons only. The live solar-elevation Sensor
wiring remains an open item outside AD-r2. CA4-192/S10 still awaits the shading
and `quiet_hours.v1` kinds. Preserve unrelated `docs/assets/heima-avatar-kit/`.
I7 audit mini-spec drafted for developer approval; no script, test, home install
or planning edit. Only `docs/v3/WORKING_CONTEXT.md` changed. Git HEAD `2b2ca23a`
and planning HEAD `25e6f517` match the handoff; both worktrees have only their
previously noted unrelated untracked files. No tests or gates ran for this
documentation-only approval checkpoint.

Open design questions for approval: (1) `decode_queued_fact` requires a staged
`FactValueDecoder`, but no general offline decoder is present; define the exact
decoder policy before treating every fact type as audited. (2) A per-Reaction
`reaction.decision.*` state is write-on-change; an apply can have no same-cycle
decision row, so a complete one-to-one decision-to-apply join cannot be claimed
from persisted facts alone. Report such links as unproven rather than missing.
(3) Offline continuity can inspect durable metadata, but a copy lacks live
queue acknowledgement/staged binding proofs needed by `ReadHistoricalResult`;
its verdict must be limited to recorded boundaries and explicit uncertainty.
Exact next action: obtain approval of the I7 audit mini-spec, then implement only
the approved offline read-only script against a copy of `heima_v3.sqlite3`.

Spec digest (I7): L0 §§4.1–4.4 owns committed fact rows, retention and durable
observation continuity; cycle facts and `CycleCommitMarker` commit atomically.
State is write-on-change and events append occurrences; retained count is not
an intake or cycle count. L0 §4.4 separates retention truncation from observation
gaps and treats unknown metadata as incomplete. L0 §5 owns `FactSource` and
correlation origins; provenance is not authorization proof. L1 §§3.1,4 owns
`HouseFact` event/value and provenance envelopes. L5 §5.2 owns per-Reaction
decision state; §6.1 owns `actuator.target_lifecycle` decision/observation/close
phases keyed by `apply_step_id`; L0 §4.2 owns append-once event behavior.

## Previous slice — CF done (2026-11-14)

Minimal config flow: one empty `Heima` entry, `async_setup_entry`, platforms
forwarded; lab YAML without `heima:`. No `async_unload_entry` (removal needs a
restart). See `testing/CF_CONFIG_FLOW_EVIDENCE.md`.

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
