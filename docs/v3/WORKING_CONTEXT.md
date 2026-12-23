# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `8c3f6710`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-23

- Branch `feat/v3-implementation`. V3 is a clean implementation worktree,
  separate from V2 runtime and the planning specification worktree.
- I1–I6 and post-I7 D1 slices are recorded in their focused commits and evidence
  records under `testing/`. Do not infer V3 behavior from V2 or historical drafts.
- Earlier SUG, PRQ, GSW, I8 and ONB slices are in focused commits and evidence
  records; their completed behavior remains in the V3 package.
- DIAG-3b1a: live Layer 0 owner read ports and six diagnostics sections are
  implemented; no new recorded telemetry beyond hold operation id and queue budget.
- FIX-HOLD-AUDIT: failed lifecycle construction or claim admission keeps the
  cycle running and the hold effective, with a producer blocker and stream gap.
- DIAG-3b1b: the live sections now include discard, clock-gap/re-arm and
  observer delivery telemetry, plus exact last-transition hold discard status.
- FIX-CYCLE-CONTINUE-1: pending seed keys stay reserved across backlog cycles;
  one backlog dispatch path serves ordinary and overflow cycles.
- FIX-GOALS-EMPTY: empty successor goal queries use the active Room after a
  stale-base check; direct-read websocket fields have required HA schemas.
- FIX-HISTORY-MAINT HM-2a: active cycles seal queue batches and signal one writer
  coordinator. HM-2a-fix makes settlement effects atomic under `_write_lock`,
  removes the admitted-step set, and fails authority closed after reload errors.
  HM-2a-fix-2 closes an interruption once per flush and preserves fail-closed
  authority across cancelled post-commit reloads and retries.
- FIX-HISTORY-MAINT HM-2b: one off-cycle retention job and alternating writer
  turns run time, count and watermark steps; footprint measurement is separate.
- FIX-HISTORY-MAINT HM-2b-fix: closed cycles cannot rearm retention; watermark
  crossing stays above until a false due report or zero-byte measurement.
- FIX-HISTORY-MAINT HM-3: indexed metadata discard and runtime maintenance
  share one `AtJob` and writer coordinator; CA4-235 S1–S8 are covered.
- DIAG-3b2: durable outbox, continuity and queue-loss sections read one SQLite
  snapshot with live hold-audit and unseeded-baseline state; CA4-232/233 pass.
- FIX-DIAG-3b2-1: continuity keeps durable values without an active cycle,
  live baseline loss supplies the unseeded start, and all six durable-read
  cursors close. No schema or other public contract changed.
- DIAG-4: administrator System offers a 24 h / 7 d diagnostics download,
  independent of Info. The panel saves compact builder JSON and retries query
  failures; the backend contract is unchanged.
- FIX-L0-DIAG-EMIT (CA4-236): closed `DegradationCode` set published from owner
  state; `clock_regression` producer diagnostic; per-kind write-outcome records
  in `PersistenceHealth`, shown in the continuity and outbox sections.
- FIX-PANEL-HOME (CA4-238): Zone/Opening edits, interior-only floor Zone suggestions,
  display-name labels, retryable goal errors and untranslated choice fallback.
- RH (CA4-237): one process-scoped resource snapshot producer drives the live
  retry-queue budget, `probe_stale` and the `runtime_health` diagnostics section.
- GOAL-STEPS (CA4-244): goal channel steps use descriptor channel kinds and
  Actuator pair choices, bind one choice in the draft, count Review, and offer
  the specified group split. Descriptor projection and staging share the
  single-member timing-path field. Room heading, effective names and pending
  needs loading are covered. Node 237 passed; e2e 6/6; V3 gate 6,410 passed,
  two skipped, all blocking checks passed. C-08 mutmut exempt: the staging
  change moves the unchanged one-member rule into descriptor metadata.
- GOAL-STEPS-FIX restores multi-channel choice suffixes and keeps Review visible
  during goal needs reloads. Node 240 passed; e2e 6/6; V3 gate 6,410 passed, two skipped.
- GOAL-STEPS-MULTI: same-intent needs form one step; checked pairs edit bundle
  members, binding advances, Back preserves edits, and nested suggestion forms
  show effective names and return to the next step. CA4-244 S16–S23 have Node
  tests; Node 251 passed, e2e 6/6; V3 gate 6,410 passed, two skipped.
- NAV-1: guard profiles move to Automations, object and group views occupy the
  main page, goal drafts carry Room/step addresses, and Actuators report current
  Reaction users. No persisted schema or runtime authority change.
- NAV-2: full-page Goal steps, one nested stack, and an in-memory open draft
  that survives Exit and navigation; validator-based discard keeps shared edits.
  Panel only; no Home Assistant or persisted contract changed.
- NAV-3: Reaction edit validation returns member-derived required and permitted
  guard capabilities; Conditions applies compatible place profiles, edits required
  and optional bindings, and stages revalidation of shared users. No stored or
  runtime authority contract changed.
- NAV-3-FIX: goal and other-automation drafts prefill a collision-safe Reaction
  id and validate at once; unrelated Reaction errors retain capability results.
  Conditions stages invalid shared-user revalidations for preview and names users
  before a change. No persisted schema or runtime authority change.
- NAV-3-FIX2: Reaction validation recovers capabilities after unrelated failing
  edits using the same removal rule as preview; original errors remain.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of I8 N1.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.
- GC-1a: optional `quiet_hours.v1` routine action guard, boolean casa producer,
  Sensor template, and panel producer flow.
- GC-1b1: optional wind/precipitation reading and hazard guards, hazard producer
  registration, privacy rejection and panel source templates; see Current slice.
- GC-1b2: casa `security.alarm_mode` Sensor rules, Layer-3 exclusion and fixed
  `opening_security` guard across staging, admission, impacts and panel.
- GC-1b2-FIX: `ActionGuard` inputs drive admission and continuation signatures;
  alarm changes re-evaluate an open veto. Full gate: 6,582 passed, two skipped.
- GC-1c: `weather.wind_speed` attribute row, declared-unit prefill and panel
  purpose template feed casa wind reading and hazard qualification.
- AV-1: the house avatar no longer selects casa activity states; CA4-249
  S1–S5 passed, full gate 6,601 passed and two skipped. Commit `d20d090a`.
- FIX-GOAL-3: CA4-252 generated-producer goal steps select several occupancy
  Sensors, name matching active/pending Sensors and add more after completion.
  Nested batch edits belong to the goal group; Node S1–S6 passed. FIX-GOAL-3-E2E
  updates E2 to select Movement Backyard through the batch form.
- FIX-ADV (`57c1f20c`): optional fields with a null own baseline key are
  prefilled for Advanced placement; required decisions stay outside Advanced.
- CA4-253-PANEL (`06b576fa`): nested Fusion `fusion_id`/`produces` prefill by
  L2 §3.4; Location re-derivation keeps admin edits; `fusion_id` in Advanced.
- GP-1 (CA4-259): two descriptor goal presets, per-preset resolved `goals/list`
  drafts and guard bindings, and panel flow from the core draft. The
  confirmation cards and derived candidates remain later slices.
- RC-2 (CA4-254): the HA adapter owns a live inventory snapshot and serialized
  system reconciliation after HA startup; derived Room and hold changes commit
  under the system actor. D-RC2-1/2 failure and operation-id rules are active.
- RC-2-FIX (CA4-254): HA bus and person callbacks run on the event loop; state
  events use an entity index; unexpected commit errors leave pending work intact.
- RC-2-FIX2 (CA4-254): derived-Room occupancy and automation entity names read
  the live HA area through `async_get_area`; E1 opens Advanced before Room fields.
- RC-4 (CA4-254): stored exclusions suppress derived Rooms across reconciliation
  and restart; administrator add/remove and panel Remove/Restore use ordinary preview.

## Current slice — RC-4-FIX (CA4-254), complete (2026-12-23)

Base `9c86f53d`; planning HEAD `d8572e35`; explicit GPT-6 Sol Medium.
F1 regression first failed on the base behavior: `ha_area:casa` exclusion was
accepted while held Room addition `casa_2` remained. Changed Room staging,
successor decoder, test support and runtime tests: shared pure Room id assignment
now serves staging and hold matching; F2 MC/DC and typed-error rows added;
F3 marker removed. Focused 18 passed. Full V3 gate: 6,795 passed, 2 skipped;
Ruff format/check, mypy, economy and diff check passed. C-08 exempt as directed;
no mutmut, npm or e2e. No spec question or new decision. Preserve unrelated
untracked files. Next: RC-5 in a new session.

Spec digest: L2 §2.6: new Room id takes area id, suffix `_2`, `_3`, ...
when taken or reserved `outside`/`casa`; active key retains its id.
D-RC3-5: hold id is `<object_kind>:<object_id>`, held addition has no Room.
D-RC4-4: exclusion add for a held key needs hold remove in the same change
set, else `conflict` at `/object_id`. C-09 (a): parametrized MC/DC pairs for
compound persistence decisions, with one `MC/DC:` commit line.

## Previous slice — RC-4 (CA4-254), complete (2026-12-23)

Base `2e66252b`; planning HEAD `d8572e35`; explicit GPT-6 Sol Medium.
Changed Layer-2 derivation/storage/decoder, successor staging, object queries,
panel Remove/Show dismissed/Restore, locales, bundle and focused tests. No
open spec question. The stored schema adds optional `derivation_exclusions`;
older archives decode as empty. Full V3 gate: 6,777 passed, 2 skipped; Node:
387 passed. C-08: archive decoder and reader scoped run; seven actionable
survivors killed on one targeted rerun. Successor function exceeds 300 mutants;
typed staging errors used scenario tests. Mutmut stats removal was rejected by
automatic approval review; the run completed using existing stats metadata.
E2E not run by explicit developer instruction. Preserve unrelated untracked
files. Next: RC-5 in a new session.

Spec digest: L2 §2.11: stored `DerivationExclusion(key)` suppresses an object
across re-derivation/restart; answers persist. System never changes exclusions
(D-RC4-2). L8 §6.2: add/remove use ordinary preview; derived Room add/remove
conflict; exclusion payload is `{key:{source,source_id}}`, id is
`<source>:<source_id>` (D-RC4-1). A held Room exclusion needs hold remove in the
same change set (D-RC4-4). L8 §6.5: Show dismissed lists exclusions; restore
removes one. L8 §13: objects/list/get expose fingerprint and editable fields.
L2 §2.7: live area name, else id. §7 restore deferred (D-RC4-3).

## Previous slice — RC-1b (CA4-254/255), complete (2026-12-22)

Base `9ff89884`; planning HEAD `d8572e35`. GPT-6 Luna High was the explicit
launcher choice. Removed HA-area Room suggestions, the panel Room starter/add
choice and first-start Rooms step. A shared Room derivation-key function now
feeds Room answer storage and `objects/get`; `objects/list` and non-Room gets
remain without the key. HA-area dismissal keys are retained for derived Rooms.
Changed runtime, websocket, panel, locale, test fixture and focused test files.
CA4-241/S5 is superseded by CA4-255; floorless Rooms remain out of floor
suggestions until CA4-258. No open spec question.

Focused Python: 114 passed. Node: 384 passed. V3 gate
`bash scripts/v3_gates.sh CA4-254 CA4-255 CA4-241`: 6,731 passed, 2 skipped;
Ruff format/check, mypy, economy and diff check passed. Coverage is informational;
compound-decision output is INFO. Mutmut exempt under C-08 (suggestions,
presentation and panel adapter wiring). E2E not run per the slice scope. Preserve
untracked `audit.json`, `audit_home.json`, `docs/assets/heima-avatar-kit/`,
`frontend/e2e-repro/` and `playwright.repro.config.js`. Bootstrap also found
planning-only untracked `CHIAVI` and `docs/community_homeassistant_v3_post_2026-11-10.md`;
these remain untouched. Next: start RC-2 in a fresh session.

Spec digest: L8 §6.5 Accepting, lines 836–838: Rooms and Persons are HA-derived,
never suggested. L8 §6.5 SuggestionKey, lines 793–795: `ha_area` remains a
SuggestionSource for dismissal of derived Room cards. L2 §2.6 intro/Validation,
lines 337–338, 385–387: administrator Room add/remove is conflict. L8 §6.2,
lines 627–629: `objects/get` for a derived object includes `derivation_key`.
L2 §2.11, lines 922–925, and §2.6, lines 351–352: Room key is
`DerivationKey("ha_area", room.ha_area_id)`. Room editable fields and Remove
action stay unchanged. `floor=None` remains omitted from floor suggestions until
CA4-258. CA4-241/S5 (Room suggestion with floor) is superseded by CA4-255.


## Previous slice — RC-1a-FIX, complete (2026-12-21)

RC-1a-FIX preserved Room answers and invalidated Reactions on system commits;
full gate 6,699 passed, 2 skipped. Untracked:
`audit*.json`, `docs/assets/heima-avatar-kit/`, `frontend/e2e-repro/`,
`playwright.repro.config.js`.

## Relevant decisions and limits

- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.

