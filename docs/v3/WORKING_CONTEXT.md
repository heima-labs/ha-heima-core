# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `560fa250`. Read the map, decisions and code/policy rules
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
- RC-5 (CA4-254): committed system reconciliation hands count-only occurrences to
  Layer 6; governance delivery or audit-only retirement, active Overview holds
  with Apply the change, and one Room preview diff per Room.

## Current slice — ARCH-0, not started (2026-12-24)

ARCH spec approved 2026-12-24 (`docs/v3/ARCH_SPEC.md`, D-ARCH-1..12, plan section "ARCH" before
RC-6). Next: ARCH-0 preflight inventory at HEAD with the independent verifier, then the Codex prompt
(GPT-6 Sol). RC-6 waits for ARCH; its gaps G1–G6 are decided after ARCH. Storage restarts empty
(no backward compatibility, D-ARCH-6).

Spec digest (ARCH): one codec B; record `{layer, objects:[{object_kind, object_id, definition,
assigned}], inputs, assigned}`, objects sorted by `(kind, id)`; L8 §6.2 definition = payload;
`V3_STORAGE_FORMAT` in `PRAGMA user_version`, refusal before the schema transaction; one reader per
layer; no restart behavior change (D-ARCH-9).

## Previous slice — RC-5-FIX (CA4-254), complete (2026-12-24)

Base `aed0aab9`; planning HEAD `560fa250`; explicit GPT-6 Sol Medium.
Tracked tree clean at start. Preserve untracked `audit.json`, `audit_home.json`,
`docs/assets/heima-avatar-kit/`, `frontend/e2e-repro/`, and
`playwright.repro.config.js`. Changed en/it templates and HA renderer, shared
Room-name adapter, contract operation id, callable ingress, descriptor tag and
renderer dispatch, S7 test label and Python tests. Focused suite: 108 passed;
template tests: 25 passed. Full gate: 6,837 passed, two skipped; format/check,
mypy, economy and diff check passed. Node: 388 passed. CA4-254 uncovered exactly
S3, S7, S10, S17. Four compound expressions from base `b04e1963` have
parametrized rows. C-08 exempt: remaining presentation and adapter logic.
Mutmut baseline in `mutants/` failed on the copied panel test's old area-registry
patch before any mutant ran; no stats collected. No e2e per prompt. No open spec
question or new implementation decision. Next: RC-6 in a new session.

Spec digest: L2 §2.11 occurrence: sha256 operation id from composed generation,
nonempty canonical counts `(object_kind, change, room_id)`; held only newly
added holds, released only ended holds; Room counts under its own id. Hand off
after durable commit. L6 §4.2/§9.5: governance/info/admin, committed delivered,
holds_released audit only; casa/effective_at; context `changes` canonical JSON;
history address; message bound 600 bytes with remainder count. L8 §7: active
holds are admin Overview pending items; D-RC5-2 removes hold through preview.

## Previous slice — RC-4-FIX (CA4-254), complete (2026-12-23)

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

## Relevant decisions and limits

- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.

