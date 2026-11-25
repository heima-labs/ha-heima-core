# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `36d2b77d`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-11-25

- Branch `feat/v3-implementation`. V3 is a clean implementation worktree,
  separate from V2 runtime and the planning specification worktree.
- I1–I6 and post-I7 D1 slices are recorded in their focused commits and evidence
  records under `testing/`. Do not infer V3 behavior from V2 or historical drafts.
- SUG-1: HA snapshot and on-demand Room/Zone/Person suggestions. SUG-2:
  Layer-2 discovery, Actuator and device-sibling prefill with one entity
  suggestion and deterministic ids. SUG-3: HA Store dismissal, restoration and
  stale-key reconciliation. FORM-2 full gate: 5,910 passed, one skip.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of D2.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — FORM-3b3 complete; next INFO-1 (2026-11-25)

`v3-slice-start` checked planning HEAD `36d2b77d`. FORM-3b3 adds the
Sensor/Actuator template choice and filtered HA entity picker to the new form.
The panel calls `forms/template_prefill`, displays an inapplicable reason beside
the picker, uses the prefilled decisions and question, and re-derives ids around
pending `add` ids after a location choice. The schema's duplicate entity picker
is hidden while a template is selected; a staging error remains beside the
template picker. Actuator duplicate id and HA entity ownership errors bind to
`/actuator_id` and `/entity_id`. Changed files: panel source/bundle, locales,
Actuator staging, focused Node/Python tests, and this handoff. Unrelated
untracked `audit.json`, `audit_home.json`, and `docs/assets/heima-avatar-kit/`
remain untouched.

`npm test`: 65 passed; `npm run build` passed. CA4-198/215 gate: 5,918
passed, one skipped; Ruff format/check, mypy (334 files), code economy and diff
check passed. Coverage is informational; CA4-215 S9 and the remaining CA4-198
panel scenarios are Node-tested or covered by earlier slices. Mutmut does not
apply to frontend presentation or typed staging error paths (P-14, C-08).
No live lab or deployment.

Spec digest: L8 §6.6 owns schema-derived field, choice, variant, template and
question labels. A new Sensor/Actuator form offers schema templates or an empty
form; `forms/template_prefill` uses the owning Layer-2 rule and returns the
suggestion-shaped definition, decisions and question. Inapplicable entities
yield `template_not_applicable` with a reason and no partial prefill. The panel
re-derives ids against pending adds, including after a location choice. HA
picker filters come from schema. Staging owns validation and field paths;
Actuator duplicate identity errors bind to their respective fields.

Open spec questions: none. Exact next action: start INFO-1 (CA4-206 build and
runtime info) with `v3-slice-start` in a new session.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
