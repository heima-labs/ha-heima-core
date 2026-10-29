# V3 implementation working context

Current state only. This file is **overwritten**, not appended: keep it under ~200 lines.
Per-slice detail belongs in its evidence record (`testing/` at the repository root for
recent C1 work, `docs/v3/testing/` for earlier blocks). Approved implementation decisions
live in `IMPLEMENTATION_DECISIONS.md`; CA4 alignment status in `CA4_RECONCILIATION.md`;
phase plan and acceptance criteria in `DEVELOPMENT_PLAN.md`. The full history up to
2026-10-27 is in `archive/WORKING_CONTEXT_2026-10-13_to_2026-10-27.md` — read it only to
answer a specific historical question, never as bootstrap.

## How to update (end of every slice, before yielding on unfinished work)

1. Rewrite "Verified state" and "Current slice" in place; do not add a new dated section.
2. Move a finished slice to one line in "Recently completed" (drop the oldest beyond 10;
   Git and evidence records keep the detail).
3. A developer-approved implementation decision goes to `IMPLEMENTATION_DECISIONS.md`;
   a question awaiting the developer goes under "Open decisions".
4. Never claim a test ran when it did not; say "not run".

## Verified state — 2026-10-29

- Implementation: `feat/v3-implementation`, I1a–I1f complete and accepted in the
  isolated HA V3 lab on port 18823; the developer approved I1. The full V3
  suite passed after consolidation 1: 4,498 tests (seed 3145). Ruff lint/format,
  mypy on 277 sources and the before/after restart lab phases passed. Both lab users'
  test tokens were revoked. Evidence: `testing/I1_LAB_ACCEPTANCE.md`.
- A2 is complete to Layer 0; A4 mechanisms are verified in isolation. C1
  has Layer-2 registry generation, typed impact/fingerprints, archive restage,
  supported Layer-4 semantic state generation, a staged Layer-2/4 source union,
  and I1 first-start composed activation. Complete consumer bindings remain open.
- The four implemented core Formula entries include weighted physical evidence
  and solar incidence. The solar validator uses the frozen Opening/orientation;
  its generated Sun pair has candidate and cycle fingerprints, one HA read,
  trusted observer-location identity, and real Sensor/Fusion registrations.
  Latest evidence: `testing/C1_SOLAR_SOURCE_REGISTRATION_INTEROP.md`.
- Opening composed names have stable Room collision references and effective
  names at render time. Reaction presentation awaits its real Layer-5 catalog.
- Planning (read only): `../ha-heima-component-v3-planning`, branch
  `feat/v3-planning`, HEAD `4d89c24f`. CA4-167 fixes the first-install base
  and object-query results; reconciliation is in `CA4_RECONCILIATION.md`.
- Plan position (`DEVELOPMENT_PLAN.md`): A1 acceptance waits for C3/D1;
  A2 complete; A3 mechanism closed; A4 isolated mechanisms complete; B1 real
  HA Sensor/calendar ingress lab-verified, not active-generation bound. From
  2026-10-28 the order is P-16: I1 → I2 → I3 → I4 (C2 dissolved into these steps).

## Current slice — I1 consolidation 1/3 completed; I2 follows

The developer approved I1. Before I2, consolidate it in three separate commits:

1. **I1 consolidation 1 — mutation review:** completed. Mutmut covered the HA
   admin command wrappers and the base/impact review comparisons, with focused
   regressions for an SQL base mismatch and the admin apply/retry path. Evidence:
   `testing/I1_CONSOLIDATION_MUTMUT.md`. Test-only-reachable modules: 115 → 115.
2. **I1 consolidation 2 — runtime change-set path:** next. Move decoding and
   staging from `adapters/ha/first_start_change_set.py` and
   `first_start_preview.py` into `runtime/`; HA adapters keep only HA snapshot
   extraction. Preserve first-install behavior and tests; no replace/remove or
   non-null base support yet. One commit.
3. **I1 consolidation 3 — core channel bindings:** inspect Layer 2 §6. If its
   core catalog is closed, consume it in place of
   `FIRST_START_CORE_CHANNEL_BINDINGS`; otherwise keep the constant and record
   why in the commit. One commit.

Then write the I2 slice breakdown here before I2 code. Follow I2 in
`DEVELOPMENT_PLAN.md`; stop after isolated HA V3 laboratory acceptance.

## Next action

Perform consolidation 2. Read only the needed Layer 0 §4.7, Layer 8 §6 and
Layer 2 §2.5 sections and direct dependencies, then move the one change-set
path to `runtime/`. Run same-behavior tests, Ruff and mypy, commit with DCO
sign-off and test-only-reachable count before/after. Do not start I2 before
consolidation 3 is committed and its slice breakdown is written here.

## Known open work and limitations (not decisions)

- Trusted HA freshness proof and exhaustive gap reporters (process interruption,
  source age, queue overflow) are not wired; hot history cannot be certified complete.
- Layer-3–7 validated consumer-binding exports do not exist yet; Layer-3
  source-use extraction is only a prerequisite
  (`testing/C1_CONSUMER_BINDING_READINESS.md`).
- Full CA4-161 Layer-4 acceptance still needs explicit signal-slot definitions,
  zone membership, a valid previous-cycle/parameter-bearing kind and bootstrap
  upgrade impact. Current stagers reject unsupported shapes.
- Calendar archive code-upgrade invalidation still needs composed bootstrap staging
  and diagnostic ownership (CA4-157/158).
- `NoOutcome` has a registered family gate, but no full learning-type registry
  or admitted learner instance uses it yet.
- Reaction composed-name collisions need the real Layer-5 catalog, core label
  resources and subject effective-name renderer (CA4-163/164).
- Mass eviction latency: accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04).
- CT-4 release gate: automatic comfort-trajectory action needs frozen numerical
  calibration and reproducible evidence before release (phase D).

## Open decisions

None. The scope discussion closed with P-16; first-install base with CA4-167.

## Recently completed (newest first)

- I1 consolidation 1: mutmut review of admin wrappers and apply base/impact checks (115 → 115).
- I1f isolated HA V3 lab acceptance and active Sensor query fix (115 → 115).
- I1e restart restaging and active object queries (127 → 115).
- I1d atomic first-install apply and active pointer (128 → 127).
- I1c3 five-layer preview (133 → 128).
- I1c2b complete candidate validate_edit (133 → 133).
- I1c2a first-start Layer-2 candidate (139 → 133).
- I1c1 Room validate_edit (139 → 139).
- I1b first-start object queries and admin gate (139 → 139).
- CA4-167 first-install base reconciliation and stale empty-impact SQL regression.
