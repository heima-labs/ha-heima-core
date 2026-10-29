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

- Implementation: `feat/v3-implementation`, I1a session and I1b first-start
  object queries wired. Last full V3 suite: 4,478 passed (seed 3145);
  Ruff lint/format and mypy on 270 sources passed. I1 lab acceptance is pending.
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
  `feat/v3-planning`, HEAD `4d89c24f`. CA4-167 fixes the first-install base
  and object-query results; reconciliation is in `CA4_RECONCILIATION.md`.
- Plan position (`DEVELOPMENT_PLAN.md`): A1 acceptance waits for C3/D1;
  A2 complete; A3 mechanism closed; A4 isolated mechanisms complete; B1 real
  HA Sensor/calendar ingress lab-verified, not active-generation bound. From
  2026-10-28 the order is P-16: I1 → I2 → I3 → I4 (C2 dissolved into these steps).

## Current slice — I1e restart restaging and active object queries (P-16)

I1 is split into the following commits. The count starts at 139 test-only-reachable
V3 modules (`scripts/v3_code_economy.py`); every commit records before and after.
Each slice consumes the listed existing modules through a production path, and
new modules are introduced only where that path uses them:

1. **I1a — completed locally, lab pending I1f:** websocket registration and
   `session`. The HA entry point consumes
   `adapters/ha/startup.py` and a new websocket adapter. The adapter is called
   by HA websocket registration and resolves the authenticated HA user and admin
   role for each request; no client-supplied role is trusted.
2. **I1b — first-start `objects/list|get` completed locally:** the websocket
   adapter returns empty/not-found with `composed_generation_id=None` and
   rejects a non-admin before reaching the runtime. A stored but unrestaged
   manifest returns `not_ready`; active-generation object projection joins
   I1e once the validated pointer exists.
3. **I1c1 — Room `validate_edit`:** the HA websocket command consumes the
   existing `runtime/room_staging.py` stager against an HA area snapshot. This
   is the first-start Room add path; the command is admin-gated.
4. **I1c2a — completed locally:** the Room validator consumes a
   complete candidate builder that accepts one canonical set of Room, Opening,
   mapping Sensor and binary light Actuator additions. It uses
   `runtime/core_formula_bootstrap.py`, `runtime/registry_candidate.py` and
   `adapters/ha/sensor_unit_snapshot.py`; the actual Layer-2 stagers validate
   cross-edit references against one frozen HA snapshot.
5. **I1c2b — completed locally:** the admin command accepts
   the target edit and the complete first-start change set, then stages the
   candidate so Room, Opening, Sensor and Actuator references resolve together.
   Validation errors carry the requested object's reference.
6. **I1c3 — completed locally:** the admin websocket stages the five-layer composition
   without a write. It consumes `runtime/composed_semantic_state_generation.py`,
   the Layer-2 fixed/variable producer registrations, Layer-4 empty semantic
   staging, and canonical empty Layer-3/5/6 staging. The impact record and
   field-level add diffs are returned to the caller.
7. **I1d — completed locally:** the admin websocket restages the candidate against a fresh
   HA snapshot, verifies the reviewed fingerprint, and commits the five records
   through `storage/composed_generation_writer.py` and the serialized startup
   writer. SQL checks the base inside the transaction. In I1 there is no active
   evaluation cycle; the committed pointer installs at the idle event-loop
   boundary after durable completion. An exact in-process operation retry
   returns its first result.
8. **I1e — restart reload and active queries:** after HA starts, startup
   consumes `storage/restage_layer2_layer4_pair.py` and the Layer-2 archive
   restagers with fresh HA snapshots. Empty Layer-3/5/6 archives must match
   their canonical staged records. The five regenerated layer records and
   prepared producer manifest must match the stored composition before the
   pointer installs. `objects/list|get` read that active pointer, never raw
   stored bytes.
9. **I1f — isolated HA V3 lab:** a websocket lab script exercises admin and
   non-admin calls, room/motion Sensor/light Actuator preview and apply,
   stale base and fingerprint rejection, and restart `objects/get` identity.

I2 starts only after I1f passes; stop then for the developer check. CA4-167
settled the first-install manifest/base contract in planning `4d89c24f`;
`clarifications/I1_FIRST_INSTALL_BASE.md` is closed. A stale base rejects even
when impact is empty. Lab users and tokens are confined to the isolated HA V3
instance and never enter git, logs or commit evidence.

## Next action

**I1 — composed first start via websocket.** Read the I1 section of `DEVELOPMENT_PLAN.md`
and the spec sections it cites (Layer 0 §4.7; Layer 8 §4, §6.2–6.4, §11, §13; Layer 2 §2.5).
Then:

1. Write the I1 slice breakdown in "Current slice" before coding. For each slice, list
   the existing modules it brings into production (from the classification report's C3
   group and the Layer-2 stagers) and any new module with its consumer (P-13). Keep the
   slices small; each one ends with a commit. A suggested order: (a) websocket registration,
   `session` and admin resolution; (b) `objects/list|get` over the active (possibly absent)
   generation; (c) `change_set/validate_edit` and `preview` with Layer-2 staging and
   real empty Layer 3–6 generations; (d) `apply` with CAS, atomic manifest commit and
   cycle-boundary activation; (e) restart reload; (f) the lab script and the lab run.
2. If integrating an existing module needs a change to its interface, change the
   module; do not wrap it. If the spec does not say how a fresh install with no manifest
   behaves (for example what `objects/list` returns, or the base generation of the first
   apply), write a clarification and stop that part.
3. Report the test-only-reachable module count before and after each slice in the commit
   message.

Do not start I2 before I1's lab acceptance passes; then stop for a developer check.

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

- I1b first-start object queries and admin gate (active query pending I1e).
- CA4-167 first-install base reconciliation and stale empty-impact SQL regression.
- I1a websocket registration and authenticated session (lab acceptance pending I1f).
- CA4-166 Actuator channel-state provenance (`433bc9f4` planning).
- P-13 consumer classification (`testing/CODE_ECONOMY_CLASSIFICATION_20261028.md`).
- C-04 shared test builders (`11d11ab3`).
- P-12 HA adapters (`testing/CODE_REVIEW_P12_HA_ADAPTERS.md`).
- P-12 contracts (`testing/CODE_REVIEW_P12_CONTRACTS.md`).
- P-12 storage (`testing/CODE_REVIEW_P12_STORAGE.md`).
- P-12 runtime pass D (`testing/CODE_REVIEW_P12_RUNTIME_PASS_D.md`).
