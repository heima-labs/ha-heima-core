# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `9ee37880`. Read the map, decisions and code/policy rules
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
  stale-key reconciliation. Full gate at SUG-3: 5,880 passed, one opt-in skip.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of D2.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — SUG-4 complete, follow-up fix (2026-11-25)

Planning HEAD `9ee37880` unchanged. Panel now reads `suggestions/list` in House,
Devices and People, including first-start section views. House offers Room and
Zone suggestions; Devices groups Sensors by suggested Room, Actuators by Room
and catalog row, and siblings by device; People offers the Person link replace.
Accept opens the ordinary prefilled form; required decisions need explicit
confirmation and backend validation. Multiple area Rooms proceed through one
form per Room; grouped Actuators share Room, row answer and hold duration, then
stage one add edit per entity with backend-supplied unique ids. Dismiss, show
dismissed and restore use the SUG-3 commands. Zone was added to House forms.

SUG-4 follow-up: changing the shared Actuator Room re-derives each id with the
Layer-2 suffix rule, skipping active and staged ids. A changed Room on a single
accepted Actuator or Sensor suggestion re-derives an unedited id; Sensor fact
types follow the derived id. Devices also lists a discovery or actuator
suggestion under its registered device with the same key. Staging either copy
disables both. No new slice or approved specification decision.

Changed: `frontend/src/{forms,panel,suggestions}.js`, EN/IT locales,
`frontend/test/{forms,suggestions}.test.js`, committed panel bundle and this
handoff. Node: 47 passed; `npm run build` passed. Full V3 gate with working Node
21: 5,880 passed, one opt-in skip; Ruff format/check, mypy (333 files), code
economy and diff check passed. The first gate attempt used a broken Node binary
and two panel subprocess tests aborted; both passed under Node 21 and the full
rerun passed. CA4-197 coverage is informational: S4, S5 and S14 are outside D2;
S16's panel collision/rebase path is covered in Node, which the Python marker
checker does not scan. Follow-up Node: 50 passed; `npm run build` passed.
Follow-up gate: 5,880 passed, one opt-in skip; Ruff, mypy, economy and diff
checks passed. First gate had one unrelated queue-overflow test failure; its
focused rerun and the full gate rerun passed. CA4-211 coverage has no gaps;
CA4-208 S7 belongs to FORM-2. No open spec question or new approved decision.
No live lab run or deployment in this slice.

Spec digest: L8 §6.5 confines suggestions to the listed source types and
on-demand admin query. Accept creates ordinary edits, never an apply; a
`person_user` acceptance uses `replace` and the current fingerprint. Required
semantic decisions are explicit. Bulk Rooms require floor and enclosure per
area; bulk Actuators require one Room, one catalog row, one row answer and one
hold duration, yielding separate adds. Actuator ids derive from Room and channel
kind with suffixes; Sensor ids and fact types follow the Layer-2 slot rule when
the Room changes and the id remains unedited. One suggestion key may appear
under its Room and a registered device, with one accept or dismiss action.
Dismissal keys are installation-wide
view state; show/restore uses the same list. First start reuses the suggestions.
L8 §6.6 purpose templates reuse SUG-2 prefill functions in FORM-1/2.

Exact next action: start FORM-1 in a new session with `v3-slice-start`. No
deployment.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
