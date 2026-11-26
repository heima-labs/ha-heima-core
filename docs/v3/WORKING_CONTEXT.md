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

## Current slice — FIX-D2-9 MT3 (2026-11-26)

Planning HEAD `bd040663` unchanged. Signed MT1 `557b8228` fixes the stale
generation check; signed MT2 `65816328` covers late callback handoff after
swap. MT3 changes only the two named tests in `test_active_cycle.py`: fixed
paired clock samples for overflow, explicit final boundary write failure for
clock retry, and suppression of an unrelated generated Room dwell callback
that otherwise starts a parallel drain. No production defect or spec gap was
found in MT3. Unrelated untracked `audit.json`, `audit_home.json` and
`docs/assets/heima-avatar-kit/` remain.

MT1 and MT2 full gates each passed: 5,934 tests, one skipped; Ruff
format/check, mypy (336 files), economy and diff passed. MT1 mutation: two
changed-decision mutants killed with focused Fusion test selection. MT3 both
focused tests passed, then each passed 50 consecutive pytest processes.
MT3 full gate passed: 5,934 tests, one skipped; Ruff format/check, mypy
(336 files), economy and diff passed. Mutmut does not apply to MT2/MT3
test-only changes.

Spec digest: L2 §5.2: dwell `AtJob` evaluation checks generation and token;
a stale callback cannot write a withdrawn value. `AtJobScheduler` cancellation
cannot retract an already delivered callback; the owner checks activation.

Open spec questions: none. Next: signed MT3 commit, then end this session.
No deployment is part of this slice.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
