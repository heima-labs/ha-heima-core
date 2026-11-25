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

## Current slice — FIX-D2-7 complete (2026-11-25)

Planning HEAD remains `bd040663`. FIX-D2-5 and FIX-D2-3 are signed commits
`52728822` and `a2e7d753`. FIX-D2-7 classifies nullable optional fields as
Advanced, keeps draft required-decision fields in the main form, and removes
repeated visual labels from variant and map-value controls. Changed files:
`runtime/form_schema.py`, its test, `frontend/src/panel.js`, its Node test,
built panel, build record and `testing/fix_d2_7.md`. Preserve unrelated
untracked `audit.json`, `audit_home.json` and `docs/assets/heima-avatar-kit/`.

Focused pytest: 9 passed; focused Node: 17 passed. `npm test`: 71 passed;
`npm run build` passed. CA4-198 V3 gate: 5,923 passed, one skipped; Ruff
format/check, mypy (336 files), economy and diff check passed. Coverage
informational: S2, S5, S6, S8, S9, S12 are not all pytest-tagged; panel
behaviors are covered by Node. Mutmut baseline failed twice in an unrelated
active-cycle test; see evidence. No live lab or deployment.

Spec digest: L8 §6.6 Advanced excludes required decisions and includes
nullable optional defaults; map values have a key and one value control.
L8 §6.5 accepting a suggestion opens the prefilled add form. The next fix
is panel layout only; no contract decision is open.

Open spec questions: none. Exact next action: FIX-D2-6 — scroll and focus
the inspector when a draft opens and keep it visible on wide layouts;
regression test, Node build/gate and signed commit.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
