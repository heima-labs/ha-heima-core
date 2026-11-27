# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `0e0eae1f`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-11-27

- Branch `feat/v3-implementation`. V3 is a clean implementation worktree,
  separate from V2 runtime and the planning specification worktree.
- I1–I6 and post-I7 D1 slices are recorded in their focused commits and evidence
  records under `testing/`. Do not infer V3 behavior from V2 or historical drafts.
- SUG-1: HA snapshot and on-demand Room/Zone/Person suggestions. SUG-2:
  Layer-2 discovery, Actuator and device-sibling prefill with one entity
  suggestion and deterministic ids. SUG-3: HA Store dismissal, restoration and
  stale-key reconciliation. GRP-FIX-2 full gate: 5,943 passed, one skip.
- PRQ-1: the guard binding schema has capability variants and an `ambient_dark`
  producer requirement; the panel matches nested capability pointers. The
  producer requirement suggestion key is registered, with no on-demand card yet.
- PRQ-2: the panel filters pending producer adds and stages the Sensor/Fusion
  creation flow for `ambient_dark`, then resumes the consumer draft. The
  ambient binding version and schema serializer each have one public source.
- PRQ-3: a guard consumer's `unknown_reference` staging error presents a
  `producer_requirement` card at the field; acceptance uses the creation flow,
  and dismissal rejects this source.
- GSW-1: group entities and `review_required` rows yield no entity suggestion;
  the Actuator form states live group/member overlap with active or pending
  Actuators. The switch and group purpose templates remain available.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of PRQ-2.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — GSW-1 group and review-required suggestions, complete (2026-11-27)

Planning HEAD `0e0eae1f`; implementation base `b88e1475`. Unrelated
untracked files remain untouched.

Spec digest: L2 §6.1 says an eligible HA entity matching an `auto` catalog row,
not already an Actuator and not a group, yields one Actuator suggestion. A
`review_required` row yields no entity suggestion; its purpose template asks
the row's question. A group has a live state `entity_id` list or set, or
`group_entities`; it yields no suggestion, its members do, and it stays a legal
template-chosen Actuator. L8 §6.5 gives one entity at most one Sensor-or-Actuator
suggestion, with catalog match before discovery/sibling. L8 §6.6 says the
Actuator form states group/member overlap with active or pending-add Actuators,
names the other Actuator and does not block. Membership is read only on the
slow configuration path. ChangePreview and staging stay unchanged.

Changed: configuration suggestion exclusions and pure group helper; panel
overlap statement and en/it key; Python S1/S2/S5–S8/S10 and Node S3/S4;
updated superseded switch expectations; generated panel bundle and CA4 row.
Focused Python: 29 passed; focused Node: 30 passed. Full gate: 5,953 passed,
one skipped; Ruff, mypy (336 files), economy and diff passed. `npm test`: 119
passed; build passed. Mutmut: 28 selected and killed after one unrelated
copied-suite baseline failure was bypassed with focused test selection.
CA4-220 coverage is informational: S3/S4 have Node tests; S9 has no stored
membership path. Open spec questions: none. Next: start the next approved slice
in a new session with `v3-slice-start`. No deployment.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
