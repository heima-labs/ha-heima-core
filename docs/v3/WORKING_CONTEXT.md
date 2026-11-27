# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `57da502c`. Read the map, decisions and code/policy rules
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
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of PRQ-2.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — PRQ-3 producer requirement card, complete (2026-11-27)

Planning HEAD `57da502c`; implementation base `afe4aae2`. Unrelated
untracked files remain untouched.

Spec digest: L8 §6.6 defines `ProducerRequirement`, `FusionRequirement`, and
pointer-based variant matches. An `ambient_dark` guard names a boolean Fusion
output with the hysteresis strategy and `direction=below`; occupancy has a
complete fixed binding. Producer choices require equal value contract, legal
Location kind and strategy parameters. Staging remains authoritative. L8 §6.5
derives `producer_requirement` suggestions only from open change-set staging
errors; `suggestions/list` does not create them. L8 §6.5 places the card at the
consumer field, summarizes its requirement or carrying variant and consumer
labels, and forbids dismissal. It disappears when the staging error does.

Changed: panel field card, variant summary propagation and cancel revalidation;
dismissal-source rejection in HA adapter and Store; Node S12/S17/S18 and Python
invalid-format regression; generated panel bundle. Node: 117 passed; build
passed. Full gate: 5,946 passed, one skipped; Ruff, mypy (336 files), economy
and diff passed. CA4-209 coverage is informational:
S2/S3/S12/S13/S17/S18 have Node tests; S1/S5–S10/S14/S15 have no consumer
at this HEAD. C-08 mutmut does not apply (panel presentation). Open spec
questions: none. Next: start the next approved slice in a new session with
`v3-slice-start`. No deployment.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
