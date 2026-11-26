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

## Current slice — FIX-D2-9 MT2 (2026-11-26)

Planning HEAD `bd040663` unchanged. Signed MT1 commit `557b8228` makes an
old-generation deadline for a removed rule return empty before rule lookup.
MT2 adds an adapter test in `test_active_cycle.py` that delivers an old callback
after composition swap and checks the cycle is not blocked. The existing test
also covers a deadline popped by the drain before the swap. The scheduler
token check prevents canceled queued handles from delivering; an already
handed-off callback still needs the owner's generation check. Unrelated untracked
`audit.json`, `audit_home.json` and `docs/assets/heima-avatar-kit/` remain.

MT1 and MT2 full gates each passed: 5,934 tests, one skipped; Ruff
format/check, mypy (336 files), economy and diff passed. MT1 mutation: two
changed-decision mutants killed with focused Fusion test selection. MT2 focused
adapter test: one passed; mutmut does not apply to a test-only change.

Spec digest: L2 §5.2: dwell `AtJob` evaluation checks generation and token;
a stale callback cannot write a withdrawn value. `AtJobScheduler` cancellation
cannot retract an already delivered callback; the owner checks activation.

Open spec questions: none. Next: MT3 named flaky tests. No
deployment is part of this slice.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
