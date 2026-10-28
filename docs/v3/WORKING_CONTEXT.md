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
- Planning (read only): `../ha-heima-component-v3-planning`, branch `feat/v3-planning`,
  HEAD `c9a4dd8a` (handoff restructure; CA4-161 is `eeeac8e5`). Implementation
  reconciliation now includes CA4-161, with remaining C1 acceptance noted in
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

Registered HA Actuator channel read is verified in
`testing/C1_HA_ACTUATOR_CHANNEL_READ.md`. The Layer-2 registry still needs to
publish finite core facet contracts in its composed generation, and authentic
direct-command/physical-control provenance remains separate. No generic HA
state change is manual evidence.

## Next action

1. Stage the remaining validated Layer-3–7 consumer bindings needed for composed
   impact, including Layer-4 signal/previous-cycle support when its real stager
   exists. Complete Layer-3 family admission, then promote its resolved source
   uses to validated consumer bindings. Bind genuine Layer-2–6 records to one
   durable manifest and cycle-boundary activation. Wire the Layer-4 archive
   restaging pair into bootstrap, then handle code-upgrade invalidations and diagnostics
   (CA4-157/158/161). The plan labels these dependencies C2/C3.
2. Connect authenticated HA/manual ingress to the existing
   `ActuatorObservationCycleOwner` (its pair already enters one cycle batch).
   Review remaining Layer 0 §3.5 timing paths against live HA intake.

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
- Opening effective-name collisions with composed locale fallback names need a
  renderer/locale source before the check is complete.
- Mass eviction latency: accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04).
- CT-4 release gate: automatic comfort-trajectory action needs frozen numerical
  calibration and reproducible evidence before release (phase D).

## Open decisions

Pending developer clarification: Layer 2 §5.3/CA4-153 fixes a four-argument
`validate_binding(rule, strategy, compiled, input_contracts)`, while the
`physical_evidence.weighted_evidence` validator must resolve `admission` and
`correlation_group` from the staged Sensor inventory, absent from those arguments.
Asked whether the spec should pass that immutable inventory explicitly or
authorize a candidate-bound closure. Do not implement this binding until resolved.

Pending developer clarification: Layer 2 §2.7 uses the Room in composed
Opening fallback names but does not say whether that is the live effective
Room name or its stable id. Asked whether to use effective Room names and
re-evaluate locale collision checks on HA name changes, or use stable ids.

## Recently completed (newest first)

- Registered HA Actuator channel read (`testing/C1_HA_ACTUATOR_CHANNEL_READ.md`).
- Canonical Actuator observation cycle ingress
  (`testing/C1_ACTUATOR_CANONICAL_CYCLE_INGRESS.md`).
- Genuine Layer-2/4 archive restaging pair (`testing/C1_LAYER2_LAYER4_ARCHIVE_PAIR.md`).
- Registered Layer-3 family binding gate (`testing/C1_LEARNING_FAMILY_BINDING_GATE.md`).
- Layer-3 resolved FactSlot persistence kind
  (`testing/C1_LAYER3_RESOLVED_SOURCE_KIND.md`).
- Layer-3 SampleBinding exact source-use extraction
  (`testing/C1_LAYER3_SAMPLE_SOURCE_USES.md`).
- Typed Layer-4 archive restage against current inputs/core versions
  (`testing/C1_LAYER4_ARCHIVE_RESTAGE.md`).
- Layer-4 archive digest and read-side identity checks
  (`testing/C1_LAYER4_ARCHIVE_INTEGRITY.md`).
- Full Layer-4 semantic durable record (`testing/C1_LAYER4_DURABLE_RECORD.md`).
- Multi-instant durable history, retention and baseline readers
  (`testing/C1_MULTI_INSTANT_DURABLE_READERS.md`).
