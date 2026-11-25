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

## Current slice — FORM-3b2 complete; next FORM-3b3 (2026-11-25)

`v3-slice-start` checked planning HEAD `36d2b77d`; implementation began at
`4aa17b8e` after FORM-3b1. Luna High. The unrelated untracked `audit.json`,
`audit_home.json` and `docs/assets/heima-avatar-kit/` remain untouched.

FORM-3b2 gives scalar union members unique type ids, adds pending `add` reference
choices and labels from active or pending objects, formats FactRef locations and
previous-cycle values, retains a current value outside schema choices, and uses
HA picker components for entity, area, device and person references. Picker
selection copies linked `ha_user_id` or `device_id` and suggests Room `floor`.
The panel loads active reference objects; `objects/list` now exposes Zones so
their display names resolve. Changed files: schema projection, object websocket,
panel source and bundle, form helpers, locales, and focused Python/Node tests.

`npm test`: 62 passed; `npm run build` passed. Final CA4-198/216 gate: 5,916
passed, one skipped; Ruff format/check, mypy (334 files), code economy and diff
check passed. The first full gate had one unrelated Hypothesis deadline flake;
focused retry passed. Coverage is informational: CA4-198 S2, S5, S6, S8, S9,
S12 and CA4-216 S4, S5, S13–S15 have Node behavior tests or are staged for
FORM-3b3. Mutmut does not apply to frontend presentation and schema projection
(P-14, C-05). No live lab or deployment.

Spec digest: L8 §6.6 (CA4-216) derives field, choice, variant, template and
question labels from schema; generic variant labels omit the field name.
Matched variant members have no control. `reference` identifies room, zone,
opening or state-producer values; reserved values such as `outside` use choice
labels. FactRef labels include fact type, Location label and previous-cycle key;
current choices remain offered. HA picker fields use schema filters and linked
HA registry values. Non-generic variants, channel rows and guard capabilities
require `.help`; L8 §12 requires reachable keys in en/it. `forms/schema` is
presentation only; staging owns validation. Reaction forms use
`reactions/descriptors`.

Open spec questions: none. Exact next action: start FORM-3b3 (templates and
field-bound staging errors) with `v3-slice-start` in a new session.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
