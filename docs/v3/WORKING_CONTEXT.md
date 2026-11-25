# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `4e2e676d`. Read the map, decisions and code/policy rules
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

## Current slice — FORM-2 verified (2026-11-25)

`v3-slice-start` checked planning HEAD `4e2e676d` (advanced from `f800c584`).
Implementation started at `ed60335c`; unrelated untracked files match the
handoff. Sol Medium: active-generation IDs and suggestion encoding cross layers.

Added Sensor and Actuator purpose templates to `runtime/form_schema.py`,
derived from the Layer-2 environmental slots and core channel catalog. Added
`runtime/configuration_suggestions.py::template_prefill` and admin-only
`forms/template_prefill` in `adapters/ha/object_websocket.py`. The query uses
the suggestion HA snapshot and active-generation ids, applies only the chosen
rule, and returns suggestion fields without key, operation or fingerprint.
Missing or incompatible entities return `template_not_applicable`; unknown
template ids return `invalid_format`. Configured and dismissed entities remain
eligible. Updated focused tests and `CA4_RECONCILIATION.md`. Focused tests:
74 passed. Full gate: 5,910 passed, one skipped; Ruff format/check, mypy,
economy and diff check passed. An earlier delegated gate hit a transient Node
`SIGABRT` in two panel payload tests; both passed alone and in the final full
gate. CA4-208 coverage complete; CA4-215/S9 remains for FORM-3. Mutmut does
not apply (schema projection and query wiring, P-14). No live lab, deployment
or open spec question.

Spec digest: L8 §6.6 makes Sensor/Actuator purpose templates exactly the L2
§3.4 and §6.1 prefill rules, with picker filters and required decisions.
CA4-215 adds admin query `forms/template_prefill` over one HA entity; it does
not read dismissal or suppress configured entities. A rule miss or mismatched
template is `template_not_applicable`, unknown id `invalid_format`. Active
generation supplies taken ids; FORM-3 re-derives against pending adds and after
location choice (S9). L8 §6.6 also owns backend `FormSchema` fields, variants,
choices, defaults and advanced flags; schema is presentation only and staging
validates. CA4-212/213/214 schema-side rules are implemented in FORM-1.

CA4-215/S9, CA4-212/S7 and CA4-198 panel scenarios remain for FORM-3.
Exact next action: start FORM-3 in a new session with `v3-slice-start` after
the FORM-2 DCO commit. No deployment.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
