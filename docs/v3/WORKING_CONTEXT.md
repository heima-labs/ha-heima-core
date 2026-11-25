# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `f800c584`. Read the map, decisions and code/policy rules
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
  stale-key reconciliation. FORM-1-fix full gate: 5,906 passed, one skip.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of D2.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — FORM-1-fix verified (2026-11-25)

`v3-slice-start` checked planning HEAD `f800c584`; unchanged. Implementation
started at `aa39309b`; unrelated untracked files match the handoff. Sol Medium:
canonical definition encoding, staging and schema must agree across layers.

Fixed four review findings in `runtime/layer2_definition_json.py`,
`runtime/fusion_staging.py`, `runtime/actuator_staging.py`, and
`runtime/form_schema.py`; updated focused tests. FactRef weights rows now reject
non-increasing canonical key bytes at the row's `/key`; codec and staging share
the order function. Core catalog duplicate adapter ids fail during staging.
Guard choices use the bootstrap inventory. Fusion input items expose one
FactRef choice. All four regression tests failed on `aa39309b` for the expected
reason. Focused files: 41 passed. Full gate: 5,906 passed, one skipped; Ruff
format/check, mypy, economy and diff check passed. CA4-212/S7 remains uncovered
for FORM-3; CA4-214 coverage complete. Mutmut does not apply (typed staging
errors, C-08). No live lab or deployment. No open spec question.

Spec digest: L8 §6.6 defines `FormSchema`, `FieldPresentation`, nested fields,
variants matched by members, and choice scope; L8 §6.2 defines the canonical
editable image. CA4-212 supplies channel-row composite choices and index-free
`item_fields`. CA4-213 supplies variants, maps, fixed tuple length and item
pointer `""`. CA4-214 supplies per-formula configuration dataclasses, FactRef-keyed
mapping rows ordered by canonical key, and `VariantPresentation.match`.
Choices derive from owner `Literal`s, core registries and active-generation
references; HA references use filtered pickers. `physical_evidence_admission`
is a required decision; `physical_evidence_vacancy` defaults to `required`.
Schema is presentation only; staging validates. L8 §13 makes `forms/schema`
an admin-only slow-path query.

CA4-213 and CA4-214 scenario coverage is complete; CA4-212/S7 and CA4-198
panel scenarios remain for FORM-3. CA4-198 purpose templates remain for FORM-2.
Exact next action: start FORM-2 in a new session with `v3-slice-start` after
the FORM-1-fix DCO commit. No deployment.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
