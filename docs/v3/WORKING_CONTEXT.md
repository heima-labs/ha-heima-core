# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `bd040663`. Read the map, decisions and code/policy rules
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

## Current slice — FIX-D2-6 complete (2026-11-25)

Planning HEAD remains `bd040663`. Signed commits in requested order:
FIX-D2-5 `52728822`, FIX-D2-3 `a2e7d753`, FIX-D2-7 `a9c5d351`.
FIX-D2-6 scrolls and focuses the inspector after starting a new, suggested,
batch or existing-object draft; wide layout keeps the inspector sticky.
Changed files: `frontend/src/panel.js`, Node renderer test, built panel and
build record. Preserve unrelated untracked `audit.json`, `audit_home.json`
and `docs/assets/heima-avatar-kit/`.

Focused Node: 18 passed; `npm test`: 72 passed; `npm run build` passed.
Full V3 gate: 5,923 passed, one skipped; Ruff format/check, mypy (336 files),
economy and diff check passed. No CA4 coverage id applies. Mutmut not
applicable. No live lab or deployment.

Spec digest: L8 §6.5 accepting a suggestion opens the ordinary add form,
prefilled; every required admin decision must be marked and mandatory.
L8 §6.6 `required_decision` without a default stays visible and empty.
FIX-D2-1 needs field edits or confirmation to satisfy each draft decision.

Open spec questions: none. Exact next action: FIX-D2-1 — show confirm
checkboxes only for acceptable prefilled values; record field changes as
satisfying decisions for suggestions, templates and batches; regression
tests, build, gate and signed commit.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
