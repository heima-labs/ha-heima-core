# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `864d558f`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-11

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
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of I8 N1.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — GOAL-STEPS (CA4-244), complete (2026-12-11)

Base `30738d2d`, planning `864d558f`. User superseded the queued UI-2c slice.
Changed `frontend/src/{panel,forms}.js`, en/it locales, Node tests, E2 selector,
descriptor and routine staging, Python descriptor test, panel bundle/build
record and CA4 reconciliation. `npm test`: 237 passed; `npm run build`: pass;
`npm run e2e`: 6/6; `bash scripts/v3_gates.sh CA4-244`: 6,410 passed,
two skipped, Ruff, mypy, economy and diff check passed. The informational
coverage checker sees S10's Python mark; S1–S9/S11 are Node-only. No open spec
question or approved implementation decision. Next: start UI-2c in a new
session with `v3-slice-start`; do not combine it with this slice.

Spec digest: L8 §5.6 V3: steps are needs plus Review; counter includes met
needs. Channel step name is unique translated `channel_kind` labels from
`member_channel_pairs` for its intent, joined by locale disjunction. A choice
is one Actuator channel pair, active or pending add, labeled by effective name.
One choice binds an empty member immediately; several choices require "Use this";
set members never rebind. No choice keeps suggestions and HA-entity creation.
Binding edits the Reaction draft only (§6.4). L8 §6.1: group split appears
with at least two bound members; single-member timing paths split automatically
with notice, otherwise together/each choice defaults to each. L8 §13:
descriptor projects `single_member_timing_paths`. L8 §5.6 V2: heading names
Room. L2 §2.7: Room, Sensor and Actuator effective name uses HA area/entity
current name before id. Review: `reviews/CA4-244.md` S1–S11. No open spec gap.

## Previous slice — UI-2b (CA4-243 V1 and review findings), complete (2026-12-11)

Commit `4bcabe41`, base `c7228f2e`, planning `fb220de0`. Native panel controls
became HA button, input, select, checkbox, expansion panel and card (only the
top section tab button stays native). Need steps are named; skipped-member
goal binding fixed; guard profiles moved to a third System page. `npm test`
224 passed; build passed; full `v3_gates.sh CA4-243` 6,410 passed, 2 skipped;
`npm run e2e` 6/6 (run by Claude outside the sandbox). C-08 exempt: panel
presentation. Pushed and deployed to prod 2026-12-11 09:58Z with no errors.
Debt carried to UI-2c: `_syncHaControls`.

## Previous slice — FIX-CYCLE-START, complete (2026-12-11)

Base `5c7fc9c5`, planning `fb220de0`. Preserve unrelated untracked
`audit.json`, `audit_home.json`, and `docs/assets/heima-avatar-kit/`.
The preceding FIX-GOAL-FLOW context was stale: its listed files were committed
at base; Git has no tracked changes from that slice.

A requested ordinary cycle while HA is not running keeps `_pending`, listens
once for `EVENT_HOMEASSISTANT_STARTED`, then drains when running. Deadlines
still run independently; close removes the listener. The runtime invariant
guard and real-failure `_blocked` path are unchanged. Changed files:
`adapters/ha/active_cycle.py`, `tests/v3/adapters/ha/test_active_cycle.py`,
and this handoff. No public HA or persisted contract changed.

Regression failed on base because `_pending` was cleared. The start and close
cases pass; the close case also verifies deadline execution while waiting.
Active-cycle tests: 105 passed. Full `bash scripts/v3_gates.sh`: 6,408 passed,
2 skipped; Ruff format/check, mypy, economy, diff and compound checks passed.
Compound decisions on changed lines: 0. C-08 exempt: HA cycle scheduling, no
persistence-integrity, safety or authority change. `npm run e2e` not run (no
panel flow); Claude runs it after the commit. Next: Claude runs e2e against
the committed fix; the next slice starts in a new chat.

Spec digest: L0 §4.6 Progressive re-seed: a new complete HA intake establishes
a `CycleInputBarrier` with valid source health; an unavailable device does not
delay intake. The spec does not require the engine to block before HA start.
No open spec question or new approved implementation decision.

## Previous slice — PANEL-HEALTH (CA4-240, CA4-241), complete (2026-12-10)

Base `7e287ac0`, planning `89692bf2`. Goal Locations and System Health were
fixed in `3520d724`; full gate: 6,405 passed, 2 skipped. The E2E contract and
Playwright dependency followed in `d14b378b` and `c794dcc7`.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.

