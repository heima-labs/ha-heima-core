# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `369b3aa5`. Read the map, decisions and code/policy rules once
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

## Current slice — I6g object detail and edit (2026-11-10)

I6e is accepted by `testing/I6E_CLAUDE_VERIFICATION.md` (commit `1ead4670`):
panel-built I4h behavior passed. I6g corrected the saved `lab_casa_physical`
Fusion from `stability.to_false=null` to reference `1` in the isolated 18824
lab. Planning HEAD `369b3aa5` is unchanged; preserve unrelated planning
`CHIAVI`, its community post draft, and the avatar kit.

I6g: inspector displays saved values including `null`; seven I6 forms prefill
from `objects/get` and stage fingerprinted `replace`/`remove`.
Reaction name retains `rename`. Layer-5 guard-profile successor `replace` and
`remove` were added because the backend previously accepted only `add`.
Changed: frontend source/locales/bundle, Node tests, Layer-5 restaging and
successor decode, runtime tests, evidence. Node: 27 passed. Focused Python:
133 passed. Full gates: 5,405 passed, Ruff format/check, mypy (317 files),
economy, diff and CA4-181/188 coverage passed. Lab: Fusion edit applied;
paired Sensor/Fusion removal preview showed three `breaking` impacts and was
not applied; Reaction rename applied and restored. See
`testing/I6G_OBJECT_DETAIL_EVIDENCE.md`. C-08 mutmut triaged 901 selected
mutants; changed-line survivors were killed or removed. No spec question is open.
Next: visually check the I6g forms in the panel; then I6f in a new session.

Spec digest (I6g): Layer 8 §6.1 calls add/change/remove configuration edits;
§6.2 requires full typed payload for `replace`, null for `remove`, exact object
fingerprint for non-add and immediate validation. §6.3–6.4 require preview,
impact review and exact apply/rebase. CA4-188 makes Reaction name-only edits
`rename`. D-I6-4 limits supported kinds to Room, Sensor, Actuator, Fusion,
Person, guard profile and direct routine Reaction. Layer 5 §4.2 keeps learner
configuration read-only. I6g acceptance is in `DEVELOPMENT_PLAN.md` lines
329–340; I6e finding and I4h values are in the verification and live fixtures.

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

The five Layer-0 holders now have `reconfigure` methods for staged composition swaps.
The retry queue retains old loss bindings; state and event buffers keep unchanged
history, horizons and append clocks; continuity keeps process observation, unchanged
trust and every gap boundary, including removed-stream boundaries; the hold manager
keeps live expiry and rejects removing a held channel. Tests cover added, removed
and unchanged entries, including lifetime uniqueness of removed-stream boundary IDs.
LSa-2 calls these methods at the cycle boundary. No other production function changed.
Focused tests: 146 passed. Full V3: 5,267 passed. Ruff format/check, source mypy
(309), economy (683 guards against baseline 688), and diff checks passed.
One mutmut run on the five new methods (no new helpers): 81 generated, 67 killed,
14 message-only survivors, no other survivors.
CA4-185 coverage: S5 uncovered, unrelated to this slice; no scenario with an ID
applies. Planning HEAD `0cf9ac07` stayed clean; unrelated untracked avatar kit
untouched. Claude fix `539f3849`: reconfigured buffers take the newly declared horizon
(D-LS-3). Developer decision (2026-11-05): the `on_active_composition` hook moves from LSa-2
to LSa-3, because a port bound to the old generation raises `InactiveProducerGeneration`;
until LSa-3 the owner is still recreated at each commit (temporary). Next: **LSa-2** (4
points, tested on the owner, not hooked) in a fresh session.

Spec digest (LSa): Layer 0 §4.4 retains a stream-gap boundary until no supported
read can require it; §4.7 activates all layer pointers at the next cycle boundary.
Layer 5 §4.2 cancels predecessor-generation future jobs while unchanged Reaction
jobs persist; Layer 2 §2.5 preserves unchanged producer state in LSb. D-LS-1,
D-LS-2 and D-LS-3 govern the five holder swaps. No CA4 scenario with an ID applies.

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
