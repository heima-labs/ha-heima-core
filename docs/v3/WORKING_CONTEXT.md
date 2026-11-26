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

## Current slice — GRP-2b1 (2026-11-26)

Planning HEAD `e201cb7b` changed from `3ec6aa0f` (wording only). Implementation
base `b0640728` includes CA4-219 microtasks after signed FIX-D2-9 MT3 `089ef856`.
Unrelated untracked `audit.json`, `audit_home.json` and
`docs/assets/heima-avatar-kit/` remain. Scope: GRP-1, then GRP-2a and
GRP-2b in user order, one signed commit each.

Spec digest: L5 §4.2 catalog: `group_label: str | None` presentation metadata,
trim/NFC/casefold, nonempty, max 64; equal labels form a group. No runtime
decision reads it. L8 §6.2: `rename` payload exactly `display_name` and
`group_label`; metadata-only rename preserves configuration generation,
authority, consent and jobs, with empty impact. `replace` carries both and
creates a configuration successor. L8 §6.1: group form expands to ordinary
edits, immediate actions are one command per member.

Signed GRP-1 `7a2412c6` changed 15 tracked files: archive/restage and
Layer-8 codec, rename validation/diff, panel rename/new payload, tests,
and CA4 reconciliation. Focused Reaction tests: 87 passed; focused
compatibility/rename tests: 13 passed. Full gate: 5,942 passed, one skipped;
Ruff format/check, mypy (336 files), economy and diff passed. CA4-219
coverage is informational; S1, S2, S3, S5, S6, S8, S9 and S10 uncovered at
this point. `npm test` in frontend: 80 passed. C-08 exempts typed staging
error branches from mutmut; no mutation run.

Resolved wording: L5 §4.2 excludes `group_label` from semantic fingerprints.
L8 §6.2 `expected_fingerprint` hashes the complete definition, including
`group_label`, as it already includes `display_name`. A group label change
therefore changes that fence but creates no configuration generation and
changes no authority, consent or jobs. Planning `e201cb7b` updates the
CA4-219 review and backlog wording only; no code change needed.

Signed GRP-2a `cf2fd3b9`. Open spec questions: none. GRP-2a backend overview projects the catalog label
and normalized comparison key for all roles that receive automations. The
panel groups entries and preserves each member's state and actions; group
metadata edits expand to ordinary renames, and group immediate actions issue
one existing command per member with a per-member result dialog. Focused:
85 Node tests, frontend build and 9 projection tests passed. Full gate:
5,943 passed, one skipped; Ruff format/check, mypy (336 files), economy and
diff passed. CA4-219 S10 has a Node partial-failure test (not read by the
Python coverage checker). Backend projection is wiring; no mutmut run.
GRP-2b measured size: at least six distinct behaviors, compared with the four
described MTs. The described behaviors are group creation, common editing,
membership edits and preview/error presentation. Two additional backend
prerequisites are missing: (1) persist `ReactionOrigin` and
`source_proposal_id` on `reaction_roots_v1` (currently four columns with
neither), and (2) expose origin/editability in `objects/list` and `objects/get`
(currently every Reaction has `editable_fields: None`). The current runtime
also has no learner-proposal acceptance path to populate that origin. Thus
S7's learner-origin read-only rule cannot be implemented in the stated panel
form scope. No GRP-2b files were edited or tests run. Stop condition: SIZE.
GRP-2b was split at signed `314efbd6`. Learner-origin backend prerequisites
remain in I9. GRP-2b1 covers group creation and member add/remove only; GRP-2b2
is a later slice. Planning HEAD `faba7eca` changes CA4-209, outside this slice.
GRP-2b1 changes the panel, group helpers, id allocator export, en/it strings,
Node tests and CA4 reconciliation. Open spec questions: none.
Node: 90 passed. Frontend build passed. Full V3 gate: 5,943 passed, one
skipped; Ruff format/check, mypy (336 files), economy and diff passed.
CA4-219 coverage is informational: S1/S6 have Node tests; S2/S5/S8/S9
belong to GRP-2b2; S3 has no dedicated Python test; S10 has a Node test.
No Python change, so C-08 mutmut does not apply. Next: GRP-2b2 in a new
session with `v3-slice-start`.
No deployment is part of this slice.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
