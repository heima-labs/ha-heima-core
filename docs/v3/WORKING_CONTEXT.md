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

## Verified state — 2026-10-30

- Implementation: `feat/v3-implementation`, I1a–I1f complete and accepted in the
  isolated HA V3 lab on port 18823; the developer approved I1. I2a–I2e are
  complete and I2 is accepted in the isolated lab. I3a–I3c are complete and
  I3 is accepted in the isolated lab: independent room/casa motion produced
  physical and semantic occupancy, then one observed casa departure after
  the configured 120-second false dwell. Restart restaging returned both
  scopes to absent without duplicating the episode. The full V3
  suite passed after I3b: 4,543 tests. Ruff on changed files and mypy on 282
  sources passed. The isolated HA V3 lab persisted initial motion Sensor and
  Actuator channel-state facts after restart. Both I1 lab users' test tokens
  remain revoked. Evidence: `testing/I1_LAB_ACCEPTANCE.md`,
  `testing/I2A_ACTIVE_SENSOR_CYCLE.md`, `testing/I2B_ACTUATOR_CHANNEL_CYCLE.md`,
  `testing/I2C_FUSION_ACTIVE_CYCLE.md`,
  `testing/I2D1_PROCESS_AND_CLOCK_GAPS.md`,
  `testing/I2D2_ACTIVE_QUEUE_OVERFLOW.md`,
  `testing/I2D3D_PROGRESSIVE_BASELINES.md`, `testing/I2E_LAB_ACCEPTANCE.md`.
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

## Current slice — I3 occupancy integration

I1 and its three consolidation commits are complete. I2 uses the staged active
generation from I1 and the existing Layer-0/2 mechanisms. Follow this order,
one complete vertical slice per commit; report test-only-reachable modules
before and after in every commit message:

1. **I2a — active Sensor cycle:** completed. One HA state-event/initial-snapshot intake
   against the active generation; use the shared cycle clock, staged Sensor
   reader/assessment, runner and durable batch. A motion fact persisted through
   the production entry point in the isolated HA V3 lab. Read membership stays
   pinned per cycle. Evidence: `testing/I2A_ACTIVE_SENSOR_CYCLE.md`.
   Test-only-reachable modules: 115 → 92.
2. **I2b — Actuator channel cycle:** completed. The same active cycle reads
   frozen Actuator bindings, normalizes light edges, and persists
   `actuator.channel_state.*` with CA4-166 provenance. Initial HA lab state
   persisted; focused behavior tests cover changed, unavailable and unchanged
   observations. Evidence: `testing/I2B_ACTUATOR_CHANNEL_CYCLE.md`.
   Test-only-reachable modules: 92 → 84.
3. **I2c — Fusion and cycle scheduling:** completed. A nonempty staged Direct
   Fusion candidate produces a derived fact after Sensor intake in the same
   durable cycle. An elapsed deadline runs a targeted cycle without an HA
   read. The I1 lab manifest's empty Fusion DAG remains valid. Evidence:
   `testing/I2C_FUSION_ACTIVE_CYCLE.md`. Test-only-reachable modules: 84 → 73.
4. **I2d — continuity, retry and restart:** split at the durable accounting
   boundaries, one commit per part. **I2d1 complete:** exact Sensor/Actuator
   intake closes the process interruption after the matched cycle receipt;
   clock boundaries are durably settled, and a restart opens a new gap.
   Evidence: `testing/I2D1_PROCESS_AND_CLOCK_GAPS.md` (73 → 73).
   **I2d2 complete:** active writer persists a global overflow opening and
   later extension with exact accounting; a lost cycle marker cannot close
   the process gap. Evidence: `testing/I2D2_ACTIVE_QUEUE_OVERFLOW.md`
   (73 → 71). **I2d3a complete:** an acknowledged global loss closes only
   after a later fresh intake and complete accounted append boundary, with
   exact SQLite closure receipt (71 → 70). **I2d3b complete:** an open global
   epoch and monotonic cycle ID floor survive restart; a fresh cycle closes
   the original epoch and a later overflow opens a distinct one (70 → 70).
   **I2d3c complete:** failed fact and clock-gap writes retry their retained
   original before new intake; the system 60-second clock/watermark recurrence
   uses the serialized writer and complete producer accounting (70 → 70).
   **I2d3d complete:** one progressive Sensor, Actuator or Fusion baseline
   reassertion per fresh cycle after global invalidation; changed facts seed
   directly, SQLite restores committed seed progress, and capacity refusal
   waits without eviction (70 → 70). No staged active producer declares a
   source-age gate. Evidence: `testing/I2D3D_PROGRESSIVE_BASELINES.md`.
5. **I2e — isolated HA V3 acceptance complete:** virtual HA movement and light
   edges persisted `False → True → False` with CA4-166 provenance. A second
   restart opened and closed a new process interruption after complete intake.
   Evidence: `testing/I2E_LAB_ACCEPTANCE.md` (70 → 70). Stop before I3.

The 2026-10-30 I2 review consolidation has focused persistence and cancellation
regressions, the P-15 guard baseline at 672, and complete lab Actuator provenance.
Test-only-reachable modules remain 70. The review accepted I2 and authorized I3.

I3 follows Layer 4 §9.1–§9.2 and Layer 0 §4.7. The existing I1 composition has
no physical Fusion rules or Layer-4 resolver definitions; both must be staged
from the same candidate before activation. Work in this order, one vertical
slice per commit, with the test-only-reachable module count before and after
in every commit message:

1. **I3a — room occupancy complete:** admit an explicitly configured room physical
   evidence Fusion in the supported change set, stage its matching core
   `room_occupancy` definition and version in the composed generation, and
   evaluate/persist `occupancy@room` after the Layer-2 barrier in the active
   cycle. Exercise fast-on, Layer-2 slow-off, unavailable, restart restaging,
   and rejection of missing or incompatible lower claims. The first-install
   decoder, composed Layer-4 candidate, active cycle, durable queue, and
   restart restage are connected. Focused tests cover the physical-to-semantic
   transition, delayed exit, unavailable state, missing input and restart.
   Full V3 suite: 4,540 passed. Test-only-reachable modules: 70 → 70.
2. **I3b — casa occupancy complete:** admit independently scoped casa physical evidence,
   stage its matching `casa_occupancy` definition in that same path, and
   evaluate/persist `occupancy@casa` in the active cycle. The core casa
   transition adapter emits claimed `departure`/`return` occurrences and
   distinguishes contiguous changes from a resolved gap. Tests verify the
   separate room/casa states, unavailable return and restart restaging.
   Full V3 suite: 4,543 passed. Test-only-reachable modules: 70 → 70.
3. **I3c — isolated HA acceptance complete:** installed an I3 composition in the
   isolated HA V3 lab, drove independent room/casa entry and exit, and verified
   both semantic facts, the 120-second Layer-2 false dwell, provenance and one
   observed casa departure episode in SQLite. Restart restaging produced no
   duplicate episode. Evidence is in the I3c commit message (70 → 70).

The I4 core channel catalog awaits a planning CA4; I3 must not extend
`FIRST_START_CORE_CHANNEL_BINDINGS` or choose channel names.

At each slice, read the owning planning contract sections and direct consumed
dependencies before implementation; do not add an unused generic mechanism.

## Next action

I3 is accepted in the isolated HA V3 lab. Stop before I4. Planning must define
the I4 core channel catalog in a CA4 before implementation chooses channel
names or extends `FIRST_START_CORE_CHANNEL_BINDINGS`.

## Known open work and limitations (not decisions)

- The active HA cycle closes process interruptions after complete durable
  intake, runs the periodic clock, closes acknowledged global overflow and
  progressively restores baselines. Source-age expiry has no staged active
  consumer yet; hot history cannot yet be certified complete for one.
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
- I4 core channel names await the planning CA4. Do not extend
  `FIRST_START_CORE_CHANNEL_BINDINGS` or choose names in implementation.
- Mass eviction latency: accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04).
- CT-4 release gate: automatic comfort-trajectory action needs frozen numerical
  calibration and reproducible evidence before release (phase D).

## Open decisions

None. The scope discussion closed with P-16; first-install base with CA4-167.

## Recently completed (newest first)

- I3c: isolated HA V3 room/casa entry, delayed exit and restart acceptance (70 → 70).
- I3b: casa occupancy and transition episodes share the active durable cycle (70 → 70).
- I3a: room physical Fusion stages and runs room occupancy in the durable cycle (70 → 70).
- I2 review consolidation: guard ratchet, persistence mutmut and full lab provenance (70 → 70).
- I2e: isolated HA V3 movement, light and restart acceptance (70 → 70).
- I2d3d: progressive Sensor, Actuator, Fusion baseline recovery (70 → 70).
- I2d3c: retry retained writes and periodic continuity clock (70 → 70).
- I2d3b: restore open global epoch and cycle floor after restart (70 → 70).
- I2d3a: close acknowledged global loss after fresh intake (71 → 70).
- I2d2: active queue persists global overflow and keeps loss open (73 → 71).
