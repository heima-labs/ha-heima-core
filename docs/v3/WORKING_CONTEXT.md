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

- Implementation: branch `feat/v3-implementation`; frozen-history multi-instant
  block `47dc6c96` and composed semantic state generation/CA4-161 block
  `0da2432e` are committed. Exact Layer-4 upstream semantic consumer impact is
  verified in `f58422c4`; Layer-2/4 impact composition is committed as
  `827f54bd`. Multi-instant overflow-index/global-invalidation fixes are
  committed as `70cfc8e8`; both overflow cycle owners are corrected in
  `a9f46272`. Durable multi-instant readers are committed as `45657c4e`.
  A full Layer-4 semantic durable record with CA4-161 generation identity is
  committed as `1eda5709`. This slice adds its archive digest and strict
  storage read checks (`b0a2ec86`); typed Layer-4 archive restaging is
  committed as `afdeec22`. This slice preserves every Layer-3 SampleBinding
  anchor/feature/outcome source use (`f3269840`). This slice retains the exact
  state/event persistence kind in each resolved Layer-3 FactSlot (`b7789e0c`).
  The registered family gate for `NoOutcome` and live usage is committed as
  `f5e8155c`. This slice chains genuine Layer-2/4 archive restaging in dependency
  order. Latest full V3 suite: 4,612 passed (seed 3145); Ruff lint/format,
  mypy on 254 sources and two targeted pair mutants passed.
  No live HA test in this block.
  Canonical Actuator observation reports now pass through one cycle ingress
  connecting the normalizer, coordinator instant assignment and paired
  state/manual owner. Full V3 suite: 4,618 passed (seed 3145); focused suite
  after one test-only addition: 12 passed; four selected mutants killed;
  mypy on 255 V3 source files passed. HA provenance verification is still open.
  A registered HA Actuator read now validates finite core facets and admits
  unknown-origin channel observations through that cycle ingress. Full V3
  suite: 4,638 passed (seed 3145); four targeted reader mutants killed;
  Ruff lint/format and mypy on 256 V3 source files passed. No live HA test.
  CA4-162 staged Formula access now supplies ordered producer metadata and a
  frozen Topology view to validators, and hashes the canonical resolved plan
  into Fusion execution identity. Full V3 suite: 4,647 passed (seed 3145);
  four selected mutants killed; Ruff lint/format and mypy on 257 V3 sources
  passed. Solar core binding remains open.
  The physical-evidence core Formula is now registered and resolves staged
  Sensor admission/group into its canonical plan, with room/casa shape and
  corroborating-group threshold checks. Full V3 suite: 4,658 passed (seed
  3145); four selected mutants killed; mypy on 257 V3 sources passed.
  The solar-incidence core Formula now resolves the exact frozen Opening,
  orientation and fingerprint; geometry and irradiance modes preserve separate
  output units and the horizon gate. Full V3 suite: 4,674 passed (seed 3145);
  four selected mutants killed; Ruff lint/format and mypy on 258 sources passed.
  A single core Formula catalog factory now installs and freezes all four
  implemented entries. Full V3 suite: 4,676 passed (seed 3145); three selected
  mutants killed; Ruff lint/format and mypy on 259 sources passed.
  Unnamed Opening collisions with identical type/orientation and owner Room are
  now rejected by stable references. Full V3 suite: 4,678 passed (seed 3145);
  three selected mutants killed; Ruff lint/format and mypy on 259 sources passed.
  The solar Formula's resolved Opening is now verified through Fusion staging:
  selected orientation changes its execution fingerprint, unrelated Openings
  do not. Full V3 suite: 4,679 passed (seed 3145). No new source change.
  Core Sun Sensor definitions now supply exact `sun.sun` attribute paths,
  declared degree-to-radian conversion, bounds and 30-minute source age.
  Full V3 suite: 4,693 passed (seed 3145); four selected mutants killed;
  Ruff lint/format and mypy on 260 sources passed.
  The HA adapter now assesses both core Sun attributes from one captured
  `sun.sun` state, with independent Sensor availability and shared freshness.
  Full V3 suite: 4,703 passed (seed 3145); four selected mutants killed;
  Ruff lint/format and mypy on 260 sources passed. No live HA test.
  Opening staging and rendering now share one `en`/`it` label source, using
  stable `room_id` collision references and live effective HA area names only
  at render time. Full V3 suite: 4,712 passed (seed 3145); five selected
  mutants killed; Ruff lint/format and mypy on 261 sources passed.
  Solar Fusion candidates now add the exact core Sun Sensor pair with the
  current unit converter; their execution identity includes the HA observer
  location fingerprint. Archive restage rejects changed location identity.
  Focused: 11 passed; full V3 suite: 4,723 passed (seed 3145); three
  selected mutants killed; Ruff lint/format and mypy on 261 sources passed.
  The HA adapter now captures the Sun observer's latitude, longitude and
  elevation into a canonical location fingerprint. Focused: 14 passed;
  full V3 suite: 4,737 passed (seed 3145); three selected mutants killed;
  Ruff lint/format and mypy on 262 sources passed.
  A specialized HA Sun pair admission now fences both producers to one cycle,
  reads one Sun state, and emits unavailable facts on observer-location drift.
  Focused: 9 passed; full V3 suite: 4,746 passed (seed 3145); four selected
  mutants killed; Ruff lint/format and mypy on 263 sources passed.
  Sun cycle binding now verifies candidate Layer-2 manifest identity, staged
  HA observer identity and both Sensor execution fingerprints before binding
  the two prepared ports. Focused: 12 passed; full V3 suite: 4,749 passed
  (seed 3145); seven selected mutants killed; Ruff lint/format and mypy on
  263 sources passed.
  Layer-2 Sensor registrations now derive exact state claims and source
  execution fingerprints from the candidate, including generated Sun Sensors.
  Focused: 4 passed; full V3 suite: 4,753 passed (seed 3145); three selected
  mutants killed; Ruff lint/format and mypy on 264 sources passed.
  Layer-2 Fusion registrations now derive variable-route analyzer sources
  from exact staged claims, stable Fusion IDs and execution fingerprints.
  Focused: 4 passed; full V3 suite: 4,757 passed (seed 3145); three selected
  mutants killed; Ruff lint/format and mypy on 265 sources passed.
  The solar candidate-to-cycle test now uses the real Sensor and Fusion source
  registration builders in one prepared generation. Focused: 12 passed;
  full V3 suite: 4,757 passed (seed 3145); seven selected mutants killed;
  Ruff lint/format and mypy on 265 sources passed.
- Planning (read only): `../ha-heima-component-v3-planning`, branch `feat/v3-planning`,
  HEAD `0a13116b` (CA4-162 `38f75c07`, CA4-163 `0a13116b`). Implementation
  reconciliation now includes CA4-161/162/163, with remaining C1 acceptance noted in
  `CA4_RECONCILIATION.md`.
- Plan position (`DEVELOPMENT_PLAN.md`):
  - A1: mechanism in place; final acceptance waits for C3/D1 (complete producer inventory).
  - A2: complete to Layer 0 spec (2026-10-20). A3: mechanism closed (2026-10-21).
  - A4: mechanisms complete in isolation (2026-10-23, `testing/A4_MECHANISM_CLOSURE.md`).
  - B1: real HA Sensor/calendar ingress verified in the isolated lab; not yet bound to an
    active generation.
  - **C1 in progress**: Layer-2 registry generation, impact/fingerprints, archive restage,
    supported Layer-4 semantic fingerprints and a staged Layer-2/4 state producer union
    are built; composed generation activation is not.
  - C2, C3, D1, D2: not started.

## Current slice — ready for next C1 block

The real Sensor/Fusion source registration path is verified in
`testing/C1_SOLAR_SOURCE_REGISTRATION_INTEROP.md`. The composed lifecycle still needs the remaining Layer-2
registration set, a core Formula catalog and owner installation at activation.
CA4-163's Reaction catalog and
descriptor-label/subject rendering remain open
(`clarifications/CA4-163_TRANSLATION_SOURCE.md`).

## Next action

1. Build the remaining Layer-2 producer registrations and connect the core
   Formula factory and prepared Sun pair owner to the composed lifecycle with
   trusted HA observer-location snapshot capture. Continue
   Layer-5 Reaction catalog/locale support for CA4-163 when its real stager exists.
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
- Reaction composed-name collisions need the real Layer-5 catalog, descriptor
  labels and subject effective-name renderer; see
  `clarifications/CA4-163_TRANSLATION_SOURCE.md`.
- Mass eviction latency: accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04).
- CT-4 release gate: automatic comfort-trajectory action needs frozen numerical
  calibration and reproducible evidence before release (phase D).

## Open decisions

CA4-163 Reaction descriptor labels have no specified translation source in
Layer 5's registered descriptor contract. The exact question is recorded in
`clarifications/CA4-163_TRANSLATION_SOURCE.md`; Opening behavior is settled.

## Recently completed (newest first)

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
- Solar candidate pair and observer identity
  (`testing/C1_CORE_SUN_CANDIDATE_INTEGRATION.md`).
- HA Sun pair read from one captured state (`testing/C1_HA_SOLAR_PAIR_READ.md`).
- Core Sun Sensor definitions (`testing/C1_CORE_SUN_SENSOR_DEFINITIONS.md`).
- Solar Fusion fingerprint integration test
  (`testing/C1_SOLAR_INCIDENCE_FORMULA_BINDING.md`).
