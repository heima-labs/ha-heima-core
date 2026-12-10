# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `fb220de0`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-10

- Branch `feat/v3-implementation`. V3 is a clean implementation worktree,
  separate from V2 runtime and the planning specification worktree.
- I1–I6 and post-I7 D1 slices are recorded in their focused commits and evidence
  records under `testing/`. Do not infer V3 behavior from V2 or historical drafts.
- SUG-1: HA snapshot and on-demand Room/Zone/Person suggestions. SUG-2:
  Layer-2 discovery, Actuator and device-sibling prefill with one entity
  suggestion and deterministic ids. SUG-3: HA Store dismissal, restoration and
  stale-key reconciliation. FIX-ENV-1 full gate: 5,956 passed, one skip.
- PRQ-1: the guard binding schema has capability variants and an `ambient_dark`
  producer requirement; the panel matches nested capability pointers. The
  producer requirement suggestion key is registered, with no on-demand card yet.
- PRQ-2: the panel filters pending producer adds and stages the Sensor/Fusion
  creation flow for `ambient_dark`, then resumes the consumer draft. The
  ambient binding version and schema serializer each have one public source.
- PRQ-3: a guard consumer's `unknown_reference` staging error presents a
  `producer_requirement` card at the field; acceptance uses the creation flow,
  and dismissal rejects this source.
- GSW-1: group entities and `review_required` rows yield no entity suggestion;
  the Actuator form states live group/member overlap with active or pending
  Actuators. The switch and group purpose templates remain available.
- FIX-REF-1 (`36b58b1d`): simple reference choices retain null
  `choice_values`, so Actuator Location selection updates the form.
- FIX-UNIT-1: HA `unit_of_measurement` str subclasses become plain strings at
  the snapshot and read adapters. Regression tests failed before the fix and
  passed after it; full gate: 5,958 passed, one skipped.
- I8 N1 (`4c59c3c2`, fixes `6c03eebc`, `011bb1ab`): `system.health` reaches
  administrators through the outbox and the fallback `persistent_notification`;
  lab acceptance passed on 2026-12-02 (see previous slice).
- I8 N2: recipient-only Layer-6 generation, change-set edits, HA notify choices,
  object API and admin Notifications panel. CA4-227 staging/restart rules pass;
  isolated HA lab add passed.
- I8 P-RESTART: committed Person sources survive HA drift; bootstrap warns.
  Legacy archives migrate or invalidate an absent Person on code upgrade.
- I8 P-RESTART-FIX: removed the unreachable source guard, shared first-start
  builders, separated the empty Layer-6 archive case, and made CA4-187 orphan
  restart assertions independent of elapsed time.
- I8 P-RESTART-FIX-2: shared successor builders, removed the redundant bootstrap
  test, and checked every expected CA4-187 orphan terminal on restart.
- I8 N4b: failed notify calls retry at 30 s, 2 min and 10 min; fallback
  follows the last retry, and failed fallback retries every 30 min. Per-attempt
  recipients and reached ids, persisted-order retirement, memory commit and HA
  stop cancellation are implemented. Evidence: `testing/I8_N4B_MUTATION_LIMITS.md`.
- ONB-1: CA4-229 backend goal needs, `goals/list` and suggestion Room groups;
  S2, S14 and S18 covered. Evidence: `testing/ONB1_MUTATION_EVIDENCE.md`.
- ONB-1a: CA4-230 pending Reaction fields are read without query errors;
  candidate-composition remove and replace behavior is covered by S4–S6.
  Evidence: `testing/ONB1A_MUTATION_EVIDENCE.md`.
- ONB-2a: Reaction descriptors expose table-derived member channel pairs; the
  panel offers subject/intent-filtered Actuator channels and creation flows
  for member Actuators and trigger evidence Sensors. CA4-231 S1–S7 and
  CA4-229 S3/S4/S8 have Python or Node tests; lab rendering remains pending.
- ONB-2a-fix: device return is bound to the draft opened by the flow; offers
  read the current Reaction, unrelated navigation and drafts clear the flow,
  member show-all uses every paired picker, and need text waits for the current
  reply. Node regressions cover the confirmed defects.
- ONB-2b: Sensor Room groups offer environmental and evidence multiple selection;
  producer choices use pending remove/replace composition; generated-producer
  needs are bound to the Reaction draft id and Room. Node regressions cover all.
- ONB-2b-fix: evidence batch kind is editable; ids follow each row's kind and
  Room, missing decisions and staging errors render by row and field, and
  admission/vacancy choices come from the Sensor schema.
- ONB-3: goals are the second setup step, with per-visit Skip; Room goals open
  Reaction drafts and their device needs. Device suggestions group by Room,
  retain registered-device cross-listing and batch rules, and dismiss by key.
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
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of I8 N1.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — UI-1 (CA4-242 D1–D5; CA4-243 V2), awaiting e2e

Base `7dbe2f0c`, planning `fb220de0`. UI presentation edits are uncommitted in
`frontend/src/{panel,forms}.js`, en/it locales, built bundle, `frontend/e2e/panel.spec.js`,
`frontend/test/{schema-renderer,ui1}.test.js`, `scripts/e2e/start.js`, this file
and CA4 reconciliation.
Reaction engine fields now render in Advanced, Room Location has a summary and
change control, HA pickers have accessible names, nested device return has a
message, save buttons name the staged action, and untouched field errors are
hidden. The amended S4 heading names its actual consumer, including a standalone
Guard Profile; Room appears only for a Room subject. Back and Add labels follow
the consumer kind. E2/E3 `test.fixme` markers were removed. No backend or public HA
contract changed. Preserve unrelated untracked `audit.json`, `audit_home.json`
and `docs/assets/heima-avatar-kit/`. No new approved implementation decision.

The CA4-242 S4 question was resolved in planning `fb220de0`. Claude's latest
outside-sandbox `npm run e2e`: E1, E3 untouched Administrator, E4 and E5
passed. E2 stopped at a hold-duration locator: the snapshot shows a visible
group with a “Seconds” spinbutton, which the test now addresses. E3 recipient
showed a form-level `required` after E2 failed, leaving Person and Guard Profile
edits unapplied. The trace has no `validate_edit` response. Backend missing or
unknown Person errors use `/ha_person_id`; do not infer E3's cause from its
message. Claude's role-button picker locators are preserved. No Heima code
changed in this continuation. Rerun E2 then inspect E3; do not start UI-2.

`npm test`: 204 passed; `npm run build`: passed. `bash scripts/v3_gates.sh
CA4-242 CA4-243`: 6,405 passed, 2 skipped; Ruff format/check, mypy, economy,
diff and compound-decision checks passed. JS syntax and `git diff --check`
passed. Spec coverage was informational:
CA4-242 S1–S8 and CA4-243 S1–S7 lack pytest marks (UI tests are Node/e2e).
C-08 mutmut exempt (panel presentation). `npm run e2e` was not rerun after the
latest test edits in this sandbox. No commit per UI-1 instruction. Next: Claude reruns
`npm run e2e` outside the sandbox, resolves any remaining UI-1 failures, then
commits with DCO sign-off.

Spec digest: L8 §6.6 Advanced: defaults/prefills outside required decisions stay
closed; errors open the section. CA4-242 §6.6 S1–S8, amended `fb220de0`:
nested heading/Back/Add name the actual consumer; Room only for Room subject;
staged button labels and error timing. CA4-243 §5.6 S1/S2/S4/S6: house words,
engine fields in Advanced, named HA pickers and action descriptor labels.

## Previous slice — PANEL-HEALTH (CA4-240, CA4-241), complete (2026-12-10)

Base `7e287ac0`, planning `89692bf2`. Goal Locations and System Health were
fixed in `3520d724`; full gate: 6,405 passed, 2 skipped. The E2E contract and
Playwright dependency followed in `d14b378b` and `c794dcc7`.

## Previous slice — GOAL-3 (CA4-239 D3 amended; F2), complete (2026-12-10)

Base `30b85269`, planning `b41f629b`. Goals expose guard defaults and new Room
profiles copy them; generic preview dependency suppression. Full gate: 6,391
passed, two skipped; Ruff, mypy, economy and diff passed. Node: 195 passed;
build passed. C-08 exempt; C-09(a) covered. S10 passed on clean HA.

## Previous slice — FIX-GOALS-EMPTY, complete (2026-12-10)

Base `1e61e802`, planning `b16465b3`. Changed five HA websocket adapters,
their tests, one runtime test double and this handoff. The empty-edit goal
regression failed on base with `invalid_format`; 14 command schema cases failed
on base. Full gates: 6,370 passed, two skipped; Ruff, mypy, economy, diff and
compound decisions passed. Node: 190 passed. C-08 mutmut exempt: admin query
and schema registration, with no persistence, safety or authority logic. No
open spec question or unresolved decision. Planning moved from `62b2a9f7` by a
repository-link-only commit. Preserve unrelated untracked `audit.json`,
`audit_home.json` and `docs/assets/heima-avatar-kit/`. Next: clean-HA acceptance
of the goals query and missing-field responses; deployment needs separate
authorization.

Spec digest: L8 §13 Goals (CA4-229): `goals/list` takes `room_id` and optional
`change_set`, and reads active generation plus pending edits. Empty edits use
active generation; a supplied stale base still conflicts (developer decision
for this slice). L8 §6.4 and §13: apply requires `change_set`,
`impact_fingerprint`, `operation_id`; fingerprint may be null. HA websocket
schema requires keys directly indexed by handlers; optional reads stay optional.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.

- E2E-1/E2 (2026-12-10, Claude): the `ha_person_id` picker (`ha-generic-picker`, `frontend/src/panel.js` `_renderSchemaScalar` HA-picker branch) has no accessible name, so `getByLabel('HA person ID')` finds nothing (Layer 8 §5.3 accessibility). E2 and E3 are `test.fixme` until the GOAL-FLOW slice (CA4-242) gives every HA picker the field label as its accessible name.

- UI-1/E2 (2026-12-10, Claude, e2e screenshot): after "Add to the automation" on the goal's light
  card, the Reaction returns with "<sensor> added" but the bundle member's Actuator channel select is
  empty. `_finishDeviceFlow` fills `actuator_id`/`controlled_channel` only when `flow.path` is set; a
  goal need card starts the flow with `path: null` (`_chooseGoalNeedSuggestion`). E2 is fixme.
- UI-1/E3: New Recipient with every field filled and HA person "Admin" shows a form-level
  "This value is required." with no field. Cause not yet established (needs the `validate_edit`
  response). E3 is fixme.
- Next: FIX-GOAL-FLOW (both defects, e2e E2/E3 back on), then FIX-CYCLE-START.

