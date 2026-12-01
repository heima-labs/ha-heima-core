# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `edbaa17d`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-01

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
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of I8 N1.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — I8 N1 `system.health` notification outbox (2026-12-01)

Planning HEAD `edbaa17d`; implementation base `edda7fb4`. Production runs
`36b58b1d`; no deployment in N1. I8 was re-sliced (P-13). Spec digest:
CA4-224 (L0 §4.5) — the next cycle admits a notification pair with a
coordinator `AppendOrder` and commits fact and `ready` in the same batch;
with no manifest it waits. Delivery before commit happens on a failed batch
or without a manifest, then the batch records `ready` and `delivered`.
`causes_changed` records `ready` and `retired` in one batch. CA4-225 (L6
§7.4) — the `system.health` tag hashes `[]`. CA4-226 (L6 §4.3) — context
holds `operation_id`, `transition_sequence`, `phase` and canonical JSON text
`causes`; `detected_at` maps to `when`. L6 §7.3 — fallback uses the fixed tag
and locale core text plus the panel link. Failed fallback stays `ready`
until the next startup in N1. Open spec questions: none.

Changed: `contracts/operational_event.py`, `runtime/system_health_notification.py`,
the HA notification owner and setup wiring; cycle admission, pending fact
sidecar and persistence callback; SQLite outbox and retention guards; locale
resources; storage, adapter and binding tests. Full gate: 5,996 passed, one
skipped; Ruff format/check, mypy (341 files), economy and diff check passed.
One prior full run had an intermittent unrelated active-cycle retry failure;
its focused rerun and the final full gate passed. Spec coverage is
informational: CA4-224/S1,S7; CA4-225/S2–S5; CA4-226/S3–S6 are outside N1.
The focused mutation run reported 120 killed, 96 survived, 17 no tests and
336 not checked; see `testing/i8_n1_mutmut.md` for the instrumentation limit
and survivor triage. Next: start the next approved I8 slice in a new session
with `v3-slice-start` after the N1 commit. No deployment.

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

## Previous slice — FIX-UNIT-1 HA unit normalization, complete (2026-11-27)

Planning HEAD `96ccebb9`; implementation base `d02f04d7`. Unrelated
untracked files remain untouched. Approved bug fix outside DEVELOPMENT_PLAN.md;
no CA4 id.

Spec digest: Layer 2 §3.3 requires applicable HA `unit_of_measurement`
equal to the quantitative Sensor's `source_unit` at staging and each valid
read. Missing or changed live unit makes the reading unavailable and raises
`source_unit_drift`. HA objects stay in adapters; runtime receives plain
domain values. The HA adapter converts str subclasses to plain str and
preserves existing handling of non-str values.

Changed: `sensor_unit_snapshot.py`, `sensor_reader.py`, and their adapter tests.
Both regressions failed on `d02f04d7` for the expected reasons. Focused tests:
17 passed. Full gate: 5,958 passed, one skipped; Ruff format/check, mypy
(336 files), economy and diff check passed. Spec coverage did not run (no CA4
id). Mutmut did not apply (adapter boundary, C-08). The normal state-read path
is tested; the existing test helpers do not build the reserved solar pair
path. Open spec questions: none. Next: start the next approved slice in a new
session with `v3-slice-start`. No deployment.

## Previous slice — FIX-ENV-1 environmental Location prefill, complete (2026-11-27)

Planning HEAD `96ccebb9`; implementation base `3264b676`. Unrelated
untracked files remain untouched.

Spec digest: L2 §3.4 CA4-208 requires only `/where` for an environmental
candidate with no chosen Location; `sensor_id` and `fact_type` stay null until a
Room or casa is chosen. At a Room the ids are `<room_id>_<slot>` and
`room_signal.<slot>.<sensor_id>`; at casa they are `outdoor_<slot>` and
`external.<slot>.<sensor_id>`, with `_2`, `_3` suffixes when taken. Both ids
remain editable. L8 §6.5/§6.6 derives ids after Location changes against
pending adds. An administrator edit stops re-derivation of the edited field.
Occupancy and device-sibling prefills are unchanged.

Changed: environmental decision tuple, one panel payload update path for legacy
and schema form setters, Python S5 and Node CA4-208 regressions, generated panel
bundle. Regression tests failed before the fix and passed after it. Full gate:
5,956 passed, one skipped; Ruff, mypy (336 files), economy, diff and spec
coverage passed. `npm test`: 123 passed; build passed. Mutmut did not apply
(decision tuple and panel wiring, C-08). Open spec questions: none. Next: start
the next approved slice in a new session with `v3-slice-start`. No deployment.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
