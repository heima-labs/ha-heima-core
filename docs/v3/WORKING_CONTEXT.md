# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `36d2b77d`. Read the map, decisions and code/policy rules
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

## Current slice — FORM-3b size stop (2026-11-25)

`v3-slice-start` checked planning HEAD `36d2b77d`, advanced from
`fe7b2d9e`; implementation starts at `cdec52cf`. The untracked files match
the prior handoff. Luna High: bounded panel rendering with direct tests.

FORM-3a marks room, zone, opening and state-producer choices in
`runtime/form_schema.py`; keeps `Opening.other_side="outside"` reserved.
`CoreChannelBinding.suggestion_question` is now a locale key, propagated by
suggestions and form templates. The panel resolves that key directly. Locale
resources and a resource test cover every schema field, choice, variant,
template, question and required help key across eleven kinds, both locales.
The existing staging owner rejects a stale Opening id with a field-bound
`StagingError`. Focused pytest: 91 passed; `npm test`: 50 passed; build passed.
Full gate: 5,914 passed, one skipped; Ruff format/check, mypy, economy and
diff check passed. CA4-216/S3–S5 remain for FORM-3b. Two earlier full runs
hit a transient Node `SIGABRT` in panel payload subprocess tests; both tests
passed alone and in the final full run. Mutmut does not apply: schema
projection, static resources and existing staging validation (P-14, C-08).
No live lab or deployment.

Spec digest: L8 §6.6 (CA4-216) derives `field.<name>`,
`choice.<name>.<value>`, `variant.<name>.<variant>` (generic variants omit
name), `template.<id>` and `question.<id>` from schema. Match members have no
control. `reference` identifies room, zone, opening or state-producer values;
only reserved values such as `outside` use a choice label. Non-generic variants,
channel rows and guard capabilities require `.help`. L8 §12 requires each
reachable key in en/it. Schema is presentation only; staging owns validation.
FORM-3b will render these labels and include pending `add` references.

FORM-3b was not edited. Code inspection measured at least seven distinct
behaviors: schema-driven field rendering and labels; HA pickers and ID mapping;
template prefill and not-applicable errors; advanced fields and required
decisions; pending-reference and producer labels; recursive list/object/map,
variant/default and ID re-derivation; field-path ownership for reachable
staging failures. This exceeds the five-point slice limit. The fieldless
staging candidates identified are duplicate Room effective name, duplicate
Actuator ID, duplicate HA entity ownership, and duplicate core context producer.

Open spec questions: none. Exact next action: split FORM-3b by object kind into
bounded slices of at most five distinct behaviors, then start the first slice
with `v3-slice-start`. No tests or gates ran; no mutmut applies before code.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
