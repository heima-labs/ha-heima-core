# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `faba7eca`. Read the map, decisions and code/policy rules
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

## Current slice — GRP-2b2 (2026-11-26)

Planning HEAD `faba7eca`, implementation base `6f761a75`. No planning HEAD change.
Unrelated untracked `audit.json`, `audit_home.json` and
`docs/assets/heima-avatar-kit/` remain untouched.

Spec digest: L5 §4.2 group label is presentation metadata. L8 §6.1:
shared descriptor/version permits a common-field form; a changed field expands
to one ordinary `replace` per editable member, with a per-member trial preview.
Mixed descriptors stay a list. Learner-origin configuration is read-only through
`editable_fields` (L8 §6.2); backend origin/editability projection awaits I9.
L8 §6.2 `editable_fields: None` permits all fields. CA4-180 errors bind to the
member Reaction. Bundle, ids, display name and group label are excluded from
the common form; bundle is per member, names and label use `rename`.

GRP-2b2 changes `frontend/src/groups.js`, `frontend/src/panel.js`, en/it
locales, Node group tests, and CA4 reconciliation. It also corrects GRP-2b1:
missing group base-id error slot and member-name alignment after bundle removal.
Node test: 101 passed. Frontend build passed. Full V3 gate: 5,943 passed,
one skipped; Ruff format/check, mypy (336 files), economy and diff passed.
CA4-219 coverage is informational: Node tests cover S1/S2/S5/S6/S8/S9/S10;
S3 has no dedicated Python test. No Python changes, so C-08 mutmut does not
apply. Open spec questions: none.
Next: begin the next approved slice in a new session with `v3-slice-start`;
I9 owns learner-origin backend prerequisites.
No deployment is part of this slice.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
