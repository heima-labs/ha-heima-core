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

## Current slice — FORM-1 blocked by SPEC-GAP (2026-11-25)

`v3-slice-start` completed. Branch and unrelated untracked files match this
handoff; planning HEAD `9ee37880` is unchanged. FORM-1 recommends Sol Medium:
the schema must agree with owning dataclasses, core registries and active
generation references. No FORM-1 code or tests were changed or run. No gate,
commit, live lab or deployment was run for FORM-1.

Open specification questions in Layer 8 §6.6:

1. `FieldPresentation` has one RFC 6901 `field_path` and string `choices`, but a
   channel catalog row is a triple (`channel_kind`,
   `observable_state_contract_id`, `actuation_adapter_id`). The spec says one
   channel choice sets all three. What exact schema field path and choice value
   represent a row, and how is that value mapped to the three definition fields
   without a frontend catalog copy?
2. A static `FormSchema.fields` tuple has no rule for repeated list members.
   What RFC 6901 paths describe the closed fields in every
   `Actuator.channels` item (for example `hold_scope`), every
   `FusionRule.inputs` item (`where.scope`) and every guard binding when the
   list length changes?

These questions block a contract-preserving schema and its panel consumer.
No implementation choice was made. The existing SUG-4 code remains at
`cf6906ba`.

Spec digest: L8 §6.6 defines `FormSchema`, `FieldPresentation` and
`HAPickerFilter`. Choices come from owning `Literal`s, core registries and
active-generation references. HA registry references use pickers, without a
backend HA-object list. Advanced fields have defaults or template-derived
values and are not required decisions. `physical_evidence_admission` is an
explicit required decision; `physical_evidence_vacancy` defaults to `required`.
Schema is presentation only; staging keeps validation. FORM-2 templates reuse
SUG-2 prefill rules. L8 §13 makes `forms/schema` an admin-only slow-path query.

Exact next action: resolve the two §6.6 questions in the planning specification,
then resume FORM-1 with `v3-slice-start`. No deployment.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
