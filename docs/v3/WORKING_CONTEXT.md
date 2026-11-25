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

## Current slice — INFO-1 complete (2026-11-25)

`v3-slice-start` checked planning HEAD `36d2b77d`; Git matched the FORM-3b3
handoff. INFO-1 MT0–MT5 add translated template failure reasons, a build
fingerprint and optional build record, disk rehash on Info, an admin
`system/info` query, the session bundle id, the outdated-panel banner and the
System Info view. Changed code is in the HA adapter/storage, frontend source,
bundle, locales and build script; focused Python/Node tests and
`testing/info1_ca4_206.md` record evidence. `CA4_RECONCILIATION.md` records
INFO-1 implementation with S8 deferred. Preserve unrelated untracked
`audit.json`, `audit_home.json`, and `docs/assets/heima-avatar-kit/`.

`npm test`: 67 passed; `npm run build` passed. CA4-206 gate: 5,923 passed,
one skipped; Ruff format/check, mypy (336 files), code economy and diff check
passed. Coverage is informational: S3, S4 and S10 are Node-tested; S8 waits
for §14.1 download. Mutmut did not complete: its baseline failed in an
unrelated active-cycle test, including after refreshing the test copy; see
the evidence record. No live lab or deployment.

Spec digest: L8 §12 requires translation keys for error messages; §6.6
`template_not_applicable` carries a reason. L8 §14.2 owns `system/info`, admin
only, and its `versions` section: loaded package fingerprint, optional source
revision, served and loaded panel ids, core/HA/Python versions, process start
and uptime, last System commit, active generation, persisted schemas and Layer 0
§4.7 code-upgrade versions. Disk rehash on each Info query determines
`restart_required`; it changes no health state. L8 §13 session carries the served
panel id for every role. L8 §5.2 orders the outdated-panel banner below error
and unreachable states. CA4-206 S8 waits for §14.1 diagnostics download.

Open spec questions: none. Exact next action: with developer authorization,
perform Deployment D2's fresh home-copy restart test and deployment in a new
session. No deployment occurred in INFO-1.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` post-I7 D2 and `D2_MICROTASKS.md` own the current order.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
