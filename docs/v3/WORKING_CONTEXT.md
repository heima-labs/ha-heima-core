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

## Current slice — FIX-D2-4 complete (2026-11-26)

Planning HEAD remains `bd040663`. FIX-D2-2 signed commit `85f6e628`.
FIX-D2-4 adds registry-derived `suggestible` to the detached entity snapshot
and filters automated entity suggestions. Explicit template prefill still
receives hidden entities. Changed: snapshot adapter/runtime, suggestion
generator and focused pytest. Preserve unrelated untracked `audit.json`,
`audit_home.json` and `docs/assets/heima-avatar-kit/`.

Focused pytest: 27 passed. Full V3 gate: 5,933 passed, one skipped; Ruff
format/check, mypy (336 files), economy, diff check and CA4-218 coverage passed.
Mutmut not applicable. No live lab or deployment.

Spec digest: L8 §6.3 preview "what changes" (CA4-181) lists field-level
old/new values. FIX-D2-8 requires a localized message for a `replace` with
an empty field list; no backend contract changes.

Open spec questions: none. Exact next action: FIX-D2-8 — render
`preview_no_field_change` for an empty `replace` field list, add en/it text
and Node regression, run `npm test` and build, then signed commit.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
