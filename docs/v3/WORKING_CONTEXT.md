# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `a539c938`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-11-26

- Branch `feat/v3-implementation`. V3 is a clean implementation worktree,
  separate from V2 runtime and the planning specification worktree.
- I1–I6 and post-I7 D1 slices are recorded in their focused commits and evidence
  records under `testing/`. Do not infer V3 behavior from V2 or historical drafts.
- SUG-1: HA snapshot and on-demand Room/Zone/Person suggestions. SUG-2:
  Layer-2 discovery, Actuator and device-sibling prefill with one entity
  suggestion and deterministic ids. SUG-3: HA Store dismissal, restoration and
  stale-key reconciliation. GRP-FIX-2 full gate: 5,943 passed, one skip.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of D2.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — GRP-FIX-2 (2026-11-26)

Planning HEAD `a539c938`; implementation base `cc6ef5ff`. Amendments
`6869aa82` and `a539c938` are reflected in CA4-219. Unrelated untracked `audit.json`, `audit_home.json` and
`docs/assets/heima-avatar-kit/` remain untouched.

Spec digest: L8 §6.1 immediate group actions list every member and consequence,
send one command only for each member offered the action individually, and report
each result. L5 §4.2 and L8 §13 `reactions/disable` requires exact configuration
generation and authority transition heads, returns to `notification_only` and
cancels future jobs. L8 §13 `overview` supplies both heads to administrators.
Administrative authorization is active in `automatic` and
`authorized_awaiting_household_consent` modes.

GRP-FIX-2 changes `frontend/src/governance.js`, `frontend/src/panel.js`, both
frontend locales and generated panel bundle: per-Reaction and group disable,
one shared action eligibility check, filtered group commands, and not-applicable
members in the dialog. `frontend/test/groups.test.js` has three new CA4-219/S14–S15
group regressions that failed on `cc6ef5ff`; `frontend/test/governance.test.js`
checks command and mode rules. `npm test`: 109 passed. Frontend build passed.
Full V3 gate: 5,943 passed, one skipped; Ruff format/check, mypy (336 files),
economy and diff passed. CA4-219 coverage is informational because the checker
omits Node tests. No Python change; C-08 mutmut does not apply. Open spec
questions: none. Next: begin the next approved slice in a new session with
`v3-slice-start`; I9 owns learner-origin backend prerequisites. No deployment.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
