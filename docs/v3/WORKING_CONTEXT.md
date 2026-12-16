# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `dbbb8e4e`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-16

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

## Current slice — FIX-NESTED-PREFILL (CA4-244 S22), complete (2026-12-16)

Base `48b602eb` (tag `v3.0.0b1` is `a7c8447a`); planning HEAD `dbbb8e4e`. Home
report: the Studio `ambient_dark` producer flow showed an empty Sensor form.
Cause: `f59e5bf7` draws `_draft.suggestion` title/summary in `_nestedHeading`;
`forms/template_prefill` results have no `key`, so `_suggestionTitle` threw on
every render of a nested template-prefilled form and the screen stayed on the
empty schema form. Fix: draw only an accepted suggestion (`suggestion.key`).
Changed `frontend/src/panel.js`, `frontend/test/ca4-244.test.js`, bundle and
`build-record.json`. The new Node test failed before the fix.

`npm test` 366 passed; `npm run e2e` 6/6; `v3_gates.sh CA4-244` all blocking
gates passed, pytest 6,655 passed, 2 skipped. Untracked lab repro (not
committed): `playwright.repro.config.js`, `frontend/e2e-repro/` (template lux
Sensor in Kitchen); after the fix it reaches the Fusion step with no console error.
Deployed to prod 2026-12-16 12:18Z (backup `heima_v3_backups/20261216T121759Z-b44fec9e`).

Pending, developer-approved 2026-12-16 (spec basis planning `dbbb8e4e`):
1. FIX-HYST-SELF: the panel's producer Fusion (`_startFusionProducer`) has one
   input; L2 §5.3 requires a second input, its own output with
   `previous_cycle=True` (CA4-156), kept in sync with `produces`. Staging must
   reject a missing self-reference as a StagingError; today
   `numeric_formula_binding.py:109` raises ValueError and validate_edit returns
   `unknown_error` (panel: "Validation is unavailable"). This affects ambient_dark
   and hazard hysteresis.
2. FIX-DISCARD: `_discardChangeGroup` returns silently when any validate_edit call
   fails (panel.js ~509), and the changes page never shows `validation_unavailable`.
   Fix: on failure, discard by group membership (keep shared keys) and show the notice.
3. FIX-ADV (L8 §6.6 Advanced fields): in a template-prefilled form, a field whose
   template-derived value is null and that is not a required decision goes to
   Advanced (lux Sensor `physical_evidence_admission`). Plan: `isAdvanced`
   in `_renderSchemaFields` treats a baseline key present with null value as
   prefilled when `!field.required_decision`.
4. New CA4 (planning, next free id after CA4-252), approved convention: nested
   Fusion from a ProducerRequirement with fusion and no fixed fact_type, token =
   capability (`ambient_dark`). Room: `fusion_id` `<room_id>_<token>`, produces
   `room_signal.<token>.<fusion_id>`; casa: `outdoor_<token>`,
   `external.<token>.<fusion_id>`; Zone: `<zone_id>_<token>`,
   `zone_signal.<token>.<fusion_id>` (new namespace); suffix `_2`, `_3`.
   `fusion_id` sits in Advanced; produces stays a required decision, prefilled and
   confirmed by Add (CA4-241). Precedent: L2 §3.4 slot prefill (CA4-208).
Untracked lab repro: `playwright.repro.config.js`, `frontend/e2e-repro/`
(Kitchen template lux Sensor; run with `REPRO_OUT=<dir> npx playwright test -c
playwright.repro.config.js`). Prod Discard case not reproduced in the lab.
Next: new session; CA4 spec first (v3-ca4-issue), then fixes 1-3 + CA4 impl.

Spec digest: planning `dbbb8e4e`. Layer 8 §5.6 V3 (CA4-244 S21–S22): a nested
form opened from an accepted suggestion shows that suggestion's title and summary
by effective name. A template prefill is not an accepted suggestion. CA4-209: an
`ambient_dark` binding creates the lux Sensor and a `below` hysteresis Fusion with
empty mandatory thresholds.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.

