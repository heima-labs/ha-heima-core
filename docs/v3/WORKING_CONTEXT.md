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

## Current slice — AD-r1 done (2026-11-15)

Planning HEAD `d222e1ed` checked. AD (CA4-192 `ambient_dark`) implemented by
Claude (Codex override): closed guard-capability module, canonical guard binding
list, admission veto (`action_guard_active`, `failed_guard_capabilities`), Devices
`lx` Sensor and hysteresis Fusion shapes, initial core units (`deg`, `lx`, `rad`),
quantitative Sensor decode at restart/successor, consumer impact, panel forms
("Act only when dark" binding). Decisions D-AD-1..3 (implementation choices, for
developer review). 5,478 V3 tests, Node 34, Ruff, mypy (320), economy (guard
ratchet 688 → 691, trust-boundary discriminators), diff passed; CA4-192 coverage
S1–S9, S11, S12 (S10 has no shading/quiet_hours code). Isolated lab 18823 passed
S1–S4; mutmut 31/27 killed, 4 equivalent. See `testing/AD_AMBIENT_DARK_EVIDENCE.md`.
Open item (not in plan): live HA core Sun Sensors are not wired (observer location
not captured in change-set snapshots; `solar_pair_admission` unused), so the admin
path cannot stage a solar-elevation `ambient_dark` (or `solar_incidence`) yet.

I7 interrupted state (unchanged): install plan given in chat — HA backup plus file
copy of V2 `custom_components/heima/`, `.storage/heima_*`, `core.config_entries`,
`core.entity_registry`, `core.device_registry`; remove the V2 entry, scrub the
registry, archive `.storage/heima_*`, restart; deploy V3 from `git archive`
(tracked files only: the worktree has untracked V2 dirs
`custom_components/heima/{runtime,entities}`); restart, add the entry, guided
first start. Rollback: full HA backup, or targeted restore with HA stopped.
Findings: V2 and V3 share domain `heima`; V3 stores only `heima_v3.sqlite3`; no
`async_unload_entry`. V2 kitchen = `room_smart_lighting_assist` (on when lux dim)
+ `room_vacancy_lighting_off` (120 s, `light.cucina`, `light.cucina_finestra_cucina`);
motion source `binary_sensor.browser_mod_a1a5bb60_f9d7def1`. The kitchen needs a
lux Sensor (`lx`) and a `below` hysteresis in Devices for `ambient_dark`.
Decisions (developer, 2026-11-15): Q1 offline read-only audit script on a copy
of `heima_v3.sqlite3` inside I7, mini-spec approval before code; L8 §14.1 after
I8. Q3 V3 Persons bind only existing HA users and Persons; create none.
AD review (developer, 2026-11-15): D-AD-1 fixed (guard bindings carry only the
FactRef; `occupancy` pass value lives in the guard contract; stored archives with
`pass_value` no longer restage — no backward compatibility); restart unit decode
in two passes (`archived_state_source_units`); D-AD-3 dropped (it is L0 §4.7).
D-AD-2 open: Devices payloads must be the complete typed definition (L8 §6.2), but
the JSON encoding of union-typed fields is unspecified; affects the I6 mapping
Sensor and physical Fusion shapes too. Closed by CA4-193 (planning `beeb8a5e`):
payload = canonical definition = owning dataclass field for field (L1 canonical
JSON, all fields, `null`), union members tagged `kind` = snake_case dataclass
name, `objects/get` in the same encoding.
CA4-193 D4 (planning `8b1b83bf`): the definition is the administrator-authored
part of the owning dataclass (own id included; generation id/index, fingerprint,
staging actor/instant, compiled plans excluded); guard binding
`{capability, canonical_binding}`; reaction descriptor fields inside
`canonical_descriptor_configuration`.
Codex is unblocked (2026-11-15): Codex implements again; Claude reviews.
Next: AD-r2, then the I7 audit mini-spec; home install only after "ok, procedi".

AD-r1 changed the Layer-2 JSON codec, change-set decoder, successor diff and
fingerprint, object websocket, panel forms/bundle, fixtures and lab scripts.
Full V3 gates passed (5,492 Python tests, Ruff format/check, mypy 321 files,
economy, diff); Node 34 passed. S3 guided sequence and AD ambient-dark
acceptance passed in the isolated HA V3 lab; config restored and temporary
credentials revoked. C-08: 78 selected mutants, 72 killed, 6 equivalent or
message-only. No open AD-r1 spec question or decision. CA4-193/S9,S11–S13
remain for AD-r2; CA4-192/S10 requires shading/quiet_hours kinds. Exact next
action: start AD-r2 in a new session with `v3-slice-start`. See
`testing/AD_R1_DEFINITION_EVIDENCE.md`. Preserve unrelated
`docs/assets/heima-avatar-kit/`.

Spec digest (AD-r1, CA4-193, L8 §6.2): payload `add`/`replace` = canonical
definition = `objects/get` definition = owning spec dataclass (L2 `Sensor`,
`FusionRule`, `Actuator`, `Room`, `Opening`, `Person`), field for field under
L1 §3 shared canonical JSON (RFC 8785): every field present, `null` for absent
optional, missing/extra field = StagingError with RFC 6901 `field_path`; nested
dataclass = field object; tuple = array; set = array in contract order; mapping
= string-keyed object. Union-of-dataclasses member (`Sensor.binding`,
`Sensor.interpretation`, `FusionRule.strategy`, `FusionRule.stability`) adds
`kind` = snake_case dataclass name; `None` stays `null`; unknown/missing `kind`
rejected. `expected_fingerprint` = SHA-256 of that JSON. Layer-2 archive
(`$type/$fields`) unchanged. Scenarios CA4-193/S1–S8, S10 (S9, S11–S13 in AD-r2).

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
