# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `5daf408d`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-04

- Branch `feat/v3-implementation`. I1–I3 and I4a–I4i accepted in the isolated HA
  V3 lab; I5a–I5c and I6a accepted. I4h covers the two-Reaction lab house.
- R1 and R2 typed staging failures complete. R2b is `96a174b6`; see
  `testing/R2B_STAGING_ERROR_EVIDENCE.md`. Full V3 at R2b: 5,187 passed.
  C-08 (commit `28d1bb6a`) replaces typed-error mutmut with full-quadruple
  table checks and fuzz guards; do not restart mutmut for those errors.
- Current worktree had only unrelated untracked `docs/assets/heima-avatar-kit/`
  before I6b-2. Preserve it. Planning HEAD was unchanged and clean.

## Current slice — S1 stopped at scope gate (2026-11-04)

S1 implementation was not started. `decode_successor_change_set` currently supports
Room replace and Room/Sensor/Fusion remove: 4 of the 15 requested Layer-2
kind/operation pairs. S1 would add 11 pairs, more than twice the prompt's
approximately 5-pair stop threshold (AGENTS.md rule 7). The existing decoder
also has inventories only for Room, Sensor and Fusion; Actuator and Person need
archive inventories. No source, tests or untracked files were changed. The
planning HEAD remains `5daf408d`; the only unrelated untracked path is
`docs/assets/heima-avatar-kit/`.

Spec digest (S1 scope check): Layer 8 §6.2 requires `add`/`replace`/`remove`,
one edit per object in canonical order and an RFC-8785 definition fingerprint
from the base generation (`None` for add). §6.4 and Layer 0 §4.7 compare the
active base even for empty impact. Layer 8 §11 applies each first-start step
as an ordinary change set. No specification ambiguity was found in this check.

Re-scoped by the developer (2026-11-04; the prompt's 5-pair threshold was Claude's error,
it counted kinds): **S1a** = `add` for the five kinds (5 pairs) with Actuator/Person base
inventories and the offline §11 step sequence; **S1b** = `replace` for Sensor, Fusion,
Actuator, Person and `remove` for Actuator, Person (6 pairs). See `DEVELOPMENT_PLAN.md` §I6.
Next: **S1a** in a fresh session.

## Previous slice — I6b-2 complete (2026-11-04)

Seven D-I6-4 kinds have admin lists and first-start add forms in the Lit panel.
The forms build full payloads, keep edits in the browser session and call
`change_set/validate_edit`; the inspector places each typed error at its
`field_path`, including nested fields, or at the form top. Reaction metadata
comes from `reactions/descriptors`. Existing object addresses resolve through
`objects/get`; the inspector shows identity. S1/S2 will make successor edits
valid and expose editable existing definitions; I6c adds preview/apply and
exit warning. See `testing/I6B2_FORMS_EVIDENCE.md` for scope and gates.

Spec digest (I6b-2):
- Layer 8 §5.1: stable section/type/id addresses; absent or forbidden object gets one notice.
- Layer 8 §6.2 (`L8-CHANGE-SET`, depends on L0 §4.7): browser-session change set,
  canonical edit order, one edit per object. RFC8785 fingerprint is needed by S1.
- Each edit is validated immediately; error points to a payload field, null to form top.
- Layer 8 §12: en/it resources, English fallback, `staging_error.<code>` with params.
- Layer 8 §13: admin `objects/list|get` with generation; `reactions/descriptors`
  supplies admin-direct descriptor fields; panel holds no duplicate descriptor.
- D-I6-2/4: Node tests for pure mapping; forms only Room, Sensor, Actuator, Fusion,
  Person, routine Reaction and guard profile. I6c owns preview/apply UI.

Changed: `frontend/src/{panel,forms}.js`, `frontend/test/forms.test.js`, en/it
resources, built bundle, this context and I6b-2 evidence. Node 12/12, Python
5,187/5,187, Ruff, mypy (309), economy and diff checks passed. Isolated lab
I6a panel acceptance passed: panels to both roles, bundle HTTP 200 and first-start
session; no interactive browser form test. No specification question.

**I6b-2r (Claude, 2026-11-04):** errors whose `field_path` has no rendered field now show at
the form top (they were dropped and blocked staging silently); a Reaction draft carries its own
descriptor (was always `descriptors[0]`). Open: interactive browser rendering of the forms has
never run; the panel hard-codes guard-profile bindings, the Routine trigger and Actuator channel
defaults because `reactions/descriptors` (CA4-182) does not carry them — spec gap awaiting the
developer.

**Spec coverage (CA4-185, from S1):** cite the slice's CA4 scenarios with
`@pytest.mark.spec("CA4-<n>/S<k>")` and run `--coverage` (AGENTS.md gates); add an `ID` column to a
touched CA4 table only through a planning commit by Claude. Informational for S1 and S2.

**Approved order:**
S1a → S1b → S2a → S2b → S3 → I6c → I6d → I6e → CF → I7.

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
