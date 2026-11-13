# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `8b41451b`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `8b41451b`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-13

- Branch `feat/v3-implementation`. I1–I3 and I4a–I4i accepted in the isolated HA
  V3 lab; I5a–I5c and I6a–I6c accepted. I4h covers the two-Reaction lab house.
- R1 and R2 typed staging failures complete. R2b is `96a174b6`; see
  `testing/R2B_STAGING_ERROR_EVIDENCE.md`. Full V3 at R2b: 5,187 passed.
- I6f completed (2026-11-13): house avatar state/season selection (CA4-189).
  - Backend: `house_avatar.py` pure functions select state from fact precedence (vacation > away > guest > sleeping > working > relax > home) and season from meteorological calendar + hemisphere shift.
  - projection adds avatar={state, season} to overview; filtering by viewer role at backend.
  - Tests: 16 unit (house_avatar), 5 integration (projection), 10 Node (avatar.js). Scenarios S1–S7 covered; S8 (away+alarm) deferred per spec (no away_alarm shipped).
  - Frontend: avatar.js selectAvatarImageUrl/selectAvatarAltText; 28 WebP static + 7 GIF animated; static when prefers-reduced-motion.
  - Images: 35 files (28 WebP, 7 GIF) in custom_components/heima/frontend; registered in panel.py static paths.
  - Ruff format/check, mypy, npm test: all passed.
  - Gates: focused runtime 28 passed, npm 38 passed. Full gates pending.
- Commit: `0dbbe202` CA4-189 I6f avatar.
- Untracked: docs/assets/heima-avatar-kit/ (avatar-kit left untouched per task rule).

## Current slice — I6f done (2026-11-13)

CA4-189 house avatar in panel header. Avatar state selected from fixed precedence
over committed facts; season from meteorological calendar + hemisphere. Residents
see selected state; others see season's home. Images: 28 WebP static, 7 GIF animated.

Changed: `house_avatar.py` (new, 95 lines, pure functions), `panel_governance_projection.py`
(avatar output, 30 lines), `panel.js` (avatar rendering, 5 lines), `avatar.js` (new, 41 lines),
`panel.py` (static registration, 8 lines), `locales/en.json` and `it.json` (12 keys each,
avatar state/season translations), `avatar.test.js` (new, 75 lines, 10 tests), `house_avatar.test.py`
(new, 190 lines, 16 tests), `panel_governance_projection.test.py` (+5 tests, avatar scenarios),
`heima-panel-v3.js` (rebuilt bundle).

Tests: house_avatar.py 16 tests, panel_governance_projection.py +5 tests (avatar S1–S7),
avatar.test.js 10 tests (URL/alt-text selection, reduced-motion). No existing tests broken.
Scenarios: S1 vacation, S2 activity, S4 home, S5 guest, S6 hemisphere, S7 reduced-motion covered;
S8 (away+alarm) not implemented per spec decision (away_alarm deferred to later issue).

Spec digest (I6f CA4-189): Layer 8 §5.5 house avatar state/season selection, viewer filtering by role (Layer 8 §4.1), Image selection per prefers-reduced-motion. No new observers, no new command, no schema change. Pure domain functions with explicit inputs; avatar={state, season} carried in overview by projection; panel receives only filtered avatar, never derives it.

Next: close slice per v3-slice-close procedure.

## Previous slice — I6g-r done (2026-11-11)

Planning HEAD `8b41451b` (CA4-191); implementation base `47b6b99c`.
I6g-r re-adds removed Reaction and guard-profile ids as successor generations,
appends guard-profile `replace` generations, binds stored-Reaction staging errors
to the causative guard edit, checks stored guard-profile drift, and shows the
complete saved definition in the inspector. CA4-191 is reconciled: Layer-5
staging reports `StagingError`s, and CA4-180/S5 is withdrawn.

Changed: governance storage, Layer-5 restaging and change-set preview, runtime
commit/read, three websocket staging calls, frontend forms/panel/bundle, Node
and runtime tests, development plan, CA4 reconciliation and this context.
No public HA command or schema changed. Untracked avatar kit untouched.
Focused runtime: 138 passed; Node: 28 passed. Full gates: 5,412 passed;
Ruff format/check, mypy (317 files), economy, diff and CA4-180/188 coverage
passed. C-08: one mutmut run selected 871 mutants in five functions: 735
killed, 73 message-only, 63 other survivors at run time. Changed-line
survivors were killed by expanded B1/B3 assertions and checked by hand;
prior-generation-index substitution in the profile-id hash is equivalent
under the specified unique append-only identity contract. Remaining survivors
are unchanged lines or exempt typed-error binding. Websocket/preview wiring is
plumbing (C-05); typed error binding is exempt (C-08).
Claude review (2026-11-12, `testing/I6GR_CLAUDE_REVIEW.md`): items (2)–(5) match the
spec; F1 open — a second remove/re-add of an unchanged Reaction fails apply on a
`configuration_generation_id` collision (successor id hashes the stored Layer-5
generation id, not the prior configuration generation). F2/F3 low.
Next: I6g-r2 (D-I6-6, approved 2026-11-12) fixes F1–F3; then the visual panel check,
then I6f.
The D-I6-5 mockup copy is `docs/v3/reference/mappa_heima_mockup.html` (non-normative).

Spec digest (I6g-r): Layer 8 §7 retains removed identity; Layer 5 §4/§4.2
appends immutable guard-profile and Reaction generations, restoring Reaction
in `notification_only` with no inherited authority or consent. Layer 0 §4.7
and Layer 8 §6.2–6.4 bind blocking staging errors to the edited object and
keep preview/apply exact. I6g item (1) requires the complete saved definition
including empty and `null` values. CA4-191 withdrew CA4-180/S5.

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

## Previous slice — I6c done (2026-11-09)

The session change bar lists and edits/discards staged adds. The three-block
preview renders CA4-181 `ObjectDiff` leaf paths, impact entries and blocking
errors. Apply uses a retry-stable `operation_id`; rebase reloads object
fingerprints, preserves safe edits and exposes conflicts without overwriting.
Page unload warns while edits remain. Supported authoring forms are still add-only
(D-I6-4); conflicting adds can be edited or discarded. Backend diff also handles
replace, remove and Reaction metadata. Changed: frontend state, panel, locales and
bundle; Layer-8 object query and diff staging; focused tests, isolated lab probe,
CA4-181 reconciliation, evidence and this context. Full V3 gates: 5,383 passed;
Ruff format/check, mypy (313), economy, diff-check and CA4-181 coverage passed.
Node: 18 passed. Isolated HA V3 lab passed preview/apply/retry/stale-base and
bundle checks with automatic restoration. C-08: 103/103 selected mutants killed.
A source-age-gap Hypothesis test failed once in an earlier full run and passed
on focused rerun and two later full runs. No open spec question. Planning HEAD
`6186cf6b` clean. Implementation HEAD before this commit: `1c70141d`; its two
intervening IMb-r documentation commits are unrelated. Avatar kit untouched.
Next action: I6d in a new chat; do not start it here.

Spec digest (I6c): Layer 8 §6.2 keeps one canonical edit per object in the browser
session and warns before exit; §6.3 requires a three-block preview, field-level
`ObjectDiff` with RFC 6901 leaf paths, and a reviewed impact fingerprint;
§6.4 applies against the exact base with `operation_id` replay and re-previews
after rebase. CA4-181/S1–S3 cover replace, add and remove diffs.

## Previous slice — S3 done (2026-11-08)

Guided websocket sequence passed in the isolated HA V3 lab, 5,376 V3 tests passed;
see `testing/S3_GUIDED_SEQUENCE_EVIDENCE.md`. Commit `219a4f20`.

## Previous slice — IMb done (2026-11-08)

IMb committed durable `configuration_invalid` effects for breaking Reaction
impacts; see `testing/IMB_CONFIGURATION_INVALID_EVIDENCE.md`. Gates: 5,376 passed;
C-08: 115/117 killed, two message-only survivors.

## Previous slice — IMa done (2026-11-08)

IMa committed Layer-4/5 impact classification, persistence and confirmation.
See `testing/IMA_IMPACT_EVIDENCE.md`. Gates: 5,373 passed; CA4-188 covered.

## Previous slice — S2b-3 done (2026-11-08)

Reaction remove drops the Layer-5 catalog entry while retaining the durable root,
configuration history and prior authority transitions. The same commit appends a
disabled authority transition; the active cycle cancels jobs, invalidates held
targets under `authority_revoked` and schedules the decision's terminal
`available=False` fact. Existing HA catalog reconciliation removes the entity.
Replacement and removal ID sets are computed once in composition staging and
carried to runtime consumers. Advisory and consent-request event types currently
have no live owner, so there are no open requests at this phase. Changed: successor
decoder, Layer-5 staging/preview, governance, active owner, tests, evidence and
this context. Planning HEAD `9063fe4c` clean; avatar kit untouched. No open spec
question. Next: IMa in a fresh session; do not start it here.
Final gates: 5,337 tests; Ruff, mypy (310 files), economy and diff passed.
CA4-180/S5 remains informational (proposal/adoption UI in I9). C-08:
546 selected mutants, 464 killed before triage; a surviving constant-hash
mutant was killed by the added two-removal test. See
`testing/S2B3_REACTION_REMOVAL_EVIDENCE.md`.

## Previous slice — S2b-2 done (2026-11-08)

Reaction `display_name` is accepted in the direct payload, archived as catalog
metadata and shown by the HA entity feed. A `rename` successor edit changes only
the Layer-5 catalog entry: the configuration generation, plan fingerprint and
authority are preserved. Effective names are unique under trim, NFC and casefold;
composed names compare descriptor labels and stable subjects in both shipped
locales. Old archives restage byte-identically. Changed: routine Reaction staging,
successor decoding, entity feed, four test/fixture files, evidence and context.
Full gates: 5,330 tests; Ruff, mypy (310 files), economy and diff passed.
CA4-180/S5 remains informational (proposal/adoption UI). C-08: 360 changed-line
mutants run, 256 killed; survivors triaged and behavioral gaps addressed in
`testing/S2B2_REACTION_RENAME_EVIDENCE.md`. Planning HEAD
`9063fe4c` clean; avatar kit untouched. No open spec question.

## Previous slice — S2b-1 done (2026-11-06)

Commit `d9cdf8e8`: Reaction replacement appends a configuration under the
same root, starts `notification_only`, and cancels predecessor jobs at swap.
Full gates: 5,316 tests, Ruff, mypy, economy and diff check passed. C-08:
384/466 killed; see `testing/S2B1_REACTION_REPLACE_EVIDENCE.md`.

## Previous slice — LSa-1 done (2026-11-05)

Five Layer-0 holders gained reconfiguration for staged swaps; full V3 5,267
passed. See earlier signed commit and slice evidence. LSa-2/3 followed.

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
