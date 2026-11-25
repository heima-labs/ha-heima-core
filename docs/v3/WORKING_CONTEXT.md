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

## Current slice — FIX-D2-3 complete (2026-11-25)

Planning HEAD remains `bd040663`. FIX-D2-5 is signed commit `52728822`.
FIX-D2-3 marks the selected option for dynamic schema, action-intent,
timing-path and template choices. The Node regression failed on the old
rendering, then passed. Changed files: `frontend/src/panel.js`,
`frontend/test/schema-renderer.test.js`, built panel and build record.
Preserve unrelated untracked `audit.json`, `audit_home.json` and
`docs/assets/heima-avatar-kit/`.

Focused Node test: 15 passed. `npm test`: 69 passed. `npm run build` passed.
First V3 gate had one unrelated active-cycle clock-boundary test failure;
that test passed on focused rerun. Second full V3 gate: 5,923 passed, one
skipped; Ruff format/check, mypy (336 files), code economy and diff check
passed. No CA4 coverage id applies. Mutmut not applicable. No live lab or
deployment.

Spec digest: L8 §6.6 choice widgets present schema and pending-reference
choices; L8 §6.5 acceptance opens the ordinary add form prefilled. L8 §6.6
Advanced fields have a default or a template-derived value unless required;
nullable optional values without a declared default have `null` as default
for FIX-D2-7. Required decisions remain outside Advanced.

Open spec questions: none. Exact next action: FIX-D2-7 MT1–MT3, starting
with regression tests for nullable field classification and required-decision
visibility; then labels, build, gates, mutmut and signed commit.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
