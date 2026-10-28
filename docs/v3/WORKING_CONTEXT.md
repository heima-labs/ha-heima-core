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

## Verified state — 2026-10-28

- Implementation: `feat/v3-implementation`, latest completed code commit `4e8a6234`; CA4-164 docs commit `eb4d2fe0`.
  Last full V3 suite: 4,783 passed (seed 3145); Ruff lint/format and mypy
  on 267 sources passed. No live HA test in the latest C1 slices.
- A2 is complete to Layer 0; A4 mechanisms are verified in isolation. C1
  has Layer-2 registry generation, typed impact/fingerprints, archive restage,
  supported Layer-4 semantic state generation, and a staged Layer-2/4 source
  union. Composed activation and complete consumer bindings remain open.
- The four implemented core Formula entries include weighted physical evidence
  and solar incidence. The solar validator uses the frozen Opening/orientation;
  its generated Sun pair has candidate and cycle fingerprints, one HA read,
  trusted observer-location identity, and real Sensor/Fusion registrations.
  Latest evidence: `testing/C1_SOLAR_SOURCE_REGISTRATION_INTEROP.md`.
- Opening composed names have stable Room collision references and effective
  names at render time. Reaction presentation awaits its real Layer-5 catalog.
- Planning (read only): `../ha-heima-component-v3-planning`, branch
  `feat/v3-planning`, HEAD `3d961e32`. CA4-164 resolves the Reaction descriptor
  label source; reconciliation is in `CA4_RECONCILIATION.md`.
- Plan position (`DEVELOPMENT_PLAN.md`): A1 acceptance waits for C3/D1;
  A2 complete; A3 mechanism closed; A4 isolated mechanisms complete; B1 real
  HA Sensor/calendar ingress lab-verified, not active-generation bound; C1 in
  progress; C2/C3/D1/D2 not started.

## Current slice — Reaction composed presentation

The pure CA4-163/164 path takes validated core descriptor labels, compares
composed names by translated label plus canonical subject `LocationKey`, and
renders with the subject's current effective name or a valid explicit name.
The actual Layer-5 catalog-wide collision check and presentation-only upgrade
diagnostics still need the real catalog owner. Evidence:
`testing/C1_REACTION_COMPOSED_PRESENTATION.md`; focused 8 passed, full V3
4,783 passed, seed 3145; four targeted mutants killed, Ruff lint/format and
mypy on 267 sources passed. No live HA test.

## Next action

1. Build the remaining Layer-2 producer registrations and connect the core
   Formula factory and prepared Sun pair owner to the composed lifecycle with
   trusted HA observer-location snapshot capture. Continue
   Layer-5 Reaction catalog/locale support for CA4-163/164 when its real stager exists.
2. Stage the remaining validated Layer-3–7 consumer bindings needed for composed
   impact, including Layer-4 signal/previous-cycle support when its real stager
   exists. Complete Layer-3 family admission, then promote its resolved source
   uses to validated consumer bindings. Bind genuine Layer-2–6 records to one
   durable manifest and cycle-boundary activation. Wire the Layer-4 archive
   restaging pair into bootstrap, then handle code-upgrade invalidations and diagnostics
   (CA4-157/158/161). The plan labels these dependencies C2/C3.
3. Connect authenticated direct-command/physical-control provenance to the
   registered HA Actuator channel ingress. Review remaining Layer 0 §3.5 timing
   paths against live HA intake.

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

None. CA4-164 closed the descriptor-label source question.

## Recently completed (newest first)

- Reaction composed collision key and effective-subject rendering (`testing/C1_REACTION_COMPOSED_PRESENTATION.md`).
- CA4-164 core descriptor-label resource validator (`testing/C1_CA4_164_CORE_LABEL_RESOURCES.md`).
- CA4-164 Reaction label-source clarification and reconciliation (`testing/C1_CA4_164_RECONCILIATION.md`).
- Solar Sensor/Fusion source registration interoperability
  (`testing/C1_SOLAR_SOURCE_REGISTRATION_INTEROP.md`).
- Layer-2 Fusion source registrations
  (`testing/C1_LAYER2_FUSION_SOURCE_REGISTRATIONS.md`).
- Layer-2 Sensor source registrations
  (`testing/C1_LAYER2_SENSOR_SOURCE_REGISTRATIONS.md`).
- Sun candidate-to-cycle binding (`testing/C1_SOLAR_CANDIDATE_CYCLE_BINDING.md`).
- HA Sun pair cycle admission (`testing/C1_HA_SOLAR_PAIR_ADMISSION.md`).
- HA Sun observer-location fingerprint
  (`testing/C1_HA_SOLAR_OBSERVER_LOCATION.md`).
- HA Sun pair read from one captured state (`testing/C1_HA_SOLAR_PAIR_READ.md`).
