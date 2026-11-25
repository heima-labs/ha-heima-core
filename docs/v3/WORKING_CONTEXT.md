# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `51308844`. Read the map, decisions and code/policy rules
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

## Current slice — FORM-1 blocked by schema closure gap (2026-11-25)

`v3-slice-start` completed at planning HEAD `51308844` (CA4-213). Branch and
unrelated untracked files match the handoff. Sol Medium: the schema must agree
with owning definitions, registries and active generations. Read the §6.6
change, CA4-213 review, Layer-2 Fusion contracts, canonical Layer-2 wire
types and websocket pattern. Walked every type reachable from the six
`layer2_definition_json._KINDS` roots, plus Zone and GuardProfile shapes;
no FORM-1 code or tests changed or ran.
No gate, mutmut, live lab or deployment ran. The previous tagged-union gap is
resolved by `variant`, `map`, `length` and item pointer `""`.

Open §6.6 questions found by the complete type walk:

1. `FusionRule.strategy` includes `FormulaStrategy.configuration: object`.
   Layer 2 §5.3 permits `None` or an arbitrary bounded JSON object, with a
   distinct shape per registered `formula_id`. §6.6 gives no untyped JSON
   widget or formula-specific field schema, while choices may not depend on
   another field. How does one `fusion_rule` schema present and initialize
   each formula's configuration without a frontend vocabulary?
2. The owning `WeightedQuorumStrategy.weights` is `Mapping[FactRef, float]`.
   §6.6 `map` keys are free text; §6.2 canonical JSON has string keys. How is
   a `FactRef`-keyed map encoded and presented? Current
   `decode_layer2_definition` rejects non-Formula strategies, but the owning
   `FusionRule` union and Layer 2 §5.1 still include this strategy. Clarify
   whether `forms/schema` excludes it or how its canonical form is defined.
3. In CA4-213's §6.6 code block, `picker`, `default`, `advanced` and
   `required_decision` moved under `VariantPresentation`; `default` is declared
   twice there, and `FieldPresentation` lost those four attributes. Should they
   remain on `FieldPresentation` as in CA4-198, with only `variant`, `widget`,
   `item_fields` and `default` on `VariantPresentation`?

Spec digest: L8 §6.6 defines `FormSchema` and nested field presentations.
CA4-212 supplies channel-row `choice_values` and index-free `item_fields`.
CA4-213 supplies branch replacement via `variant`, `map`, fixed tuple `length`,
and item pointer `""`; optional scalar fields stay their scalar widget.
Choices derive from owner `Literal`s, core registries and active-generation
references; HA references use filtered pickers. `physical_evidence_admission`
is a required decision; `physical_evidence_vacancy` defaults to `required`.
Schema is presentation only; staging validates. L8 §13 makes `forms/schema`
an admin-only slow-path query.

Exact next action: resolve all three §6.6 questions in planning, then resume
FORM-1 with `v3-slice-start`. No deployment.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
