# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `a55be2fb`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-03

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
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of I8 N1.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — ONB-3-fix, complete (2026-12-03)

Base `d4fa1475`; planning `a55be2fb`. Changed `panel.js`, `onb3.test.js`,
bundle and build record. Room/no-room "Dismiss all" is inside Other devices
and targets only non-dismissed other keys; device groups have none. Skip
derives the next step from configured objects. Staged need cards are disabled.
Focused Node: 11 passed; `npm test`: 178 passed; `npm run build`: passed.
Full gate: 6,115 passed, one skipped; Ruff, mypy (345 files), economy and
diff check passed. CA4 coverage informational; Node scenarios not counted.
Mutmut inapplicable under C-08: no production Python lines. No open spec
question. Unrelated untracked audit and avatar assets untouched. Next:
review ONB-3-fix in a new session with `v3-slice-start`; no deployment.
Spec digest: L8 §6.5 Room group's closed Other list owns "Dismiss all";
each listed suggestion keeps its own key. L8 §11 Skip lasts one visit and
progress follows configured objects. Staged need offers stay visible but
cannot be accepted again. Device cross-listing keeps the same key.

## Previous slice — I8 P-RESTART-FIX-2, complete (2026-12-02)

Base `f18bcc32`; planning `04f751d1`. Deleted the redundant bootstrap test,
restored the Layer-6-only name and empty-recipient assertion. Moved five
successor builders to `tests/v3/support/successor_builders.py` and updated
five importers. CA4-187 checks each orphan terminal, latest state and source,
then confirms no second-restart fact. No production change.
Spec digest: CODE_RULES C-04 keeps shared test builders in `tests/v3/support/`
with public names. L0 §4.7 terminates each available unclaimed latest state
once, preserving its FactSource. `read_latest_state_headers` orders by `when`.
Focused bootstrap tests: 3 passed. Focused CA4-187 test: 1 passed normally
and 1 passed with a temporary 200 ms delay after the first `owner.run_once()`;
`expected_orphans` had size 1 without the delay and size 3 with it (room
`occupancy`, `occupancy.physical`, motion evidence; review re-run at `47603999`,
correcting the commit message). Temporary code removed.
Full gate: 6,045 passed, one skipped; Ruff format/check, mypy, economy,
diff check and CA4-187 coverage passed. Mutmut does not apply under C-08.
No open spec question. Next: start the next approved slice in a new session.

## Previous slice — I8 N1 lab acceptance, complete (2026-12-02)

Planning HEAD `edbaa17d`; implementation `9721b3b8` (production code equal to
`011bb1ab`). Isolated HA lab (port 18823), fresh database through
`lab_session`, first start with the `i3_prepare_composition` change set. No
deployment to production. Results:
- No manifest: one `persistent_notification`, id
  `heima:system.health:4f53cda18c2baa0c0354bb5f9a3ecbe5`, core text plus the
  `/heima/system/health` link, no title; one delivery from memory in the log.
- First-start apply: `restored` replaced it (same id, new `created_at`, 20 ms
  after detection); no second delivery from memory, so it followed the commit.
- After restart: `cycle_facts_v1` holds `error_opened` (ordinal 1) then
  `restored` (ordinal 2) in cycle 1; both outbox records are `delivered` with
  the correct `notification_key`; no new occurrence or fallback; no Heima
  exception.
- Not exercised live: restart redelivery of a `ready` record (CA4-224/S10),
  covered by unit tests only. Host-side SQLite reads while HA ran returned no
  rows (WAL across the Docker Desktop mount, not verified); the post-restart
  read is the evidence.
Next: I8 N2 (L6 generation and recipients) in a new session with
`v3-slice-start`. N1 carry-over is listed in `DEVELOPMENT_PLAN.md` § I8.

## Previous slice — I8 N1-FIX2 ready-commit race test, complete (2026-12-02)

Planning HEAD `edbaa17d`; implementation base `6c03eebc`. Production
logic is unchanged; no deployment. Spec digest: L0 §4.5 / CA4-224:
when the pair batch fails, Layer 6 may deliver once from memory; a later
batch inserts `ready`, and an accepted delivery transitions it to
`delivered`. An exact retry returns the existing transition record.
L6 §4.3 / CA4-226: the context carries operation id, transition sequence,
phase, canonical causes JSON, and detected time as fact `when`.

Added the ordering-B test in `test_system_health_notifications.py`: commit
`ready` and run `after_batch_committed` while the memory fallback is paused,
then require one fallback call, `delivered`, and one delivered record. Shared
`PausingServices` moved to module scope. Focused pair: 2 passed. Full gate:
6,007 passed, one skipped; Ruff format/check, mypy (343 files), economy and
diff check passed. Spec coverage informational: CA4-224 S1/S7, CA4-225
S2–S5, CA4-226 S3–S6 uncovered. C-08 focused mutmut killed both named
mutants; function counts and survivors are in `testing/i8_n1_mutmut.md`.
Open spec questions: none.

## Previous slice — FIX-REEDIT-1 staged add schema form, complete (2026-11-28)

Planning HEAD `e450c71a`; implementation base `36b58b1d`. Unrelated
untracked files remain untouched. Spec digest: Layer 8 §6.6 and §16
"Form presentation (CA4-198)" require forms from `forms/schema`; a closed
vocabulary is a choice, never free text. A staged non-Reaction add reopens
with its schema; a missing kind's schema is fetched and cached alongside
loaded kinds. Reaction stays without a schema. The confirmed suggestion
context is not restored. No spec question.

Changed: `panel.js`, `schema-renderer.test.js`, the two generated panel
files, and this handoff. All three Node regressions failed on the base for
the expected omissions, then the focused file passed (40). `npm test`:
130 passed; build passed. Full gate: 5,964 passed, one skipped; Ruff
format/check, mypy (336 files), economy and diff check passed. Spec
coverage did not run (no CA4 id). Mutmut did not apply (panel
presentation, C-08). Open spec questions: none. Next: start the next
approved slice in a new session with `v3-slice-start`. No deployment.

## Previous slice — CA4-221 environmental suggested Room and outdoor label, complete (2026-11-27)

Planning HEAD `e450c71a`; implementation base `52b5ae32`. Unrelated
untracked files remain untouched. Spec digest: L2 §3.4 suggests the Room linked
to the entity HA area or its device area for environmental candidates; no
linked Room leaves Location unset, and `casa` is never suggested. The Room
prefill derives `<room_id>_<slot>` and `room_signal.<slot>.<sensor_id>` while
`/where` remains required. L8 §6.6 labels `casa` as `scope.casa.outdoor` with
help only in environmental Sensor `/where` variants, including producer steps;
the consumer subject overrides a producer's suggested Room. No spec question.
Changed: `configuration_suggestions.py`, `panel.js`, both locale JSON files,
Python and Node tests, and the committed `npm run build` outputs
`heima-panel-v3.js` and `build-record.json`. The developer confirmed those
generated files are in scope. Regression tests failed on the base for the
expected Room-prefill reason, then focused Python tests passed (6) and focused
Node tests passed (36). Full gate: 5,964 passed, one skipped; Ruff format/check,
mypy (336 files), economy and diff check passed. Spec coverage informational:
S2, S7 and S8 are Node tests and not read by the checker. `npm test`: 126
passed; build passed. Mutmut did not apply (prefill wiring and presentation,
C-08). Open spec questions: none. Next: start the next approved slice in a new
session with `v3-slice-start`. No deployment.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
