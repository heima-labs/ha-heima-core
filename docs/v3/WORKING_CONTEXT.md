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

## Current slice — FIX-D2-5 complete (2026-11-25)

`v3-slice-start` checked planning HEAD `bd040663`; the old context recorded
`36d2b77d`, while Git had INFO-1 complete and the Post-D2 plan. FIX-D2-5
changes both schema and template HA entity picker bindings: empty domain or
device-class tuples pass `undefined`, while nonempty filters pass their arrays.
The Node regression failed on the old `[]` binding, then passed. Changed files:
`frontend/src/panel.js`, `frontend/test/schema-renderer.test.js`, built panel
and build record. Preserve unrelated untracked `audit.json`, `audit_home.json`
and `docs/assets/heima-avatar-kit/`.

Focused Node test: 14 passed. `npm test`: 68 passed. `npm run build` passed.
Full V3 gate: 5,923 passed, one skipped; Ruff format/check, mypy (336 files),
code economy and diff check passed. No CA4 coverage id applies to this display
fix. Mutmut not applicable. No live lab or deployment.

Spec digest: L8 §6.6 `HAPickerFilter` empty `domains`/`device_classes` means
any domain/device class; HA references use the schema's filter. L8 §6.5
acceptance opens the ordinary add form prefilled. L8 §6.6 choice widgets
render schema and pending-reference choices. The next fix is display only.

Open spec questions: none. Exact next action: FIX-D2-3 — mark the selected
option on dynamic schema, action intent, timing path and template choices;
regression test, build, gate and signed commit.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
