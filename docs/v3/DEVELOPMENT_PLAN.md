# Heima V3 — development plan by dependency

## Inverted configuration (CA4-254..259)

Approved 2026-12-20: GP-1 (CA4-259 descriptor goal presets and resolved goal drafts),
then CA4-254, CA4-255, CA4-256, CA4-257, CA4-258, then GP-2
(goal-preset cards of the confirmation page).
Goal preset registration (`reaction_descriptors.py` `__post_init__`) checks the trigger and the `power` parameters directly; move it to the routine staging validators when a preset with another trigger or translation entry is added (L5 §3 Goal presets).

### CA4-254 sub-slices (approved 2026-12-20)

CA4-254 alone derives nothing (review S19), so its mechanisms would have no production consumer
(P-13). The first consumer is the Room derivation of CA4-255 (Layer 2 §2.6), with
`DerivationAnswer` (Layer 2 §2.11, CA4-256) for the Room fields only. CA4-255 then keeps the
Person derivation and its Layer-6 recipients; CA4-256 extends `DerivationAnswer` to Sensors and
Actuators. Order (revised 2026-12-21 after the RC-1a review): RC-1a, RC-1a-FIX, RC-3, RC-1b,
RC-2, RC-4, RC-5, RC-6 (added 2026-12-23, D-RC5-1). RC-3 precedes RC-2 because the adapter reconciler must not commit a change that
makes an administrator-authored consumer `breaking` (Layer 2 §2.11 "Holds"); holds are testable
with the RC-1a system commit function.

- **RC-1a-FIX (review of `7c06a86c`).** A Room `replace` starts from the existing
  `DerivationAnswer` and sets a pointer only for a field that differs from the active definition,
  also when the new value equals the default (Layer 2 §2.6 "Floor", §2.11 "Open decisions",
  D-RC1-1). The system commit writes the Layer-5 records and invalidations of `commit_successor`
  (Layer 0 §4.7 "System reconciliation"). Room answer diagnostics reach a reader (Layer 2 §2.11
  "Derivation answers") through the existing `StagingWarning` channel. Mutmut: persistence
  and authority (successor staging, system commit).

1. **RC-1a Snapshot, derived Room and system commit (backend).** `HaInventorySnapshot` in the
   Layer-2 generation (codec, definition fingerprint, restage); Room derived from the snapshot
   areas (`("ha_area", <area_id>)`, id rule, floor rule, floor to indicate); `add`/`remove` of a
   Room is `conflict`; a Room `replace` stores its `DerivationAnswer` (`display_name`, `floor`,
   `enclosure`); Room staging reads no live HA name (Layer 2 §2.7); the system reconciliation
   commit as a pure staging-and-commit function under the closed system actor with base comparison
   (base `None` at first start); migration D-RC1-1/D-RC1-2; test builders. Panel E2E stays red
   until RC-2 ends (no Room source in the lab). Mutmut: persistence.
1b. **RC-1b Panel and suggestions.** Room suggestions and the Room add form removed (Layer 8
   §6.5); the first-start `rooms` step removed (Layer 8 §11: no step asks for a Room);
   `objects/get` carries `derivation_key` and the Room `editable_fields`. Labels in
   `frontend/locales/{en,it}.json`. Remove of a derived object is not changed (RC-4).
2. **RC-2 Adapter snapshot and reconciler.** In-memory snapshot updates on registry events and
   state-object metadata, after HA has started; one reconciliation at a time with a changed flag,
   no timer; no commit when nothing derived changes; rerun on a stale base;
   `persistence_write_failing` retained work; restage-mismatch rejection. Panel E2E runs here.
   Scenarios S1–S6, S14–S16, S19, S20. Mutmut: persistence.
3. **RC-3 Holds (`staging_error` only, D-RC3-1..4).** Stored `ReconciliationHold`, restage rounds
   in canonical order, held definition emission, missing-HA-reference staging diagnostic,
   automatic end, `remove` with preview, `conflict` on `replace` of a held object, typed
   Room-reference staging failures. Scenarios CA4-254 S8, S9 (held Room removal), S18, S20;
   CA4-255 S4, S5, S8. The `impact` branch and CA4-254 S7, S10 move to the first CA4-256 slice
   (D-RC3-2). Mutmut: authority and safety.
4. **RC-4 Exclusions.** `derivation_exclusion` `add`/`remove`; the "Remove" action of an object with a
   `derivation_key` stages the `add` of its exclusion (Layer 8 §6.2), and excluded entries
   in "Show dismissed"; labels in `frontend/locales/{en,it}.json`. Scenarios S11, S12, S17.
   Mutmut: persistence.
5. **RC-5 Notification.** `ConfigurationReconciliationOccurrence`, Layer-6 kind
   `configuration.reconciled` (Layer 6 §9.5, §14), history link, holds as Overview items with
   "Apply the change" (D-RC5-2), `room_id` of a Room (D-RC5-3), `released` (D-RC5-4), message bound (D-RC5-5), F4 fix. Scenarios S13, S21–S24.
   Mutmut exempt: presentation.
**ARCH — one record format for L2–L6 (approved 2026-12-24, `docs/v3/ARCH_SPEC.md`, D-ARCH-1..12).**
Before RC-6. All GPT-6 Sol; mutmut on `storage/` and bootstrap (C-08); every slice raises
`V3_STORAGE_FORMAT` and the developer removes lab and production `heima_v3.sqlite3` at its deploy.
Each slice has a mandatory preflight inventory (`rg` list in `ARCH_SPEC.md` §3, with the independent
verifier) and the slice gate.
- ARCH-0: shared codec module, record shape, reader frame, storage format gate (D-ARCH-7); L3 and
  L6 records (D-ARCH-10) and their consumers. Scenarios S4, S6, S7, S13.
- ARCH-1a: B coverage of all L2 types (D-ARCH-1), canonical order of L2 stagers (D-ARCH-4); codec A
  still writes. Scenarios S1 (L2), S10.
- ARCH-1b: L2 record in B with every consumer (restart D-ARCH-9, bootstrap drop, `objects/*`,
  inventory reconciliation, D-ARCH-12, diagnostics, frontend, Fusion fingerprint); codec A and its
  decoders removed. Scenarios S2, S8, S11, S12.
- ARCH-1b-FIX: review findings of ARCH-1b (reader cost on hot paths, droppable-kind source,
  import and test nits); analysed and approved before the Codex prompt.
- ARCH-2: L5 (D-ARCH-8, D-ARCH-10 for L5). Scenarios S1 (L5), S3, S9, S14.
- ARCH-3: L4 (D-ARCH-5). Scenarios S1 (L4), S5, S15.

6. **RC-6 History entry (D-RC5-1, after ARCH).** Layer 8 §7 entry of one composed generation at
   `/heima/system/history/<composed_generation_id>`: `history/diff` against the previous
   generation (actor, time, field-level diff); a system reconciliation entry shows "Heima", groups
   by Room, offers "Exclude" on added derived objects and "Apply the change" on held changes.
   Generic for every generation. Out: `history/list`, filters, object slice, restore (D-RC4-3).

Tracked (ARCH, 2026-12-24) — BOOT-DROP, decide in a slice right after ARCH: bootstrap failures that
are not droppable make Heima V3 not start: a changed HA unit of a quantitative HA-state Sensor
(`sensor_input_staging.py` 128); a zone role or declared-context source that fails after a drop
(plain `ValueError`, `zone_staging.py` 96-105, `declared_context_staging.py` 117-120); a guest-stay
default that refers to a dropped Room (`KeyError` at `drop_layer2_archive_object.py` 25).
Other ARCH tracked items: `ARCH_SPEC.md` §5.

Tracked — RC-CLEAN, before CA4-255: actuator phrases in resources say "light"/"luce"; remove
`docs/v3/testing/RC5_FIX_EVIDENCE.md`; stale mutmut baseline in `mutants/`.

Tracked (RC-4 preflight, 2026-12-23, D-RC4-3): Layer 8 §7 history and restore is in no plan phase.
When it is planned, its slice covers CA4-254 S17 and the "across restore" part of S11 (restore loads
the administrator's answers and exclusions as edits, stages no derived edit and no hold).

Tracked (RC-4 preflight, 2026-12-23): the code `SuggestionSource` (`runtime/configuration_suggestions.py`)
differs from Layer 8 §6.5: it has `person_user` and `device_sibling` (withdrawn, §6.5) and lacks
`ha_person`, `ha_person_recipient`, `consent_authority` and `goal_preset`. Align it in the slice that
first needs one of the missing values (CA4-255 Person derivation at the latest).

Carried to CA4-256 (first slice): `cause="impact"` holds with their `consumers`, CA4-254 S7 and
S10 (D-RC3-2).
Also carried to CA4-256 (RC-4 review, 2026-12-23): CA4-254 S3 (an entity disabled, hidden or
categorized in HA), because Rooms are the only derived kind and no object is derived from an entity
before CA4-256.

Tracked (RC-5 preflight, 2026-12-23): `reaction.action_notice` and `reaction.follow_up` have no
phase name (Layer 5 §6.0 occurrences have no phase field), while Layer 6 §4.1 `delivered_phases`
and the §7.8 event need one. Decide it in a CA4 before the slice that implements those kinds.

Tracked (RC-4 review F4, 2026-12-23): a change set with a Room `replace` and the exclusion of the
same Room may list two preview diffs for that Room (`successor_change_set.py`, exclusion Room diff
block). Probe it in the RC-5 preflight; if confirmed, fix it in RC-5 with one diff per Room.

Tracked (RC-2 E2E, 2026-12-23): HA 2026.12.1 warns that `device_registry.devices` is used as a
mapping (`adapters/ha/inventory_reconciliation.py:120`, `adapters/ha/suggestion_snapshot.py:80`).
Fix in one adapter slice with the iteration form that the supported HA versions accept; check the
minimum supported HA version first, because HA 2025.1 iterates the mapping by key.

Carried to CA4-258 (developer decision 2026-12-22): the floor Zone suggestion lists a Room with
`floor=None` as a floor decision (Layer 8 §6.5 table, CA4-255 D1). `ConfigurationSuggestion` has no
field for it and the card derives nothing else (CA4-217); CA4-258 needs a spec amendment for where
the decision is listed. Until then the floor Zone suggestion omits such Rooms.

## Reordering 2026-10-28 — integrate before extending (P-16)

**This section overrides the C1→C2→C3→D1 order described below.** Sections A–D remain the
reference for the content and acceptance criteria of the mechanisms, but not for the order of
work. Reason: on 2026-10-28, 139 of 266 V3 modules were reachable only from tests
(`scripts/v3_code_economy.py`; `testing/CODE_ECONOMY_CLASSIFICATION_20261028.md`). Layer 8 §11
makes a composed generation with real but empty Layers 3–6 valid: that is the state of a newly
configured house, not a fictitious definition (R-14 still holds). So C2 does not precede C3: each
layer is staged when a step consumes its definition.

Rules for every step:
- a new module enters only with its production consumer (P-13);
- existing modules are integrated first; an interface of theirs that does not match the real
  consumer is corrected, not bypassed with an adapter;
- indicator: the number of modules reachable only from tests must go down; every step reports
  the value before and after;
- every step closes with a test on the isolated HA V3 instance (P-10), in addition to the suite,
  Ruff and mypy;
- an unspecified behavior stops with a clarification (P-06).

### I1. First composed start via websocket (core of C3)

- **Spec:** Layer 0 §4.7; Layer 8 §4, §6.2–6.4, §11, §13 (`heima/v3/` catalog); Layer 2 §2.5.
- **Result:** admin websocket commands `heima/v3/session`, `objects/list`, `objects/get`,
  `change_set/validate_edit`, `change_set/preview`, `change_set/apply`, with an authenticated HA
  user and the admin role resolved per §4. No panel UI. A change set of Layer 2 objects (rooms,
  topology, Sensors, Actuators) goes through the real stagers; Layers 3–6 are real generations
  with an empty definition set, validated by their stagers and with a real fingerprint. The
  preview produces the impact record. Apply checks the base and the `impact_fingerprint`, writes
  the manifest in one atomic SQLite transaction and activates at the cycle boundary. At restart
  the manifest is reloaded and Layer 2 rebuilt.
- **Lab acceptance:** with a websocket script on the isolated HA V3, create a room, a motion
  Sensor (binary_sensor) and a light Actuator, preview and apply, restart HA and get the same
  generation from `objects/get`. An apply with an old base or a different fingerprint changes
  nothing. A non-admin user is rejected.
- **Out of scope:** UI, history/restore, suggestions, contents of Layers 3–6.

### I2. Active cycle on HA (D1)

- **Spec:** Layer 0 §§4.1, 4.4, 4.6, 5.1.1.1, 8; Layer 2 Sensor, Fusion and Actuator.
- **Result:** the bindings of the active generation feed the cycle: HA intake of Sensors and
  Actuators, clock, Fusion, durable persistence, gap and overflow accounting, restart.
- **Lab acceptance:** motion produces persisted Sensor facts; a light change produces
  `actuator.channel_state.*` with the CA4-166 provenance; after a restart the process gap is
  opened and closed per §4.4.

### I3. Core occupancy semantics (Layer 4)

- **Spec:** Layer 4 (room occupancy and house `occupancy`, §9.2), Layer 0 §4.7.
- **Result:** the Layer 4 generation derived from the I1 configuration computes room and house
  occupancy in the active cycle.
- **Lab acceptance:** entering and leaving the room changes the two semantic facts with the
  expected stability.

### I4. First Reaction end to end: light from room occupancy

- **Spec:** Layer 5 §7 `routine.actuation_bundle` (direct, `admin_direct`), §3.2 guard
  `routine.actuation_bundle.guards.v1`, empty-room path with `elapsed_if_requalified`, §4.2
  governance commands, administrative enablement and consent gate; Layer 0 §6 hold; Layer 8 §13
  `reactions/*` and `consent_authority/stage` commands.
- **Result:** two direct Reactions on the room and the same light channel, because Layer 5 §7.0.4
  admits only one trigger per Reaction (correction 2026-11-01): (A) `state_transition` trigger of
  occupancy from vacant to occupied, `light_state` member `power=True`, immediate; (B) trigger from
  occupied to vacant, `light_state` member `power=False`, `room_vacancy_return_delay` path with the
  seed. Both with the `occupancy` guard. If the spec is not enough, Codex writes a clarification
  instead of choosing. Layer 5 staging only as far as these Reactions need; apply to HA with
  physical confirmation.
- **Lab acceptance:** entering turns the light on; leaving turns it off after the delay; a manual
  command opens the hold and Heima does not override it; without consent or enablement nothing
  happens.

### I4r. Refactor of `active_cycle.py` (after I4f, before I4g)

- **Reason:** `adapters/ha/active_cycle.py` (1,277 lines on 2026-10-31) and its test (2,015 lines)
  concentrate logic that does not depend on HA: queue and batch ownership, progressive overflow and
  baselines, writer retry, Fusion and semantic orchestration, and from I4e/I4f evaluation and
  admission. Every I4 slice touches and rereads them; the adapter is becoming a god object.
- **Result:** refactor without behavior changes. Non-HA logic moves to `runtime/` modules with
  typed interfaces; `active_cycle.py` stays a thin adapter: HA event subscription, state reads,
  service calls, scheduling on the HA loop and translation to runtime types. No new mechanism and
  no compatibility adapter (P-13): the new modules are consumed by the adapter in the same commit.
  If an existing `runtime/` module already covers a responsibility, it is used instead of creating
  a new one.
- **Tests:** logic tests move to the `runtime/` modules without HA; `test_active_cycle.py` keeps
  only the adapter integration tests. Mutmut exemption C-05 for relocation without new decision
  rules, declared in the commit message.
- **Acceptance:** full suite, Ruff and mypy green; no test deleted without an equivalent moved;
  guard count and test-only modules do not go up; `active_cycle.py` under about 400 lines; smoke
  in the isolated lab (restart, persisted motion and light).
- **Extension (2026-11-01):** I4r also includes `adapters/ha/startup.py` (791 lines: first start,
  composition, governance, authority), with the same criterion — HA wiring in the adapter, the rest
  in `runtime/` — in a commit separate from the `active_cycle.py` one. It also includes: re-raising
  the `CancelledError` absorbed in `_WriterExclusive.__aexit__` after the settle, with a test;
  removal of the `require_exclusive` flag (the lease is always mandatory, tests use `exclusive()`).
- Approved by the developer on 2026-10-31; extension approved on 2026-11-01.

### I4i. Heima entities visible in HA (first slice of Layer 8 §10)

- **Spec:** Layer 8 §10.1–10.3 (L8-C6), §12 (entity translations); Layer 0 §4.8 (committed-state
  observers), §10.1 (health); Layer 2 §2.7 (effective names).
- **Result:** read-only HA entities derived from the active composed generation: an occupancy
  `binary_sensor` for each room with a resolver, a house occupancy `binary_sensor`, a Heima health
  `sensor` (`ok | degraded | error`) and a state `sensor` for each Reaction (diagnostic, disabled by
  default). State entities are fed by the Layer 0 committed-state observers after the cycle commit
  (asynchronous, coalescing, no polling, nothing in the cycle); health and Reaction state come from
  in-memory projections rebuilt at startup. Unique ids from Heima identities; names from effective
  names through translation keys; `unavailable` when the fact is not available, never an old value.
  Entities are created at commit and removed from the registry when the object is removed;
  subscriptions are redeclared at every generation change. Out of scope: presence, guest stay,
  planned absence, activity, pending items (no producer), panel UI.
- **New modules:** the committed-state observer mechanism (it does not exist today) and the HA
  entity platform, both consumed by the production path of this step (P-13).
- **Lab acceptance:** entering and leaving the room changes the room and house occupancy entities
  in HA (state and history); after a restart they are `unavailable` until the first committed
  value, then the current one; renaming the room in a change set renames the entity without
  changing its unique id; removing it removes the entity; health is `ok`, and `error` with no
  manifest.
- Approved by the developer on 2026-10-30. Not implemented before I4h is accepted.

### Order after I4 (P-17, approved 2026-11-02)

I4 is closed (I4a–I4i accepted). Constraints: learning needs weeks of real data (Layer 0 §3.3
warm-up); its proposals are invisible without the panel and notifications; manual ingress
(CA4-171/172) is its prerequisite; without the V3 panel there is no home installation.

### I5. Manual and physical ingress

- **Spec:** Layer 0 §5.1.1 (CA4-171 direct-command proof, CA4-172 precedence table and
  device-originated physical control), §5.1.1.1, §6; Layer 5 §6.1.
- **Result:** a `call_service` listener limited to registered Actuator entities; an own context for
  every Heima `ApplyCall`; classification of every `power` change with the five rules;
  `actuator.manual_control` with the correct `ControlActor`; a self-check that disables ingress if
  a Heima call does not appear as `call_service`. Kill the two deferred I2b mutants.
- **Lab acceptance:** extend `tests/v3/live_ha/manual_origin_probe.py` with a test component that
  simulates a device-originated update (within and beyond the HA core's 5 s); dashboard and Assist →
  resident manual; script, scene, automation → not manual; device update → `physical`; late
  confirmation of an automation → automation.

Approved slices (2026-11-02; CA4-173 decisions in planning `96a25d69`, D-I5-1/2 in
`IMPLEMENTATION_DECISIONS.md`):

- **I5a — Heima context and self-check.** Process `call_service` ingress
  (`adapters/ha/control_context_ingress.py`); every `ApplyCall` with its own `Context`; self-check
  after a completed call and the diagnostic
  `(layer0.manual_control_ingress, call_service_not_observed)`; rule 1 → `heima` (Heima context or
  pending-apply match).
- **I5b — five-rule classification.** Pure function in `runtime/`; memory of the first call per
  context (120 s) and of calls with an explicit target; `time_fired` against `last_changed`;
  `UserActor` from Person + `is_admin`, `system_generated` users excluded; `HoldOrigin` from the
  edge; `actuator.manual_control` from the existing pipeline; kill the two I2b mutants; mutmut on
  the classifier.
- **I5c — lab.** Test described below with `lab_session`.
- **Out of I5:** `actuator.correction` (Layer 5 §6.1) has no consumer before correction learning
  (P-13); corrections during the I7 week will not be recorded.

### I6. Minimal admin panel (Layer 8, without the map)

- **Spec:** Layer 8 §4–§6 (roles, navigation, change set, preview, apply), §11 (first start), §12,
  §13; Layer 5 §4.2 (promotion and consent). Out of scope: map (§9), history and restore (§7),
  explanations (§8), suggestions (§6.5).
- **Result:** HA panel with lists and forms for rooms, sensors, lights, Fusions, Persons and
  Reactions; change set with preview, impact and apply; admin promotion and resident consent.
  It consumes the existing websocket commands.
- **Lab acceptance:** configure from the panel, without scripts, the same house as the I4h lab
  and get the same behavior.

Approved slices (2026-11-03; decisions D-I6-1..5 in `IMPLEMENTATION_DECISIONS.md`):

- **I6a — panel skeleton.** Lit web component compiled into the package and registered as an HA
  custom panel visible to everyone; roles from `session` (§4); §5.1 addresses of the I6 sections;
  reduced §5.2 states (backend unreachable, no configuration, health banner from the
  `heima_v3_health` entity); `en`/`it` resources (§12) with tests on literal strings; structure and
  components of the "Heima Map" mockup (D-I6-5).
- **I6b — lists and forms.** House (rooms), Devices (sensors, lights, Fusions), People (Persons),
  Automations (`routine.actuation_bundle` and guard profiles); `objects/list|get` (also Fusions and
  Persons), `reactions/descriptors` (CA4-182) and typed `StagingError` errors (CA4-180) next to the
  field (§6.2).
- **S1 — successor change set, Layer 2** (approved 2026-11-04). `add`/`replace`/`remove` after the
  first start for Room, Sensor, Fusion, Actuator and Person (Layer 8 §6.2), reusing the first-start
  decoders, with `expected_fingerprint` and typed errors (CA4-180); offline test of the §11 step
  sequence with `commit_successor`; mutmut.
  Split on 2026-11-04 (15 kind/operation pairs, 4 already supported):
  - **S1a — additions** (5 pairs): `add` for Room, Sensor, Fusion, Actuator and Person, with the
    base Actuator/Person inventories; offline test of the §11 sequence rooms → devices → people
    with `commit_successor`.
  - **S1b — replacements and removals** (4 pairs, split on 2026-11-04): `replace` for Sensor,
    Fusion and Actuator, `remove` for Actuator; stale `expected_fingerprint`. A Layer 2 dependent
    rejects the candidate (Layer 2 §2.5); a Layer 5 dependent stays rejected by the restage until
    IM exists.
  - **S1c — Person** (2 pairs): `replace` and `remove` for Person with the CA4-136 rejection of a
    Person in `HouseholdConsentAuthority` (D-S1-1), read from `consent_authority_person_ids` in the
    three adapters and checked again at commit.
- **S2a — successor change set, Layer 5: additions.** Reactions and guard profiles added after
  installation: generation zero, `notification_only` (Layer 5 §4.2).
- **LSa — composition replacement at the cycle boundary** (approved 2026-11-05; split on
  2026-11-05 into LSa-1/LSa-2/LSa-3 after measuring 13 points): today every commit closes the cycle
  owner (`cancel_all`) and creates a new one, against Layer 0 §4.7 and Layer 5 §4.2. The same owner
  switches pointer at the cycle boundary; jobs of Reaction generations still current remain, those
  of superseded or removed generations are cancelled.
  - **LSa-1 — reconfigurable Layer 0 containers** (5 points): `FactRetryQueue`,
    `StateTransitionBuffer`, `EventOccurrenceBuffer`, `InProcessContinuity`,
    `DivergenceHoldManager`.
  - **LSa-2 — replacement at the cycle boundary** (4 points): boundary in `_drain`, configuration
    and inventory, producer and decision ports, HA subscriptions and control entities; tested on the
    owner, not yet hooked up (consumer: LSa-3).
  - **LSa-3 — jobs, rebuilds and hookup** (4 points): Fusion owners and deadlines,
    coordinator/runner and previous-cycle memory, `RoutineDelayOwner` with cancellations per
    generation and removal, hookup in `on_active_composition`. The hookup was moved from LSa-2 on
    2026-11-05 because old ports raise `InactiveProducerGeneration`; until LSa-3 the owner is
    temporarily recreated at every commit.
- **LSb — Layer 2 cutover at the swap** (Layer 2 §2.5; split on 2026-11-05 into LSb-1/LSb-2):
  - **LSb-1 — preservation** (4 points): plan `plan_layer2_cutover` computed in
    `set_pending_composition` (D-LS-4); stability and grace of unaffected Fusions preserved with
    `apply_fusion_stability_cutover` and `install_cutover_state`; previous-cycle memory preserved with
    `PreviousCycleOwner.activate` except invalidated keys; tests.
  - **LSb-2 — cutover writes** (split on 2026-11-05 into LSb-2a/2b/2c, all decided):
    - **LSb-2a — forced write and initial presence** (merged on 2026-11-05; D-LS-5): rewrite of the
      channels of Actuators with a changed semantic fingerprint, reasserting the baseline at the
      first cycle after the swap (Layer 0 §5.1.1.1); tests of the automatic rewrites of transitive
      Sensors and Fusions (Layer 2 §2.5); initial presence unavailable at startup and at the swap
      with the source `layer2.presence_household.untracked` (Layer 2 §2.8.1, CA4-158/165),
      registered in horizon, `baseline_keys` and loss-stream binding; removal of the builder; tests
      that count the facts of the first cycle see the presence fact.
    - **LSb-2b — terminal facts** (sized on 2026-11-06, 2 behaviors; D-LS-6): terminal
      `available=False` for claims removed or relocated at the swap, including the channels of
      removed Actuators (CA4-186), and reconciliation of orphans at startup with a projection of the
      last durable record that does not need the value decoder (Layer 0 §4.7, CA4-187). Records in
      the same slice: `stream_ref` derived from the stream identity (D-LS-6); `Layer2CutoverPlan`
      carries `changed_actuators` and the adapter uses the plan as the only source for changed
      Actuators and for `emit_initial_unavailable_presence` (review of `3ab6bb18`).
    - **LSb-2c — recovery and episodes:** Actuator recovery snapshot at the swap (Layer 2 §2.5,
      Layer 0 §7.4); Casa episodes preserved for unaffected resolvers (Layer 4 §8, §9.3).
    - **LSb-2d — fixes from the review of `ad894155`/`1171b0d1`** (approved 2026-11-06, after
      S2b-1): (1) `stream_ref` without the producer family, as in corrected D-LS-6;
      `terminal_loss_binding` uses the same function and no longer maps `FactSource` to a family;
      tests: adding the first tracked Person with a swap of `presence.household` from untracked
      presence to a Fusion, and restart with the same store. (2) One source for terminal facts:
      `Layer2CutoverPlan.terminal_unavailable_keys` computed once from the composed state claims;
      removed the unread field of `compare_layer2_candidates` and the optional parameters with
      fallback; no default for `changed_actuators` and `latest_state_headers`. (3) Casa episodes:
      preserved per resolver with the same id and the same execution fingerprint, without a filter
      on Layer 2 inputs (Layer 4 §8: a semantic-only upstream change keeps the resolver; §9.3: the
      baseline resets only at restart or at an affected reload).
- **S2b — successor change set, Layer 5: changes** (split on 2026-11-04, Layer 5 §4.2):
  - **S2b-1 — replace and revalidation:** successor configuration generation on the same root,
    return to `notification_only`, future jobs cancelled, untouched Reactions intact.
  - **S2b-2 — rename:** `display_name` in the payload, the archive and the catalog, excluded from
    fingerprints, same generation, uniqueness of effective names (Layer 2 §2.7).
  - **S2b-3 — removal:** root preserved; authority disabled, jobs cancelled, advisories and consent
    requests closed (`authorization_disabled`), holds invalidated (`authority_revoked`), final fact
    `available=False`, HA entity removed (Layer 8 §10.2). IMb reuses these effects. In the same
    slice (review of `d9cdf8e8`, AGENTS.md principle 7): the ids of replaced and removed Reactions
    are computed once from the Layer 5 edits and carried in the composition; `active_cycle.py` (job
    cancellation), `startup_runtime.py` (successor generations) and `restage_routine_reactions`
    read them from there instead of filtering the raw edits again.
- **IMa — impact index, classification** (approved 2026-11-04, after S2b): the Layer 0 §4.7
  dependency index for Layer 4/5 consumers, `breaking`/`semantic_only` entries, impact record and
  fingerprint, confirmation; measured before starting.
  In the same slice (review of `a27ddb71`/`05788e6a`, records): (1) the Reaction descriptor labels
  are loaded once in the adapter and passed to staging as a parameter; `stage_routine_reactions`
  reads no files (AGENTS.md principles 4-5); (2) replaced, removed and renamed ids are computed once
  in `stage_change_set_preview`; no defaults on `ChangeSetPreview` fields, no optional parameter
  with fallback in `restage_routine_reactions`, no refiltering of raw edits (AGENTS.md principle
  7); (3) CA4-188: `decode_successor_change_set` rejects `rename` for every kind other than
  `reaction` (today a Layer 2 `rename` with a null payload falls into the `remove` branch and
  deletes the object); tests with markers `CA4-188/S1`–`S6`.
  (4) Review of `63dc21d2`: the Reaction impact index uses the declarations already staged
  (Layer 0 §4.7 "from those declarations"): `RoutinePlan.trigger_key`/`guard_key` and the guard
  profile bindings, instead of rebuilding keys from the configuration JSON and fixing
  `("occupancy", casa)`; `breaking` for a channel is the failure of the existing staging validation
  against the candidate, not a copy of its rules (`where`, `hold_duration`) in
  `reaction_consumer_impact.py` (AGENTS.md principle 7).
- **IMb — `configuration_invalid`**: Layer 5 §4.2 effects on a `breaking` Reaction (authority
  transition disabled, future jobs cancelled, decision fact unavailable), reusing the S2b removal
  effects.
  State persistence (review of `9770c84a`; Layer 5 §4.2 lines 1764-1774: derived mode, not stored,
  until a successor validates): after a `breaking` commit the definition stays in the archive;
  successor change sets, `load_routine_plans` and the impact index recognize it as invalid against
  the active composition and skip it instead of failing (today `restage_routine_reactions` raises
  "Stored Layer-5 Reaction cannot be restaged" and the index raises "Active Reaction has an
  undeclared fact binding"); a `replace` that validates reactivates it in `notification_only`.
  Reuse the manifest's `invalidated_dependents` where needed, no new record. Test: breaking commit,
  then an unrelated change set that applies, then restart, then revalidation.
- **IMb-r — fixes from the review of `651c1d70`** (approved 2026-11-08, after I6c): (1)
  `ComposedGenerationManifest.invalidated_dependents` lists only the consumers invalidated **by
  that commit** (Layer 0 §4.7, line 1655); today the set is carried into every later manifest.
  The current set of `configuration_invalid` is derived from the manifests ("from each commit's
  invalidated dependents", Layer 8 line 937): union of the invalidations after the Reaction's
  current configuration generation became active, rebuilt at startup from the manifest history and
  updated at every commit; a successor that validates removes it (Layer 5 §4.2). Test: breaking
  commit, unrelated commit (its manifest does not list the Reaction, which stays invalid), restart,
  revalidation. (2) One single point that converts `layer5:` / `layer5:guard_profile:` ids into
  typed sets, instead of the five prefix filters; no `frozenset()` default on the new
  `invalidated_ids` parameters (AGENTS.md principle 7).
  (3) Demo lab of 2026-11-09: HA reports "Detected blocking call to read_text/open inside the event
  loop" in `reaction_resources.py:20` (labels loaded in `async_setup`) and in
  `adapters/ha/panel.py` (`register_panel`); file reads at startup go through the HA executor
  (`hass.async_add_executor_job`), once.
  (4) Review of `e474cb10`: a Reaction `replace` without `display_name` has two different rules;
  the preview shows it as a removed name (`successor_change_set.py`, normalization to `None`),
  staging keeps the previous name (`routine_reaction_staging.py`, fallback to
  `definition.get("display_name")`). The `replace` payload is the complete definition (Layer 8
  §6.2): a missing `display_name` is `None` in staging too; test with a base name present.
  (5) One definition fingerprint per kind (Layer 8 §6.2 "computed by Layer 8 itself"): a public
  function used by `object_websocket.py` and the decoders, instead of importing the private
  `_fingerprint` and repeating SHA-256 for Layer 5 kinds. (6) `object_diff`: `field_path`s follow the
  visit order (sorted keys, numeric indexes) instead of string sorting (today `/bundle/10` precedes
  `/bundle/2`); a type change between an object and a simple value reports both sides.
- **S3 — guided sequence lab.** In the isolated HA, via websocket: rooms → devices → Persons and
  Reactions → promotion and consent → rename and removal, each step applied.
- **I6c — change set.** Changes bar, three-block preview with `ObjectDiff` (§6.3, CA4-181), apply
  with `operation_id` and rebase (§6.4), warning on leaving with unapplied changes.
- **I6d — immediate actions and first start.** Promotion, `consent_authority/stage`, resident
  consent and revocation with a confirmation dialog (§6.1), consent requests from `todo` (CA4-183)
  and revocation from the automations part of `overview` (CA4-184); first start (§11) reduced to
  the same forms in the order rooms → devices → people → automations, without map or suggestions.
- **I6e — lab.** The developer configures the I4h house from the panel with a checklist; Claude
  verifies that the saved composition matches the I4h one and repeats the I4h behavior test.
- **I6g — object detail and editing** (approved 2026-11-10, after I6e and before I6f): found in
  I6e, where the inspector shows only the id and the forms are add-only. Layer 8 §6.1
  ("Configuration edits": add, change or remove) and §6.2 (`replace`/`remove`/`rename` with
  `expected_fingerprint`); D-I6-4 limits the kinds, not the operations. For every I6 kind:
  (1) the inspector shows the saved definition read-only from `objects/get`, with empty and `null`
  values visible; (2) "Edit" opens the existing form prefilled and queues a `replace` with the
  object's fingerprint; for Reactions the name alone stays `rename` (CA4-188); (3) "Remove" queues a
  `remove`, with the preview showing the effects (IMa/IMb impact); (4) everything goes through the
  I6c changes bar, preview and apply; no new command. Node tests of the prefilled forms and a lab
  test: editing `to_false` of a Fusion, removing a sensor used by a Reaction (breaking shown),
  renaming a Reaction.
- **I6g-r — Layer-5 fixes from the review of `f74307d4`** (approved 2026-11-10):
  (1) re-add of removed Reactions and guard profiles as successor generations of the existing
  roots, with the Reaction `notification_only` and no inherited authority or consent;
  (2) guard profile `replace` with a new append-only generation;
  (3) Layer-5 validation errors of saved Reactions caused by guard profile changes attached to the
  guard profile edit;
  (4) drift check of saved guard profiles against recompilation, except those replaced or removed;
  (5) inspector with the complete definition from `objects/get`, including empty and `null` values.
- **I6g-r2 — F1 fix from the review of `ca42d080`** (approved 2026-11-12; D-I6-6,
  `testing/I6GR_CLAUDE_REVIEW.md`): (1) D-I6-6 for re-add and `replace`: the successor generation
  id no longer depends on the saved layer5 id; (2) re-add regression that fails on `ca42d080`: two
  remove/re-add cycles with identical configuration, indexes 0, 1, 2, distinct ids, successful
  apply; (3) promotion after the first re-add: after the second, `notification_only`, without
  authority or consent; (4) `replace` X→Y→X→Y: contiguous indexes, distinct ids; (5) restart after
  re-add and after `replace`: the restage reproduces the saved archive; (6) no test recomputes the
  id formula (F2); (7) `CA4-191/S<k>` markers on the existing tests that cover the scenarios, with
  the reason in the commit for the uncovered ones (F3); (8) full gates, C-08 on the changed staging
  and storage lines.
- **I6f — panel graphics and avatar** (approved 2026-11-08, after I6e; on 2026-11-14 the developer
  moved part (1) after CF, once the system is stable; part (2) avatar done in
  `4f227593`/`a1556371`):
  (1) graphics pass against the D-I6-5 mockup: automation card (state, "why" in plain language,
  technical line for admins only), spacing, text hierarchy, empty and error states, width under
  900 px, light and dark theme, colors from the HA theme variables;
  (2) house avatar in the header (Layer 8 §5.5, CA4-189): fixed precedence, season from the local
  date and hemisphere, residents only (others see `home`), `{state, season}` in the `overview`
  result, 28 WebP 256×256 from `docs/assets/heima-avatar-kit/webp/` copied into the frontend package
  (excluding `*_away_alarm*`), the state GIF only without `prefers-reduced-motion`, `en`/`it` alt
  text; tests with markers `CA4-189/S1`–`S8`. The kit stays untracked in its place. Acceptance:
  section-by-section lab comparison with the mockup, list of differences closed (after CF, decision
  2026-11-14).

**CF — minimal config flow (before I7, approved 2026-11-04).** The config flow creates only the
integration (Layer 8 §2 L8-C1, §11); startup moves from `async_setup` (YAML) to
`async_setup_entry`; lab and scripts updated.

**Approved order (2026-11-04):** R2 → I6b-2 (forms) → S1a → S1b → S1c → S2a → LSa-1 → LSa-2 →
LSa-3 → LSb → S2b-1 → LSb-2d → S2b-2 → S2b-3 → IMa → IMb → S3 → I6c → IMb-r → I6d → I6e → I6g →
I6g-r → I6g-r2 → I6f (2) avatar → CF → I6f (1) graphics → AD → I7 (CF/I6f (1) order revised
2026-11-14; AD inserted 2026-11-15).

### AD. `ambient_dark` guard (CA4-192, before I7)

Approved 2026-11-15 for parity with the V2 kitchen (`room_smart_lighting_assist`: turns on only if
the room is dark). Closed registry of guard capabilities with `occupancy` and `ambient_dark`
(Layer 5 §3.2) instead of the fixed `occupancy` binding; staging validator (FusionRule
`numeric.hysteresis_condition.v1` `below` on an `lx` Sensor or `external.solar_elevation`; Location
the subject room, a containing Zone or casa); evaluator at admission; a present optional binding
blocks like a required one; binding in the guard profile from the panel; lux Sensor and Fusion from
Devices (no preset). Acceptance: CA4-192/S1–S12 covered, full gates, test in the isolated lab.
**Status:** completed 2026-11-15 (S10 without shading/`quiet_hours.v1` code; live wiring of solar
Sensors open) — `testing/AD_AMBIENT_DARK_EVIDENCE.md`.

### AD-r. Encoding of payloads and canonical definitions (CA4-193, before I7)

Approved 2026-11-15 (CA4-193 D1–D4, planning `25e6f517`). Every `add`/`replace` payload, the
canonical definition behind `expected_fingerprint` and the `objects/get` definition are the
administrator-written part of the spec's owning dataclass, field by field (Layer 1 canonical JSON
rule, all fields, `null`), with snake_case `kind` on members of dataclass unions. The Layer-2
archive (`$type/$fields`, Layer 0) does not change. Codex implements.

- **AD-r1 (Layer 2):** generic encoding/decoding between spec dataclasses and JSON; projections
  for `room`, `opening`, `sensor`, `fusion_rule`, `actuator`, `person`; change-set decoders (first
  installation and successor), canonical definition and fingerprint, `objects/get`; panel forms
  (choice of `kind` for unions); lab fixtures and scripts. Acceptance: CA4-193/S1–S8, S10; full
  gates; test in the isolated lab (preview/apply and restart).
- **AD-r2 (Layer 5):** `guard_profile` `{guard_profile_id, subject, bindings}` with bindings
  `{capability, canonical_binding}`; `reaction` with the descriptor configuration fields in
  `canonical_descriptor_configuration`; canonical definition, `objects/get`, panel, fixtures, lab
  (including `ad_ambient_dark_acceptance.py`). Acceptance: CA4-193/S9, S11–S13, no CA4-192
  regression; full gates; test in the isolated lab.

### I7. Home installation and data collection for learning

- **Decision:** direct replacement of V2 (option C): V2 is uninstalled, no V2 data is migrated
  (Layer 3 §2, "No V2 model migration"). The two V2 kitchen reactions
  (`room_smart_lighting_assist` for switching on at low lux, `room_vacancy_lighting_off` 120 s on
  `light.cucina` and `light.cucina_finestra_cucina`) are recreated as V3 Reactions from the panel:
  one entry bundle with an `ambient_dark` binding (AD) and two vacancy power-off Reactions
  (single-member path, Layer 5 §7.0.4). V3 Persons linked only to existing HA users and Persons
  (2026-11-15).
- **Audit script (2026-11-15):** read-only offline script on a copy of `heima_v3.sqlite3` that
  decodes facts with the existing codec and reports counts, continuity, `FactSource` and
  decision→apply chains. Mini-spec to be approved before the code. The downloadable diagnostics of
  Layer 8 §14.1 (excluded from I7: they do not include the fact history and need new stores in
  ~6 layers) become a phase after I8.
- **Result:** V3 in production at home with the real configuration; Layer 3 collects history and
  episodes without producing proposals yet. Every home installation requires the developer's
  explicit authorization.
- **Acceptance:** one week of operation without runtime errors; the kitchen Reaction behaves as in
  V2 or better; facts and provenance verified with the audit scripts.
- **Status: ACCEPTED (2026-12-01, developer decision).** Evidence on the copy of the production DB
  (deployment `36b58b1d`, window 2026-11-27 15:23Z → 2026-12-01 09:20Z): no Heima `ERROR` in the HA
  logs; offline audit with integrity `ok`, 0 anomalies, 0 rejected rows, 0 gaps, 56,440 facts, 256
  decision→apply chains all linked and physically confirmed, all interruptions closed. Kitchen: 50
  admitted switch-ons, 40 blocked by `ambient_dark` (23 daylight ≥ 300 lx, 10 lights already on, 4
  recovered by the CA4-202 continuation, 3 self-lit latches). Known exception accepted: the
  self-lit latch of `ambient_dark` (CA4-222) stays with the 180/300 thresholds, without a buffer; it
  is solved in I9b. Non-blocking notes: HA deprecation warning `device_registry.devices`, Heima
  entry setup ~60 s at HA startup, serial dispatch of bundle members (~1 s between lights).

### After I7 — admin form usability (developer decision 2026-11-17, mandatory)

The I7 home configuration showed that the panel forms are too hard to use. Do both items right
after I7 is accepted, before I8 work starts, unless the developer reorders them explicitly.

1. **Implement L8 §6.5 configuration suggestions (CA4-107)** as specified: Rooms from HA areas,
   Sensors from Layer 2 §3.4 discovery candidates, device siblings, the Person `ha_user_id` from the
   linked HA user, and their use in the §11 first start. Decided in the spec; not implemented
   (excluded from I6 above).
2. **Open a new CA4 on L8 form presentation** (not in the spec today): closed vocabularies as
   choice widgets instead of free text; HA references (`ha_person_id`, `entity_id`, areas) chosen
   from HA registries; purpose templates that prefill or hide technical fields (unit contract,
   reliability, correlation group, recovery role). Also fix the `unknown_reference` error without
   `reference_kind` on the Person form and audit `StagingFailure` paths without a field.
   Opened and specified as CA4-198 (Layer 8 §6.6).

### Post-I7 slice map (2026-11-20, planning `1f771f0d`)

Order and size of the work up to the next two home deployments. Each slice has at most five
intervention points (distinct behaviors). The final Codex prompt of a slice is written only when
the slice starts, after a fresh spec check and claim audit: line references drift with every
commit. Every home deployment needs the developer's explicit authorization.

**Block D1 — behavior fixes from the I7 home audit (then deployment D1).**
Microtasks: `docs/v3/D1_MICROTASKS.md`.

1. **CA4-200-B2** — Layer-5 restage mismatch at bootstrap (L0 §4.7 "Restage mismatch", §10.1).
   Prompt ready (2026-11-20). Points: move bootstrap staging out of `adapters/ha` into `runtime`;
   per-Reaction Layer-5 restage (rejected → breaking invalidation, S7; different plan → mismatch,
   S2); in-memory activation without write (S2, S8, S10); health cause (S2, S3, S10); successor
   commit rejection (S4). S5 is a test only. Gate: `--coverage-gate CA4-200`.
2. **CA4-202** — guard-vetoed `state_transition` continuation (L5 §5.1 "Guard-vetoed
   continuation"). The immediate routine path mints `reaction_activation_id` per snapshot
   (`active_cycle_execution.py` `_admit_evaluation`) and keeps no open activation; the delayed path
   already has `RoutineDelayOwner`. Points:
   - a. process-local open-activation owner per `(reaction_id, configuration_generation_id)`:
     activation id, last guard values; restart forgets it;
   - b. keep open on `guards_unsatisfied`, `action_guard_active` or `abstained` for an unavailable
     required input; retire on any other admission result (admitted, `already_satisfied`,
     `manual_hold_active`, notification-only, consent-awaiting);
   - c. while open and the trigger key's current value is `to_value`: a change of a bound guard
     value or recovery of a required input requests one evaluation with the trigger satisfied;
     no other cycle attempts admission; decision records keep the activation id;
   - d. retire on a valid trigger value other than `to_value`, on authority revocation and on
     configuration replacement (the same hooks that drive `RoutineDelayOwner.cancel_reactions`
     and `retain_automatic`);
     an unavailable trigger key keeps it open without an attempt; a physical change edge on a
     member channel whose `origin` is not `heima` retires it (planning correction `CA4-202`,
     2026-11-20).
   Tests: CA4-202 S1–S12, S15–S17. Expected exemptions: S13 (no routine `occurrence` trigger in code)
   and S14 (no cover member or other admission guard capability in the routine contract).
3. **CA4-194b** — editable `stability` of the core-generated occupancy rules (developer decision
   2026-11-20: in D1, so the kitchen exit dwell can be tuned after the deployment, for example
   after adding a presence Sensor). L2 §2.6.1/§2.8.2: only `stability` is editable and an input
   change keeps it; L8 §11 Devices view lists each generated rule read-only with its derived inputs
   and only `stability` editable. Edit encoding: L8 §6.2 "Core-generated objects" (CA4-203,
   planning `67210e01`): only `replace`, other fields `unsupported`, `add`/`remove` `conflict`,
   edited value stored with the generated rule and reapplied at re-derivation. Scenarios: CA4-194
   S13, S14; CA4-196 S12; CA4-203 S1–S8, S11 (S9, S10 need Layer 3: I9).
4. **Deployment D1** (after B2, CA4-202 and CA4-194b; authorization required). Brings: CA4-195,
   CA4-196 generated Room rule (kitchen stability 120 s, editable), CA4-197a, CA4-200 bootstrap
   upgrade, CA4-202, CA4-194b.
   Before it: rerun the opt-in home-copy restart test on a fresh copy. After it, in the panel:
   remove the casa `occupancy` binding from guard profile `cucina_spegnimento` (CA4-195; allowed
   only from this version).

**Post-D1 fix (first, before block D2).**

4a. **ADOPT-1** — CA4-207 dependent Reaction adoption (L8 §6.1, §6.3, §13; L0 §4.7; L5 §3.2,
    §4.2; planning `96477d6f`). Origin: after deployment D1 (2026-11-24) the replace of
    `cucina_spegnimento` (used by two Reactions) answered "validation unavailable". Points:
    - a. defect: a guard-profile replace used by a retained Reaction stages as a `breaking` impact
      entry for that Reaction (`configuration_invalid` at commit), never the unbound `conflict`
      "Stored Layer-5 Reaction differs from current core staging" (`routine_reaction_staging.py`);
      regression test first, failing on `f4fcccd0`;
    - b. preview: each `breaking` Reaction entry carries what the panel needs to add its
      revalidation `replace`; a failing revalidation is bound to that Reaction (CA4-180);
    - c. `objects/get` of a guard profile carries `used_by` (Reaction ids of current generations);
    - d. panel: "Adopt this change" / "Adopt in all" in the preview effects block, re-staged
      preview, trial/consent text; `used_by` list and consequence text on the guard-profile form.
    The result must not depend on the order of edits in the session (CA4-207 S9).
    Scenarios: CA4-207 S1–S9.

**Block D2 — "After I7" form usability (then deployment D2).** Suggestions first: the purpose
templates of the forms (L8 §6.6) are exactly the Layer 2 prefill rules that the suggestions use,
so they are built once, in the backend, in SUG-2.
Microtasks: `docs/v3/D2_MICROTASKS.md` (planning `849aba8f`; CA4-208 environmental prefill ids;
other `review_required` Sensor prefill is CA4-209, out of D2).

5. **SUG-1** — `suggestions/list` core (L8 §6.5). Admin-only websocket query; pure runtime
   function over the active generation and an adapter-read HA snapshot (area, floor, label,
   device, entity, person registries). Sources: `ha_area` (Room: name, floor from the HA floor
   level), `ha_label` and `floor` (Zone, Layer 1 §6, §7.1), `device_sibling`, `person_user`.
   `SuggestionKey`; a satisfied suggestion disappears (CA4-197 S8, CA4-196 S20).
6. **SUG-2** — Layer 2 prefill rules as one backend module, used by SUG and FORM: `discovery_entity`
   (`EnvironmentalDiscoveryCandidate`, L2 §3.4: `auto_compatible` slots and the occupancy
   evidence candidate with `<room_id>_<kind>` ids and suffixes, CA4-196 S16–S19) and
   `actuator_entity` (L2 §6.1 catalog rows with `auto`/`review_required`, `<room_id>_<channel_kind>`
   ids and suffixes, CA4-197 S1, S2, S6, S7, S9, S10).
7. **SUG-3** — dismissal: installation-wide `SuggestionKey` set in HA's storage helper, never in the
   composed generation; "show dismissed" and restore; keys whose source disappeared are dropped;
   recomputed on restart (CA4-197 S15).
8. **SUG-4** — panel surfaces: House (rooms, zones), Devices (Sensors under the suggested Room,
   Actuators, device siblings), People (`ha_user_id`). Accepting opens the prefilled add form with
   every required decision marked and mandatory; multiple selection for rooms from areas and for
   Actuators of one Room and one catalog row with shared decisions (CA4-197 S11, S12, S16). First
   start (L8 §11) uses the same list.
9. **FORM-1** — `forms/schema` (L8 §6.6): one `FormSchema` per `object_kind` derived from the
   owning dataclasses, core registries (channel catalog rows, formulas, resolver kinds) and active
   generation ids; admin-only; never changes validation (CA4-198 S4, S10, S11, S13).
10. **FORM-2** — purpose templates from the SUG-2 prefill rules; template choice and filtered entity
   picker produce exactly the suggestion prefill (CA4-198 S1, S3, S7).
11. **FORM-3** — panel renderer (`frontend/src/forms.js` today holds hard-coded templates):
    choice widgets with translation keys, HA picker components with the schema filter, the closed
    Advanced section that opens on a field error, required decisions, pending `add` ids in
    reference choices, HA person → `ha_user_id`, entity → `device_id` (CA4-198 S2, S5, S6, S8, S9,
    S12). Includes the audit of `StagingFailure` paths without a field. If it measures more than
    five points, split by object kind.
12. **INFO-1** — CA4-206 build and runtime info (L8 §14.2, §5.2, §13; planning `76bbf643`).
    Origin: deployment D1 (2026-11-24) could not be confirmed from the panel. Points:
    - a. build identity: `build_fingerprint` (content hash of the loaded package, once at load, in
      an executor); `frontend/build.js` embeds `panel_bundle_id` in the bundle and writes the build
      record (`panel_bundle_id`, optional `source_revision`);
    - b. `restart_required`: `system/info` rehashes the files on disk and compares;
    - c. `system/info` admin query with the `versions` section (core, HA, Python, process start,
      last System commit, active generation, persisted schemas, Layer 0 §4.7 code-upgrade
      versions); works with health `error`, in recovery and without a manifest;
    - d. `session` carries the served `panel_bundle_id`; the §5.2 "panel outdated" banner for
      every role, after the unreachable states;
    - e. panel System section with only the Info view at `/heima/system/info`.
    The §14.1 download is not implemented at HEAD (`8fb954dc`); when it lands it reuses the
    `versions` builder. Scenarios: CA4-206 S1–S7, S9–S11; S8 waits for §14.1.
13. **Deployment D2** (authorization required).

Out of these blocks, with the reason:
- `extension_requirement` suggestions: Layer 7 extensions are not implemented.
- CA4-199 derived learning instances and CA4-201 (learned-Reaction guard profile chosen at
  acceptance, specified 2026-11-20): Layer 3 has staging primitives only and an empty layer generation; both belong to I9.
  Fact retention keeps at least 14 days per `fact_type` (L0 §4.3), so I9 learns from the history
  of the last 14 days at its start.

### I8. Minimal notifications (Layer 6)

**Approved decomposition (2026-12-01, planning `cc35a440`).** I8 kinds: `system.health`
(L0 §10.1, L6 §4.2, §11) and `reaction.consent_request` (L5 §6.0 "Household consent request
notice"), with the generic shared Layer-6 infrastructure. Layer 6 has no code today. Already
present: `ResponseIngress` (not instantiated in production), `CommittedStateObservers`,
`RuntimeHealthTracker` (its occurrence is discarded in `HealthProjection._refresh` today), the
`FactTypeClaim`s of the eight kinds, the consent authority and the panel `set_consent`, and the
`todo` query with `consent_request`.

Out of I8, with the reason (developer decision 2026-12-01):
- `proposal.review_pending` and the §6.3 digest: no producer before I9 (P-13); they go to I9.
- `reaction.follow_up`: Layer-5 producer and the wait for the `prepared` intent (L0 §4.5.1);
  it goes to I8b.
- `automation.availability`, `reaction.advisory`, `reaction.action_notice`, the `house` audience
  and `HouseEndpoint`: no producer or registered descriptor; they come with their producers.
- Preferences §5.4 and `notifications/history`: a missing entry means default (L6 §5.4); a later
  slice.
- `recovery.confirmation_request`: the L0 §7.4.1 runtime is not wired in production
  (`compose_recovery_bootstrap` has no caller); the L6 kind comes with that wiring (D2).

Slices (at most five points each; the Codex prompt is written at the start of each slice).
Re-sliced on 2026-12-01 (developer decision): a layer-by-layer N1 had no production consumer
(P-13), so N1 is the first vertical slice with `system.health` as its consumer through the
fallback channel (no Layer-6 generation means no recipients, L6 §5.3, §7.3).
1. **N1 — `system.health` through the outbox and the fallback** (L1 §3.1; L0 §4.5 with CA4-224;
   L6 §4.1–4.3, §7.3, §7.4, §11): (a) `OperationalEventValue`, the kind registry with the
   `system.health` entry and its adapter; (b) outbox store and next-cycle admission of the pair
   (`ready` in the end-of-cycle batch, exact retry and conflict, `ready` kept beyond retention);
   (c) delivery before commit with no manifest or a failed batch, then `ready` and `delivered` in
   the committing batch; (d) fallback `persistent_notification` with the fixed health tag, core
   text from en/it translation keys and the `/heima/system/health` link, `delivered`
   transition, rebuild of `ready` records at restart; (e) `HealthProjection` hands each
   occurrence to the adapter (`causes_changed` audit only). Lab acceptance: an HA with no Heima
   configuration shows the health fallback; the first commit sends `restored`, which replaces it;
   history holds `error_opened` before `restored` with no second delivery.
   Done: `4c59c3c2`, review fixes `6c03eebc` and `011bb1ab`; lab acceptance passed
   2026-12-02 (`WORKING_CONTEXT.md`). Carry-over from the N1 review
   (2026-12-02), each owned by the slice that first needs it:
   - N4a: the HA `_fallback` ignores its `kind` and `operation_id` and uses the fixed
     `system.health` tag and `/heima/system/health` address; the tag (L6 §7.4) and the panel
     address (L6 §7.2) come from Layer 6 per item (`notify.*` needs them too). Record the
     descriptor field `core_adapter` (L6 §4.3 "one core adapter per kind", not an L6 §4.1 field)
     in `IMPLEMENTATION_DECISIONS.md`. Remove the descriptor field `delivery_route`. The fallback
     is chosen by recipient resolution and retries (L6 §7.3), not by kind; `_deliver_record` must
     not skip a record silently.
   - N3 (consent): `NotificationDelivery` keys pairs by `operation_id` only and names
     `SYSTEM_HEALTH` in admission and after-commit reads; key pairs by
     `(notification_kind, operation_id)` and take the kind from the pair.
2. **N2 — L6 generation with recipients** (L6 §5.1, §10; L8 §6.2 `layer6` `recipient`):
   `recipient` object kind in the change set (list/get, generic `forms/schema`, preview/apply);
   a real Layer-6 generation with recipients only, persisted and rebuilt at restart; every
   §5.1 staging rule, with `notify` services from the HA change-set snapshot; empty impact.
   Decisions (developer, 2026-12-02): audience resolution (§5.2) moves to N4a and
   `family_options` to N5 (P-13: no consumer before them); `publication` (§9.2) stays out of
   the generation until its availability producer lands; a mobile-app notify service is a
   `notify` service whose name starts with `mobile_app_`; HA references follow CA4-227
   (`70a6ca52`); the admin Notifications panel section with the recipient form is the consumer.
   Acceptance: the §5.1 staging table, CA4-227 S1–S9 (staging and restart parts), restart, lab
   add of a recipient.
   Done: `71e8bffb`. Review (2026-12-02): `allow_missing_persons` at restart turned an absent HA
   Person registry or person into a Layer-2 Person invalidation with a system manifest, against
   L2 §2.8 ("the stored values stay in force until an administrator commits a change").
   - **N2-FIX:** remove `allow_missing_persons` (restore the pre-N2 restart behavior); rebuild the
     CA4-227 S6–S8 adapter test on a Layer 0 §4.7 bootstrap invalidation; add a restart test from a
     stored composition whose only difference is the pre-N2 empty Layer-6 archive. Planning
     `04f751d1` corrects the S6 premise.
   - **P-RESTART (Layer 2, before the I8 deployment):** L2 §2.8 and §2.8.1 at restart. Persist the
     Person-derived producer inputs (person entity, tracked status) with the `Person` commit; a
     Person whose HA person is absent at restart stays in force with a drift diagnostic, its
     evidence Sensor reads `available=False` (L2 §3.2), and bootstrap writes no manifest. Today
     `person_producers.py` re-derives tracked status from live HA tracker counts at every restage
     (pre-existing deviation from §2.8.1).
     Decisions (developer, 2026-12-02): an absent `ha_user_id` or a changed HA user link at restart
     is drift with a diagnostic, never an invalidation (L2 §2.8); change sets take live sources only
     for added or replaced Persons and keep stored sources for the others (L2 §2.8.1). A legacy
     Layer-2 archive (Persons without stored sources) is a Layer 0 §4.7 code upgrade: sources are
     read from HA once; a Person whose HA person is absent at that migration is invalidated under
     the system actor (option (a); option (b), keeping the Person without an evidence Sensor, would
     need a new CA4).
Re-sliced on 2026-12-02 (developer decision, P-13). The old N3 (consent kind and templates) had
no producer before N7: `ConsentRequestOccurrence` `opened`/`reissued` needs a `response_request_id`
declared to `ResponseIngress` (L5 §6.0, L0 §5.1.3), `ResponseIngress` needs the HA authentication
port at construction, and only `receive()` uses that port; `runtime.response_ingress` is
test-only reachable today. N4a/N4b now come first with `system.health` (`administrators`) as
their consumer; N3 and N7 merge into one consent slice. Audience `residents` (no I8 kind uses it)
and the L6 §6.1 family tables (used only by kinds outside I8) move to I8b with
`reaction.follow_up`.
3. **N4a — delivery to administrators** (L6 §5.2, §5.3, §7.1, §7.2, §7.8, §11; consumer
   `system.health`): `administrators` resolution at delivery time against the active Layer-6
   generation; scheduler over the outbox; `notify.*` with tag, url and priority; fallback when the
   audience has no reachable recipient; delivery before commit from memory to the resolved
   recipients; `heima_notification` event; redelivery after restart; the N1 carry-over above.
4. **N4b — retries and fallback** (L6 §7.3; consumer `system.health`): retries at 30 s / 2 min /
   10 min with `AtJob`; fallback after the last retry; a failed fallback stays `ready` and is
   retried every 30 minutes; diagnostics.
5. **N3 — consent end to end** (L5 §6.0, L0 §5.1.3, L6 §4, §5.2, §7.2, §7.4–§7.7, §8, §9.3, §11;
   old N3 + N7), in commits of at most five points each, broken down at the slice start:
   `reaction.consent_request` descriptor, adapter, `notification_key`, tag and en/it templates
   within 120/600 bytes; pair key `(notification_kind, operation_id)` (carry-over); Layer-5
   producer (`opened` on promotion to `authorized_awaiting_household_consent`, `closed` on grant,
   decline, disable or successor generation, `reissued` at restart); `ResponseIngress` with the HA
   authentication port, declaration on `opened`, withdrawal on `closed`; `consent_authorities`
   resolution; `data.actions` on endpoints with `supports_actions`;
   `mobile_app_notification_action` listener to the ingress; `grant`/`decline` with the same
   authority rule as the panel command; `clear_notification` on `closed`; retirement of a closed
   or superseded opening (§7.5) with counters.
   Carry-over from the N4a review (`2ff8b843`, 2026-12-02): the HA adapter hard-codes the
   `administrators` filter in `_deliver` and `family="attention"`, `audiences=["administrators"]`
   in `_fire_event`, duplicating the descriptor's `audiences` and `default_family` (one
   authoritative source, `CODE_RULES.md`); take them from the descriptor per kind. Replace the
   `if kind == ...: ... raise ValueError("Unknown notification kind")` chains in
   `notification_item_tag` and `notification_item_address` (unreachable branch, P-13) with a
   per-kind derivation from the registry.
6. **N5 — quiet hours and family options** (L6 §6.2, §10; L8 §6.2 `family_options`; L2 §3 casa
   `quiet_hours.active` producer). Before N5: a CA4 on the `family_options` payload and object id
   (unspecified in L6/L8). Scope: registration of the boolean producer; subscription; hold and release; silenced families; CA4-77 exemption; wait for
   the initial value after restart.
7. *(N7 merged into N3, 2026-12-02.)*
8. **N8 — L8 surfaces** (L8 §5, §5.1; L6 §12): addresses `/heima/todo/request/<id>` and
   `/heima/system/health`; todo items with `response_request_id`; warning for an unreachable
   audience. The admin Notifications section with recipients is N2 (its P-13 consumer); family
   options join it in N5.
9. **Deployment** (authorization required; after P-RESTART). I8 acceptance: health and consent received on the
   phone at home, consent answered from the phone, no runtime errors.

**Spec question closed (CA4-224, planning `2d9ac6cb`).** A pair of audit fact and `ready` produced
outside a cycle is admitted by the next cycle (coordinator `AppendOrder`, buffer, queue) and
commits in its end-of-cycle batch; with no manifest it waits for the first cycle after
activation; when the batch fails or no manifest is active, it is delivered once from memory and
the committing batch records `ready` and `delivered` (L0 §4.5, L6 §11).

### B0. Closed beta 0 (parallel to I8, developer decision 2026-12-02)

Goal: time to market. Distribute the current scope to selected testers in other homes, without
waiting for learning (I9). Scope delivered to testers: installation from Integrations, admin
panel with HA configuration suggestions, room and casa occupancy, light Reactions with
`ambient_dark` and exit delay, manual-command handling, panel consent, `system.health` to
administrators (N4a, N4b). N3, N5 and N8 reach testers as beta updates. Target: mid-December
2026, after N4b and its home validation. Each item gets a spec check at its slice start; an
item that changes a contract needs a CA4 first.

Gaps found on 2026-12-02 (implementation `af1733a3`):
1. **Packaging — done in B0-PKG (2026-12-10).** HACS packaging, beta manifest,
   V3 README, release procedure and previous-build fixture test. D-PKG-1: testers
   install from `heima-labs/ha-heima-core`; the developer makes it public.
   D-PKG-2: feedback uses that repository's GitHub Issues and the System
   diagnostics download. D-PKG-3: PEP 440 versions `3.0.0b<N>` use tags
   `v3.0.0b<N>` and GitHub pre-releases. No tag or release is created by this
   implementation slice.
2. **Remote support.** No HA diagnostics platform (`diagnostics.py`): a tester cannot download a
   state snapshot. Already specified: Layer 8 §14.1 "Downloadable diagnostics" (CA4-115), with the
   System "Download" button and HA's standard "Download diagnostics"; an implementation slice, no
   new CA4.
   Slices (developer decision 2026-12-03, planning `a55be2fb`, implementation `99c43353`). B0
   ships a subset of the §14.1 sections: only sections whose owners exist in the code. The other
   sections are added later as new keys within `heima_diagnostics_v1` (§14.1 "Stability").
   - **DIAG-1 — builder and entry points.** HA `diagnostics.py` and the admin-only
     `heima/v3/diagnostics` query with `window` (`24h` default, `7d`) call one builder.
     `schema`, `generated_at`, per-section `section_error`. Sections: `versions` (the §14.2
     builder), active generation with manifest and full configuration, health projection.
     Works without a manifest. Recovery state waits for a live owner:
     `compose_recovery_bootstrap` has only test callers at `99c43353`. The 5 MB cap moves to
     DIAG-3a, the first slice with windowed sections; the share rule is CA4-233 (planning
     `feacb1a9`).
   - **DIAG-2 — redaction.** Stable in-file pseudonyms (§14.1 "Redaction"), including
     `recipient_id` and `ha_person_id` as fact-type suffixes; owner-redacted sources copied as
     they are. Also from the DIAG-1 review (`d94bfca4`): the configuration section is the
     committed definition of every layer, not the `objects/list` projection. Developer decision
     2026-12-03: the entity_id of a Person's HA person entity takes that person's pseudonym.
   - **DIAG-3a — windowed records, cap, pseudonym failure.** Windowed record lists from
     committed cycle facts: decisions (`reaction.decision.*`), apply outcomes
     (`actuator.apply_outcome`), holds (`manual_hold.lifecycle`), runtime errors
     (`system.health`). Availability episodes wait: `automation.availability` has no producer at
     `88b46cd9`. The 5 MB cap with redistribution and the pseudonym-failure rule of CA4-233
     (§14.1 "Bounds", planning `9b0f2277`).
   - **DIAG-3b — Layer 0 §10 state.** Only owners that exist; recovery, response ingress,
     runtime health telemetry, persistence, Layer 6 availability episodes and Layer 8 rejected
     commands wait for live owners (after B0). Authority transitions are not a §14.1 windowed
     list; they feed the automation-state projection. Developer decision 2026-12-04 (planning
     `9b0f2277`, implementation `8df12805`): split in two slices.
     - DIAG-3b1 preflight (2026-12-05, implementation `b3357df0`) found that several Layer 0 §10
       fields have no recorded owner state yet. Developer decision 2026-12-05: split DIAG-3b1 into
       3b1a (read port, sections from existing state) and 3b1b (new owner telemetry).
     - **DIAG-3b1a — read port and live sections from existing state.** `HAActiveCycle` (today a
       local in `__init__.py`) is published in `hass.data` like `heima_health` and read through a
       typed Protocol; no owner gives `section_error`. `HASystemHealthNotifications` is published
       the same way as its own owner, because its `AtJobScheduler` lives without an active
       manifest; inside `timing` each owner reports its own `section_error`. Owners are read
       without `_write_lock`, each one atomically. Only read-only accessors are added, plus one
       construction fix. Sections: producer diagnostics (ledger snapshot); divergence holds (every
       Layer 0 §10 field, beyond `HoldAdmissionView`: fingerprints as the hold event computes
       them, next Reaction-step identity, origin category or `unknown`, and `durability_pending`
       of §6.4: the last transition's `manual_hold.lifecycle` fact is still in the retry queue);
       timing (pending `AtJob`s of both schedulers and the registered `CronEntry`s); clock (last
       cycle instant, gaps as `ClockGapOwner` holds them); committed-state observers (each
       subscription and whether a delivery is pending); live retry queue (bytes, budget and its
       `RetryQueueBudget.source`, stream lost intervals, global loss, epoch, pending/acknowledged
       recovery-key counts). Construction fix: the queue capacity comes from
       `retry_queue_budget(None)` and the owner keeps the `RetryQueueBudget`, because no live
       `RuntimeHealthSnapshot` exists (§4.6: absent limit gives the floor). New owner accessors:
       queued items on `FactRetryQueue`, the last transition `operation_id` in the live hold,
       pending jobs of the notification scheduler, registered `CronEntry`s, observer slots,
       epoch and recovery-key counts.
     - **DIAG-3b1b — owner telemetry for the remaining §10 fields.** New O(1) recorded state,
       like the producer diagnostic ledger: per-stream and global aggregate discarded counts and
       the count of closures followed by a new epoch before the closure was durable (§4.6,
       CA4-117); the last clock comparison and, per discontinuity, direction, size, detection
       point, `wall_behind_floor` and end rule, plus the re-armed `wall_clock` jobs and their
       failures (§3.5); per observer subscription the last delivered `cycle_when` and subscriber
       failure count (§4.8). Each value is added to the DIAG-3b1a section of its owner.
       From the DIAG-3b1a review (`7beb7a61`): `durability_pending` reads only the retry-queue
       items, so a lifecycle fact discarded under §4.6 shows `false`, which reads as written
       (§6.4: overflow never certifies the audit fact as written). The discard telemetry of this
       slice must let the hold record tell a discarded lifecycle fact from a written one.
     - **DIAG-3b2 — durable sections.** Notification outbox counts per kind and phase with the
       oldest `ready` age; observation continuity (watermark, open process interruption, per-stream
       state, hold-audit continuity blockers after FIX-HOLD-AUDIT); durable stream and global
       queue losses.
   - **FIX-HOLD-AUDIT — Layer 0 §6.4 audit construction failure.** At `8df12805` a failed
     `manual_hold.lifecycle` construction or admission raises through `emit_hold_transition`
     (`divergence_hold_event.py`) and blocks the whole HA cycle (`active_cycle.py` `_drain`).
     §6.4 requires a producer-contract diagnostic, no truncated fact, the live hold kept, and a
     continuity blocker from the transition instant. Existing constructs carry it:
     `ProducerAccountingState.producer_blocked_at` (today always `None`) for the §4.4
     watermark and orderly stop, and an `InProcessContinuity` gap with reason
     `required_stream_unavailable` on the lifecycle stream. The DIAG-3b1a hold record shows
     whether the last transition's audit was constructed.
   - Order (developer decision 2026-12-05, after the DIAG-3b1a review): FIX-HOLD-AUDIT,
     FIX-HISTORY-MAINT, DIAG-3b1b, DIAG-3b2, DIAG-4. Live defects come before telemetry.
     Revised 2026-12-05 after FIX-HOLD-AUDIT (`dfddb59e`): the FIX-HISTORY-MAINT preflight
     found no maintenance interval and no bound on writer occupancy (planning CA4-234,
     `819a9131`). DIAG-3b1b runs next; FIX-HISTORY-MAINT follows the CA4-234 decision.
     After CA4-234 (planning `e82fd69a`), developer-confirmed 2026-12-05: DIAG-3b1b,
     FIX-APPLY-COMMIT, FIX-HISTORY-MAINT, DIAG-3b2, DIAG-4, then FIX-L0-DIAG-EMIT.
     FIX-CYCLE-CONTINUE, found in the FIX-APPLY-COMMIT preflight, follows FIX-APPLY-COMMIT
     as a separate slice (developer-confirmed 2026-12-05).
     FIX-APPLY-COMMIT comes first because, until it is fixed, every maintenance step would delay
     HA commands.
   - **FIX-APPLY-COMMIT — HA commands wait for the durable batch.** At `b4980c03`
     `ActiveCycleExecutionOwner._drain` runs `_apply_phase` only after `_persistence_phase`
     returns True (`active_cycle_execution.py:662-663`), and `_flush_pending_write` returns False
     when the batch or a clock-gap write fails (`active_cycle_persistence.py:125-147`). A slow
     write delays every HA command, and a failing store stops actuation. Layer 0 §4.6: the queue
     "never blocks admission, a cycle or an HA command"; §4.2: the end-of-cycle batch keeps the
     hot path free of I/O; the only wait in the cycle path is the `reaction.follow_up`
     preparation (§4.5.1; architecture map §3). No spec rule or implementation decision requires
     a durable batch before dispatch (searched 2026-12-05). Developer decision 2026-12-05: a
     separate fix. Preflight 2026-12-05 (implementation `e0a55347`): Layer 5 §6.0.1 makes the
     target-lifecycle facts "historical evidence only" and keeps live command authority
     process-local; the dispatch fence (§6.0) is in memory; `_apply_phase` reads no batch state.
     Scope: dispatch right after the cycle completes, independent of the batch write and its
     outcome.
   - **FIX-CYCLE-CONTINUE — a failed batch stops every later cycle.** At `e0a55347`
     `_run_once_locked` returns without a cycle while `_flush_pending_write` fails
     (`active_cycle_execution.py:574-575`), so a failing store stops intake, evaluation and
     commands. This was the I2d3c implementation choice "retry before any new HA intake"
     (`testing/I2D3C_WRITER_AND_PERIODIC.md`), not a spec rule. Layer 0 §4.2 (1064-1066): after a
     failed batch the live process continues and the ordered queue retries every uncommitted
     transition at a later end-of-cycle batch; §4.6 (1566-1567) never blocks a cycle; §4.8
     (1875-1876) a value in the retry queue is already the current state. Runs right after
     FIX-APPLY-COMMIT; its preflight checks multi-cycle markers in the queue, global closure
     retry and the watermark rule. Preflight 2026-12-05 (`660245c0`): the queue already holds
     several boundaries and `QueueAttemptBatchWrite` takes ordered per-cycle batches; the cycle
     owners require an empty queue. D-FCC-1 (developer-approved 2026-12-05): one flush writes the
     whole sealed backlog in one transaction, one `CycleFactBatchWrite` per cycle; a failed
     global closure no longer skips the cycle (§4.6 "Admission never waits for the closing
     COMMIT"); the watermark gate becomes "backlog empty".
   - **FIX-HISTORY-MAINT — live history maintenance (CA4-234, planning `e82fd69a`).** At
     `8df12805` `HAStartupRuntime.maintain_history` has no caller, so Layer 0 §4.3 time retention
     and count ceilings never run and the fact table grows without bound. Layer 0 §4.3
     "Maintenance scheduling and writer share" decides the trigger (an `AtJob` at the earliest
     evictable instant, O(1) batch counts, footprint headroom), one-stream indexed steps and the
     alternation with the queue. The A3 pruning steps decode and group every retained row
     (`time_pruning.py`, `count_pruning.py`, `global_retention_watermark.py`), against §4.2/§4.3
     and the 2026-09-08 decision: the fix replaces them with indexed steps.
     Split (developer-approved 2026-12-06, P-13: each slice names the next as consumer):
     - **HM-1 — storage.** O(1) durable counters per `fact_type` and record bytes, updated by the
       batch and by evictions; one-stream time, count and watermark steps through the history
       index and the outbox join, without decoding; earliest evictable `when` per type; the batch
       returns newly evictable `when`s and count/watermark due. Removes the A3 pruning modules,
       `MaintainHistory` and `HAStartupRuntime.maintain_history`. D-HM-1: the last footprint
       measurement is durable and is taken only when none is stored and record bytes are
       positive. D-HM-2: counters filled once at schema staging. D-HM-3: inside a watermark
       step the limit test is measured footprint minus removed bytes times the last ratio;
       `dbstat` once per watermark phase.
     - **HM-2 — runtime.** One writer coordinator off the cycle path: today `_drain` →
       `run_once` → `_persistence_phase` awaits `_flush_pending_write`, so a step would delay the
       next cycle (§4.3 writer share, §4.6). Alternation of one backlog flush (D-FCC-1) and one
       maintenance turn; the maintenance `AtJob` armed at start, after work, on a batch's newly
       evictable `when` and on a `ready` retirement; step outcome as a §10.1 write kind.
       D-HM-4: the `dbstat` measurement is its own maintenance turn, never inside an eviction
       step. Re-arm on a generation that changes an effective window waits for I9 (no
       retention declaration exists).
     - **HM-3 — metadata (CA4-235, planning `81ff874a`).** Discard instants of coverage
       metadata join the same `AtJob`; one-stream and process-wide metadata steps after the
       record steps; adds prune code for queue-loss intervals, global epochs, clock gaps and
       process interruptions, and wires the existing marker, source-age gap and seed pruning.
       Split (developer-approved 2026-12-07, P-13):
       - **HM-3a — storage.** Discard-instant read for every metadata kind (with the marker and
         global-epoch dependencies), one-stream and process-wide metadata steps through indexed
         reads; replaces `prune_retention_metadata.py` (decodes every retained row),
         `prune_source_age_gaps.py` and `prune_historical_seeds.py`. Consumer: HM-3b.
       - **HM-3b — runtime.** The retention owner adds metadata instants to the one `AtJob`,
         runs the metadata steps after the record steps, re-arms on closure, later record and
         seed, supplies baseline keys and the current interruption id, and settles the runtime
         baseline epoch after an epoch discard; §10.1 failure and writer share.
   - **DIAG-4 — panel.** System "Download" button with the 24 h / 7 d choice.
   - **FIX-L0-DIAG-EMIT — Layer 0 diagnostics not emitted live.** At `e49394bd` no code emits
     `clock_regression` (Layer 0 §3.5) or `durable_queue_overflow` (§4.6), and
     `HealthProjection.set_degradation` has no caller, so no §9 degradation diagnostic (process
     interruption, storage or queue-overflow state, follow-up durability, recovery state, probe
     staleness) reaches the Layer 8 health projection (Layer 8 §10.3). Developer decision
     2026-12-05: a plan item. The preflight lists every §9/§10 degradation diagnostic and its
     owner, and checks whether the spec gives `clock_regression` a channel and a duration; if
     not, a CA4 issue comes first. Also (developer decision 2026-12-07): the §4.3 count-ceiling
     warning and `storage_pressure`, from the HM-2b maintenance step results; and
     `SQLiteWriterHost.listen_outcome` outcomes reaching `PersistenceHealth`.
     This also owns the §10 write failures of the notification outbox, process interruption
     and continuity watermark from `listen_outcome` (developer decision 2026-12-08, moved from DIAG-3b2).
   - After B0: map layout (§9.2), Layer 8 counters, learning and extension sections, System
     rendering (§14).
   Map check (CA4-114, Layer 8 §11) is out of B0 (developer decision 2026-12-03): it needs the
   house map (§9), which stays in I10 and later.
3. **User guide.** `docs/guides` holds V2 guides only. Write a V3 guide: install, first
   configuration with suggestions, rooms and lights, consent, health notifications, known limits.
4. **Feedback and privacy.** A feedback channel for testers and a privacy note (Heima keeps the
   house history locally).
5. **Configuration compatibility across beta builds.** `CLAUDE.md` says "No backward
   compatibility: sole user". With testers, every update must keep their committed
   configuration (Layer 0 §4.7 code upgrade and legacy-archive migration already exist).
   Decided 2026-12-03: keep compatibility across beta builds; rule in `CLAUDE.md` "Code rules" and
   `CODE_RULES.md`. Packaging (item 1) adds a fixture of the previous released build per release.
6. **Onboarding with many HA entities.** Device and configuration suggestions (Layer 8 §6.5)
   are too many for a first-time administrator even in a small home (home, 2026-12-02: 73 open
   device cards). CA4-229 specified (planning `c0beecbf`): Layer 8 §6.5 "Goal device needs",
   multiple selection for Sensors and "Presentation by Room"; §6.6 `actuator_channel` and
   generated-producer fields; §11 goals step; §13 `goals/list` and the group `room_id` in
   `suggestions/list`; acceptance §16 "Goal-first onboarding"; scenarios S1–S19 in
   `reviews/CA4-229.md`. Implementation slices (ONB-1 backend, ONB-2 forms, ONB-3 panel) are
   still to do. B0 ships only after CA4-229 is implemented.

Follow-up after FIX-PANEL-HOME: support `zone_role_binding`, `declared_context_source` and
`guest_stay_defaults` edits when the panel offers them (Layer 8 §6.2).

CA4-245 navigation sequence (developer decision 2026-12-12, planning `8c6ece31`):
NAV-1 addresses, object pages and group pages, removing the details column;
NAV-2 goal flow structure; NAV-3 Conditions step; NAV-4 change set page;
NAV-5 first start and proposals. Each is one implementation slice.
GC-1 (developer decision 2026-12-14, after NAV-3): split into GC-1a, only
`quiet_hours.v1` binding, evaluator, producer and panel flow; GC-1b (`privacy`,
`opening_security`, `precipitation`, `wind`) waits for a new CA4. The split amends
D-AD-1. GC-1a done 2026-12-14 (`b056a14b`, e2e 6/6). Review finding for GC-1b
(Layer 8 §6.6 "Producer fields", Layer 2 §3.4 "Requirement sources"): the panel
producer flow (`frontend/src/panel.js` `_producerTemplates`) offers
`layer2.boolean_state` for every requirement without `fusion`; GC-1b must select the
source templates from the requirement's value contract (a numeric `wind` reading
needs the numeric slot templates).
GC-1b split (developer decision 2026-12-14, CA4-246 planning `3ace0441`): routine v1
admits only `light_state`, so `opening_security`, `precipitation` and `wind` are optional
bindings there. GC-1b1: `wind`/`precipitation` `reading` and `hazard_state` bindings and
evaluators, Layer 2 §3.4 "Hazard states" registration rules, canonical-unit breaking impact,
`privacy` rejection, panel variant by `/canonical_binding/kind` and the template finding above.
GC-1b2: Layer 2 §2.10 `security.alarm_mode` Sensor rules (CA4-126, not implemented) and
`opening_security`. GC-1c: the Layer 2 §3.4 attribute-row table (CA4-209, not implemented;
for example `weather` `wind_speed` as a `wind` reading). CA4-246 S10, S14 and S16 wait for the
`safety.weather_protection`, shading and `environment.external_exchange` descriptors.
GC-1b1 done 2026-12-14 (`c03153bb`, e2e 6/6). GC-1b1-FIX (developer decision 2026-12-14,
review finding, before GC-1b2): `_producerTemplates` offers `layer2.boolean_state` for every
boolean requirement, also `ambient_dark`, whose binding accepts only a hysteresis Fusion (Layer 8
§6.6 "Producer fields": never widen the contract); offer it only for a boolean requirement with a
fixed `fact_type`. Also: a restart test for the `wind`/`precipitation` branch of
`bootstrap_composed_impact.py`, and drop the dead `where is None` branch and rename
`validate_quiet_hours_contract` for fixed casa boolean claims.
GC-1b2 done 2026-12-15 (`1f260df0`, e2e 6/6). GC-1b2-FIX (developer decision 2026-12-15,
review finding, before GC-1c): `ActionGuard` carries `opening_security`-only fields (`alarm_key`,
`semantic_first`) and a nullable `passes`, and `failed_action_guards` calls
`opening_security_passes` behind a flag (V3-GENERIC-MECHANISMS; AGENTS.md principle 6). Make
`ActionGuard` one `capability_id` plus one snapshot evaluator for every guard. Also move the
identical successor-preview and staging-failure-tuple test helpers of the weather and
opening-security guard tests to `tests/v3/support/` (C-04).
The preflight found a reactivity defect from the same cause: `_delay_signature` and
`_continuation_signature` read only the Layer-2 `key` of each guard, so an alarm or casa occupancy
change never re-evaluated a guard-vetoed `opening_security` activation (Layer 5 §5.1 "Guard-vetoed
continuation", CA4-202). GC-1b2-FIX done 2026-12-15 (`23e10a41`, e2e 6/6): `ActionGuard` inputs
(`layer2`/`semantic`) feed admission and both signatures; CA4-202/S14 regression fails on
`4cbe214b` (0 admissions) and passes.
Order (developer decision 2026-12-15): GC-1c before NAV-4.
GC-1c scope (developer decision 2026-12-15): the attribute-row table with only the `weather`
`wind_speed` row, the one row with an implemented consumer (`wind` reading and hazard input); the
other eight Initial-V3 rows ship with their consumer slice (as G2 for CA4-126). CA4-248 (planning
`cb767495`): `PurposeTemplate.slot`, row template id `layer2.attribute.<domain>.<attribute>`, and the
panel reads the slot only from `slot`; GC-1c implements it.
GC-1c done 2026-12-15 (`3b7063fb`, e2e 6/6). GC-1c-FIX (developer decision 2026-12-15, review
finding): `attribute_prefill` selects its row by the literal attribute `"wind_speed"`, not by the
template's row, so a second row of one domain would always fail `template_not_applicable`
(V3-GENERIC-MECHANISMS); `attribute_rows.py` imports the private `_ENVIRONMENTAL_SLOTS` and two
function-local imports break the resulting cycle. Fix: the row comes from the `template_id`; the slot
and attribute tables move to one public leaf module. Also mark the CA4-209/S9 test.
NAV-4 done 2026-12-15 (`378e1492`; planning amendment 14 `e16923b3`); e2e 3/6. NAV-4-FIX (developer
decision 2026-12-15, review and e2e findings, before NAV-5): (1) an edit kept by a group Discard
because a remaining edit needs it joins that edit's group, not no group (§5.6 V5); (2) remove the
§6.3 preview "What changes" block, which repeats the grouped rows; (3) Reaction `replace` rows label
reference values by effective name through the read-only Reaction page mapping (`_renderField`),
one shared source; (4) `_stageGroupCreate` and `_stageDraft` store the draft captured before
`this._draft = null`; (5) `discardGroupEdits` is test-only (P-13); (6) "Discard all" clears without
per-group validation, unreachable `_reopenChangeGroup` branches, `_stageReactionRename` group lookup;
(7) e2e E2/E3: `_goalSelection`, `_goalPrompt`, `_goalPlace` are not reactive, so the goal click does
not re-render; (8) e2e E1: after Apply the panel returns to the opening address or the Overview
(CA4-245 amendment 15, planning `2916b3bb`, S48).
NAV-4-FIX done 2026-12-15 (`c0fece1c`); e2e 4/6 (E1 passes). NAV-4-FIX2 (developer decision
2026-12-15, review and e2e findings, before NAV-5): (1) a preview that resolves after the edits changed
is kept and Apply sends its stale fingerprint (e2e E2 trace: preview of 4 edits, apply of 5, backend
`conflict`); (2) a suggestion accepted as a nested level of a goal or form opens its own group
(`_startSuggestion`) instead of the consumer's (§6.6 "Nested creation"); (3) the open-draft apply
warning shows after "Add to changes"; (4) Person rows use the HA person's name (Layer 2 §2.8), Reaction
rows the composed name (Layer 2 §2.7), and no row repeats the kind label as a name; (5) NAV-4-FIX removed
the "returns to trial" statement and inverted the CA4-219/S2 test; §6.3 CA4-207 puts it in the effects
block; (6) after goal Review, Apply returns to `/heima/automations` (CA4-245 amendment 16, planning
`08232be4`, S49); (7) e2e E2 clicks a stale "Review changes (4)" line after Review.
NAV-4-FIX2 done 2026-12-15 (`64300883`, e2e 6/6). Review nits, fixed in NAV-5 (developer
decision 2026-12-15): the trial-statement filter names a non-existent `'adopt'` operation; the
"returns to trial" statement does not name its Reaction; "No field changes" shows only in groups with
more than one edit and also before the preview arrives; the NAV-4-FIX2 tests do not cite `CA4-245/S49`.
NAV-5 scope (developer decision 2026-12-15, spec check at `5ae9ebf1`): first start only, per Layer 8
§11 and CA4-245 amendment 17 (planning `be90e467`, S26, S50–S54): steps rooms → topology (Opening) →
goals → other devices ("Continue" for the visit) → people and notifications (recipient optional); the
map check stays out of B0. Plus the four NAV-4-FIX2 nits. The proposals part (CA4-245 S25, Overview
items to do) moves to I9: no Layer 5 proposal producer or `proposals/review` exists before I9 (P-13).
NAV-5 done 2026-12-15 (`ae5f10a5`, e2e 6/6). NAV-5-FIX (review findings): Recipient entry only in the
active first-start people step; a Python test keeps the panel Opening labels equal to the staging
tables. Done `a0b67c20`, e2e 6/6. Next: CA4-247 (dedicated spec session).
FIX-MUTMUT-BASELINE (found 2026-12-14 in the NAV-3-FIX `d3af7408` and NAV-3-FIX2 `ab72f872`
reviews; before GC-1, because GC-1 changes safety staging where C-08 requires mutmut):
`tests/v3/adapters/ha/test_active_cycle.py::test_recovery_baseline_waits_for_space_without_new_queue_loss`
passes alone and in its file, but fails in the mutmut baseline (`(5,)` != `(1,)`), so no mutant
ran on `stage_without_failing_edits` or the decoder. Find the test-isolation cause, fix it, then
run `v3-mutmut` on `adapters/ha/failing_edit_recovery.py` and the NAV-3-FIX decoder change.
Cause (Claude diagnosis 2026-12-14): not isolation. The module-wide `fast_room_exit` fixture sets the
generated Room vacancy dwell to `Window(0.04)`; when a test runs slower than 40 ms (always under
mutmut trampolines), the dwell matures between cycles. The full V3 suite under mutmut has three
failures: the test above (Fusion commits and seeds Room/casa occupancy: 5 seeds),
`test_failed_active_batch_retries_all_cycles_in_one_write` and
`test_next_cycle_runs_while_failed_global_closure_is_pending` (the dwell deadline job requests an
extra cycle). Fix (developer decision 2026-12-14, option 1): a `generated_room_exit` marker makes
`fast_room_exit` keep the generated dwell; the three tests use it. Done 2026-12-14 (`98c749ed`):
a 100 ms-per-cycle delay census found three more tests (six marked); both C-08 targets ran.
FIX-AMBIENT-MONOTONIC (tracked 2026-12-14, developer decision; decide at the next V3 drift
review): Fusion reads ambient `time.monotonic()` at `runtime/active_cycle_execution.py:1003`
(`fusion.run`) and `adapters/ha/active_cycle.py:510` (cutover), against `CODE_RULES.md` §11
("make clock visible"). Other monotonic readers use injected sources (`ClockSource`,
`resource_probe`). Behavior is correct (L0 §3.5: dwell runs on monotonic time); no defect.

Acceptance: a tester installs Heima from HACS on a clean HA, configures one room with a light
from the suggestions following the guide, sees health notifications on the phone, and downloads
diagnostics; an update to a later beta build keeps the configuration.

**Order and schedule (developer decision 2026-12-03).** B0 goes before the rest of I8: ONB comes
before N3. Codex works one slice at a time in this worktree.
- Week of 3–7 December: the developer decides item 5 (B-a), then Claude writes its process rule
  and updates `CLAUDE.md`; N4b is already reviewed (fix `6314fe6e`); deployment of I8 up to
  N4b at home and lab check of N2, P-RESTART, N4a and N4b (authorized 2026-12-03, waiting for
  access to the home network); Codex ONB-1
  (backend: goal device needs, `goals/list`, group `room_id`), then ONB-2 (forms:
  `actuator_channel`, generated-producer fields, Sensor multiple selection).
- Week of 8–12 December: Codex ONB-3 (panel: goals step, per-Room groups), then item 2
  (diagnostics), then item 1 (packaging, after item 5); Claude reviews the slices, runs the
  code-economy review before the release, and writes items 3 and 4.
- 14–17 December: acceptance above on a clean HA, deployment of B0 at home, release to testers.
- After the release the I8 order resumes: N3 (beta update), the `family_options` CA4, N5, N8,
  I8 deployment and acceptance, then I8b and I9. The Codex prompt of each slice is written at its
  start against the current HEAD; N3 is broken down into commits at its start (I8 item 5).

**Release to testers (developer decision 2026-12-28, option B).** `v3.0.0b1` (tag 2026-12-16)
reached no tester. Testers receive the first beta after the whole inverted configuration: ARCH-3,
BOOT-DROP, RC-6, RC-CLEAN, CA4-255..258 (Persons, Sensors, Actuators, confirmation page) and GP-2.
Because: testers then start with derived configuration, and no migration of hand-made Persons and
devices into the derived form is needed (precedent D-RC1-1/2, removed by ARCH D-ARCH-6). Until that
release every ARCH slice resets the storage (ARCH_SPEC D-ARCH-7); from that release item 5
(compatibility across beta builds) applies again. Before the release: home deployment, the
acceptance above on a clean HA, a new `v3.0.0b<N>` tag. Work runs in two threads: ARCH-2/ARCH-3
implementation, and in parallel the slice plan for CA4-255..258 and GP-2 (no code until ARCH-3).

### I8b. Resident follow-up (after I8, decision 2026-12-01)

`reaction.follow_up` (L5 §6.0 "Resident follow-up operational event", L0 §4.5.1, L6 §9.1):
`prepared` intent with a bounded acknowledgement wait, occurrence, and `interrupted_before_outcome`
finalization at restart. Spec and acceptance to be broken down at the start of the step.
Also from I8 (re-slice 2026-12-02): `residents` audience resolution (L6 §5.2) and the L6 §6.1
family tables with their bootstrap check, whose first consumer is this kind.

### RH. Runtime resource health in the live runtime (done 2026-12-10; after FIX-L0-DIAG-EMIT, before I9)

Goal: a live `RuntimeHealthSnapshot` (L0 §9) with its three consumers: the retry-queue budget
(L0 §4.6), the `probe_stale` degradation code (L0 §9, CA4-236 S11) and the §10 Runtime health
telemetry section. Layer 3 admission (L3 §5.3) is its later consumer in I9.

At `821ee448` the pieces exist but have no production instance: `RuntimeResourceHealthOwner`
(`runtime/resource_health.py`), `refresh_resource_health` and the cgroup v2/portable probe
(`adapters/ha/resource_probe.py`), `HACycleResourceTiming` (`adapters/ha/cycle_resource_timing.py`)
and `RuntimeResourceHealthPublisher` (`runtime/resource_health_publication.py`). The live queue
capacity comes from `retry_queue_budget(None)`, the floor (`active_cycle_execution.py:407`).

Trigger decided by CA4-237 (planning `9f48f028`, L0 §9 "Refresh trigger"): one refresh at the
owner's bootstrap, then one per tick of the §4.4 60-second recurrence, off the event loop, one in
flight; a tick that finds one in flight counts as a failed refresh; publication after every
refresh; stale means `probe_stale`. Scenarios CA4-237 S1–S8.

Slices (to be broken down at the start of the step):
1. One process-scoped owner instance; cycle timing at the meaningful-intake and result-commit
   boundaries (one O(1) sample per cycle, L0 §9 and §13).
2. Refresh on the CA4-237 trigger, off-loop; publication recomputes the retry-queue budget.
3. `probe_stale` open/close per L0 §9 (CA4-236 S11) and the §10 Runtime health telemetry
   section in diagnostics.

Implemented in one slice: process-scoped owner, continuity-tick refresh, live
retry-queue budget, cycle samples, degradation projection and diagnostics. CA4-237
S6 remains with Layer 3 admission in I9; CA4-236 S14 remains with the Layer 5
follow-up.

### I9. First learned proposal end to end

`ActuationRoutinePatternModel-v1` on the data collected since I7 → proposal → review in the
panel → consent → active Reaction. Spec and acceptance to be broken down at the start of the step.
Includes the panel proposal review moved from NAV-5 (decision 2026-12-15): proposals only in the
Overview's items to do, Automations shows one count line linking there (Layer 8 §5, CA4-245 S25).

### I9b. Light compensation for the room's lamps (CA4-222, decision 2026-12-01)

Right after I9, on the same foundations (derived L3 instances and the adoption chain). Spec closed
in planning `cc35a440` (review `docs/specs/v3/reviews/CA4-222.md`, 24 scenarios). Content: the L3
`light_contribution` profile of `EnvironmentalEpisodeLearner` with `StratifiedResponseModel` and
its calibration; the derived instance per lux Sensor; the adoption chain of L2 serving roles
(`pinned`/`bounded_adaptive`, an out-of-bound revision is rejected); the
`illuminance.light_compensation.v1` formula, channel inputs and serving roles in L2 §5.3; the core
derivation `light_compensation.<sensor_id>` (L2 §2.6.3); `ambient_dark` on the compensated fact
(L5 §3.2); the CA4-209 prefill and the non-blocking warning (L8 §6.6). The L2/L5/L8 parts have no
effect without the L3 part (seed = no compensation), so they are not done earlier. Until then the
kitchen uses the manual exit threshold (770 lx). To verify at the start: whether channel state is
already published when Fusions are evaluated in the same cycle. After I9b: CA4-223 (control toward
an illuminance setpoint, `TODO` in planning today), to be specified before any code.

### I9c. `presence`, `occupied_without_residents` and `activity` claims in the active cycle (decision 2026-12-01)

After I9b. Today the active cycle resolves only `room_occupancy` and `casa_occupancy`
(`semantic_occupancy_cycle.py`); `presence`, `occupied_without_residents` and the four `activity`
profiles exist only as staged definitions (validation, DAG, fingerprints).

- **Spec:** Layer 4 §9.2 (`presence`, CA4-120; `occupied_without_residents`, CA4-122), §9.3
  (`presence.departure/return` episodes), §9.4–§9.7 (`activity` kernel and the `cooking`,
  `sleeping`, `relax`, `working` profiles), §6 (signal gateway); Layer 8 §10 (`Household presence`
  and `Activity` entities), §5.5 (avatar, CA4-189).
- **Order:** `presence` → `occupied_without_residents` → `presence` episodes → `activity` kernel
  with the direct anchors (`cooking`: `appliance.cooking_heat_source_active.*`; `sleeping`:
  `sleep.session_active`) → HA entities → avatar. The `presence`/`occupied_without_residents`
  order is already fixed in the CA4-118–126 sequence below.
- **Known limit:** `relax` and `working` accept only `indirect.semantic_assist.v1` (L4 §9.6–§9.7,
  L3 §4.4 contracts `activity.<id>.indirect.v1`). Without the L3 learners that produce these
  signals they publish only `available=False`, as the `positive_only` mode requires; the learners
  are not in this slice.
- **Clarify in planning before the avatar part:** L8 §5.5 selects the avatar from a *casa-scoped*
  `activity.sleeping|working|relax` claim with value `True`, while L4 §9.5–§9.7 defines these
  profiles as *room-scoped* with value `active`. Open a CA4 or a clarification; do not resolve it
  in code.
- **Lab acceptance:** departure/return of the last resident changes `presence` and its HA entity
  and emits the episodes; a guest in the house with no resident home gives
  `occupied_without_residents = True`; a cooktop turned on gives an active `activity.cooking` in
  the kitchen; after a restart the entities are `unavailable` until the first committed value.
- Spec and microtasks to be broken down at the start of the step, after a fresh spec check.

### I10 and later

Learned exit delay, other Initial-V3 descriptors, map, history and explanations, light color and
brightness facets (with the decision on restore after a switch cycle). The order is decided when I9
closes.

## Planning reconciliation 23d3e9d — 2026-10-21

Before resuming A3, fix two violations of the now authoritative contract: the missing reserved
`system.health` claim and two candidate Sensors on the same readable signal path. Each fix is a
separate block with a failing regression, the five techniques, the full V3 gate and a commit. The
rest of the CA4-133–150 impacts is classified in `testing/SPEC_RECONCILIATION_20261021.md` for
A4/B1/C1/C2/D2. Then continue A3, A4, B1 and C1 in the dependency order already defined below.

## CA4-118–126 integration — dependency order (2026-10-19)

These items are future work, not subsystems implemented in this block. The
[spec review](reviews/PEOPLE_MODEL_SPEC_REVIEW_20261019.md) records the decisions still needed; do
not anticipate their outcome in code.

1. **Layer 0/1 base and authenticated ingress:** complete A1–A4 below, then the verified
   assignment of `UserActor` at the HA boundary, request control and the manual adapter with a
   non-forgeable proof. The provenance types and staged claims are aligned, but they grant no
   authority.
2. **Layer 2 registries:** compose `Person`, person Sensors and the `presence.household` fusion
   together with the house `occupancy.physical`; add the declared producer
   `household.guest_stay`/`household.planned_absence`, the calendar requirements and the persistent
   declarations. First close the findings on the evidence namespace and on the classification proof.
3. **Layer 4 semantics and Layer 3 learning:** resolve in order `occupancy`, `presence`,
   `occupied_without_residents`; use the two context facts for historical censoring and live
   abstention, after the decision on the difference between slot and subject.
4. **Layer 5 programs:** integrate resident consent, manual control, pause of absence programs,
   comfort trajectory, presence simulation and `safety.posture_check` only after the upstream
   facts. Resolve the 14-day limit and the recovery parameters before activation.
5. **Layer 6 delivery and Layer 8 UI:** compose recipients, audiences, house endpoints and text
   registries; then connect the reachability projection to the Layer 0 last resort, the
   declaration commands, the read-only entities and `UserControlScope`. Verify restart and
   generation change with the agreed projection.

State verified on 2026-10-19: implementation `feat/v3-implementation` (HEAD from `git log`,
CA4-118–126 block documented here); authoritative specs in `../ha-heima-component-v3-planning` at
`bea1204`, clean working tree. The [preliminary review](testing/V3_FULL_REVIEW_20261019.md) keeps
the collected findings but its development order is superseded. The normative specs are the
registry and the Layer 0–6/8 contracts of the planning worktree; a checkpoint or a green suite does
not replace contract acceptance.

## Real state and progress rules

- Layer 0/1 primitives, the SQLite schema and a cycle owner limited to lossless fact batches
  exist. Room, Zone, Topology and Sensor are candidates. The HA bootstrap conservatively opens a
  process gap. There is no active manifest; no HA source feeds a complete durable cycle yet.
- The table schema for facts, clock, loss and baseline is prepared at bootstrap, but this does not
  prove that the respective obligations are composed and written. The current owner admits batches
  of prepared events and markers of empty cycles; independent audit and loss are not composed yet.
- The collision between explicit Opening names is fixed. The check of composed effective names with
  the fallbacks of the shipped languages remains open.
- An isolated HA read can verify the adapter before activation, but it is **not** a proof of an
  active cycle, complete intake or gap closure.
- Candidates stay distinct from the active configuration. No fictitious record replaces a Layer
  2–6 definition that is really staged and validated. Gap closure and historical completeness
  require a complete inventory of active producers, authentic fresh intake, durable obligations and
  proof of an active composed generation.

For every behavioral block: rebuild the requirement from the current planning, first write a
regression that fails for the bugs, apply the five techniques with proportional rigor (P-14) and
mutation testing with mutmut (C-05); run targeted tests, the full V3 suite, Ruff lint and format,
mypy, `git diff --check`, the diff review, and update `WORKING_CONTEXT.md` and the evidence.
Complete a verified block with a DCO commit. Live tests use only the isolated HA V3 instance. No V2
changes, and no implicit push, merge or deployment.

## Phase A — complete the Layer 0/1 base

### A1. Admission owner and complete inventory — **in progress**

- **Depends on:** fact-only owner, `StateAcceptanceCoordinator`, `CycleAppendAccounting`,
  `FactRetryQueue`, `SQLiteWriterHost`.
- **Reason:** today a fact/marker COMMIT includes already prepared events and empty cycles, but
  not independent audits or the whole producer set. It cannot certify a source or a complete cycle
  (Layer 0 §§4.1, 4.4, 4.6; Layer 1 §3).
- **Result:** one coordinated admission assigns the append order, records the obligation before
  the queue and keeps errors and missing producers as explicit blockers. The producer inventory is
  typed and comes only from a validated generation; without it the proof stays incomplete.
- **Acceptance:** no admitted append/audit/event is omitted; truly empty cycles have a verifiable
  boundary; no fact-only success grants `inventory_complete`, a watermark or gap closure.
- **Required tests:** state/event/empty/audit and failed-admission matrix; order/zero/last-append
  boundaries; MC/DC of completeness; obligation-preservation properties; mutants that omit a
  record or accept a partial inventory. Real SQLite for later receipts.
- **Unblocks:** A2 and the complete-cycle proof, still without HA intake.

First sub-blocks completed: the fact-only owner rejects an independent obligation recorded before
the seal or before dispatch and records an accounted marker also for a cycle completed without new
facts; evidence in `testing/A1_INDEPENDENT_OBLIGATION.md` and `testing/A1_EMPTY_CYCLE_MARKER.md`.

The storage path for already prepared events is now present and verified in
`testing/A1_EVENT_BATCH.md`. Still missing: authentic admission from an active producer, with
family-specific deduplication, and the writing of independent audit obligations; A1 is not
concluded.

**Dependency boundary:** A2 uses the already verified A1 mechanism and keeps failing closed for
unproven audits and producers. Final acceptance of the A1 inventory requires C3 (a valid and active
Layer 2–6 generation) and D1 (fresh intake and the complete producer set). Outbox and hold audits
require their real owners; no placeholder records are built to anticipate this proof. This does not
anticipate Layer 3–6 development: the Layer 0/1 persistence mechanisms continue in A2–A4.

### A2. Atomic persistence, overflow and exact receipts

First sub-block completed: `QueueAttemptBatchWrite` composes atomic SQL from an original snapshot
of the queue for bindings, stream/global loss, facts and cycle markers, and baseline seeds. Tests
with a held writer cover losses arising during a previous write; evidence in
`testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. The second sub-block handles leases with several cycles
and probes the previous cycle in the transaction that declares the loss after an uncertain
receipt; it rejects partial or changed results. A third sub-block, `OverflowCycleOwner`, accounts
for a single cycle with overflow before dispatch: it records facts, loss and marker, verifies the
original lease and acknowledges the queue only after the matched settlement. Evidence in
`testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. The fourth sub-block connects two fact-only cycles when
the second discards a fact of the first write still in flight: exact/absent probe, original
disposition and matched settlement are verified in `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`.
The uncertain receipt of the follow-up now uses an exact/absent probe of the whole batch and
re-authenticates the same lease in the settlement; proof in the same document. Partial eviction of
the old batch is also reconciled: a retained fact in the original cycle when absent, a probe of the
whole batch when already durable. Global overflow arising during the old write is now composed with
a stable epoch ID and an exact/absent probe of the epoch and the cycles.
The batch probe now includes the baseline seed and the global generation; it rejects missing
seeds, changed invalidations and two seeds of the same key. Proof in
`testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`.
`OverflowCycleOwner` now links a caller-supplied seed to the original held reference, omits it if
that fact is discarded and commits it atomically with facts, loss and marker. Freshness authority
stays with the producer and the in-flight owner does not compose seeds yet.
A successor batch can now include in its own lease predecessor references from the uncertain
receipt: it atomically proves the previous batch as exactly durable and writes only the new cycles.
The owner uses it to admit a further group while reconciling.
The probe now also covers batches with only facts/cycle markers, without loss or baseline metadata,
and distinguishes absence, exactness and partial state.
The in-flight owner now composes several completed cycles behind the first write, with distinct
markers and obligations. Admission during an uncertain follow-up is possible in a further group of
cycles, both while the worker writes and after a failed/uncertain receipt. The previous group is
proven exact or absent before the next transaction. Compaction of obligations during a long outage
remains.
`AccountingInventory` can now release the object of a discarded fact/audit while leaving the
sequence pending; only the matched SQL callback can resolve a forgotten prefix as a declared loss.
Evidence in `testing/A2_COMPACT_PENDING_ACCOUNTING.md`. `OverflowCycleOwner` now links the
effective evictions to that prefix, retains only queued facts and merges loss obligations per
stream; the append counter no longer retains a set of ordinals. The same discipline remains to be
applied to the in-flight owner, and cycle boundaries in the queue remain to be bounded.
The owner now reuses the same perimeter after a clean success, including cycles without loss and
ordinary uncertain receipts; a new cycle without loss does not require the already acknowledged
previous marker to stay in the queue.
The in-flight owner now compacts the discarded facts before the follow-up attempt, with one loss
obligation per admission group and a forgotten prefix tied to the SQL callback. Remaining: cohorts
already attempted and uncertain during repeated retries, cycle boundaries in the budget and the
baseline.
When a follow-up ends successfully while a new cycle has already been admitted, the owner now
releases the records of the confirmed group and keeps the late loss bounds for the next group. The
callback uses the forgotten prefix frozen at dispatch; tests with a held worker and a loss in the
next cycle in `testing/A2_COMPACT_PENDING_ACCOUNTING.md`.
Audit events now have an explicit record both in `OverflowCycleOwner` and in the in-flight owner,
with the same atomic receipt as the fact/loss/marker; proof in
`testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. None of these sub-blocks gives authority to producers or
completeness to the A1 inventory.

A2 verification of 2026-10-20: the three cycle owners now use canonical boundaries loaded in the
shared budget; the in-flight owner also composes seeds, global loss and successor cohorts. A prefix
with an uncertain receipt but exact SQL is accounted for before the next cycle, without retaining a
growing chain of proofs. The audit of the mechanisms against Layer 0 §§4.2, 4.4 and 4.6 found no
concrete deviation; details and limits in `testing/A2_CONTRACT_AUDIT.md`. HA/health wiring, the
historical reader and the ordered stop remain in the runtime blocks A3/A4 respectively. The spec
finding `F-L0-06` stays pending for the A3 watermark decision.

- **Depends on:** the already verified A1 admission/accounting mechanism and the tables created at
  bootstrap; full producer authority stays a D1 gate.
- **Reason:** queue losses, baseline invalidation, audits and continuity must stay consistent with
  facts and markers even while a write is in flight (Layer 0 §§4.1, 4.4, 4.6).
- **Result:** the transaction and retry owner composes the required writes, treats the original
  loss and the loss metadata separately, and confirms only the membership of the SQL callback
  matched to the original COMMIT.
- **Acceptance:** error, cancellation, protected overflow and uncertain COMMIT do not advance queue
  ack or watermark; replay uses the same references and is idempotent; a new loss is not erased by a
  previous write.
- **Required tests:** real SQLite with a held writer and failpoints before/during/after COMMIT;
  budget boundaries and concurrent orders; MC/DC of the receipt gates; non-regression and replay
  properties; mutants on membership, order and loss. Measure the cost of mass eviction in the lab
  without introducing an unapproved threshold.
- **Unblocks:** A3, verifiable shutdown and durable continuity.

### A3. Watermark, coverage and Layer 0/1 historical read

- **Depends on:** A1–A2.
- **Reason:** the process, clock, stream and queue SQL partly exist, but no reader composes all
  incompleteness causes with the retained records (Layer 0 §§4.1, 4.3–4.4).
- **Result:** watermark from a complete accounted prefix; one historical read per record,
  retention, process gap, clock gap, queue/global loss, stream validity and baseline. Unproven data
  stays `unknown`.
- **Acceptance:** no query crosses a gap while declaring complete coverage; truncation, time
  bounds and replay are consistent; a cycle without all producers does not advance the watermark.
- **Required tests:** table of gap and retention combinations; inclusive/exclusive bounds; MC/DC
  of the completeness predicates; monotonicity properties and impossibility of "resurrecting"
  invalidated records; mutants of clipping, watermark and cause union; on-disk SQLite and restart.
- **Unblocks:** an end-to-end historical check once active intake exists.

### A4. Runtime cycle, clock, recovery and ordered stop — **mechanisms completed**

- **Depends on:** A1–A3; the connection to real producers follows B1/C3.
- **Reason:** the time and interruption primitives do not yet have a lifecycle owner that
  controls intake, evaluation, drain, closure and stop (Layer 0 §§3.5, 4.1, 4.4, 7–9).
- **Result:** a Layer 0/1 runner with one cycle instant and a generation held per cycle,
  `previous_cycle` and current view without mixed reads; conservative restart/clock discontinuity;
  clean stop only after drain and proof of durability. Functions that depend on Layers 5/6 stay
  explicitly unaccepted until phase D.
- **Acceptance:** no generation change mid-cycle; no gap closed by a mere marker; crash and
  incomplete stop reopen/serve incomplete coverage; no blocking I/O on the HA event loop.
- **Required tests:** start/stop/crash/restart, clock forward/back, empty/busy cycle matrix;
  window and drain bounds; MC/DC of clean stop; snapshot and idempotence properties; fence mutants;
  real process kill around the SQLite boundaries.
- **Unblocks:** connection to the real HA adapter and milestone M1.

Verification of the isolated mechanisms: `testing/A4_MECHANISM_CLOSURE.md` (2026-10-23). A4
completion does not yet certify M1 as a whole, nor the wiring of the B1/C3/D1 producers or the
Layer 5/6 functions of phase D.

**Milestone M1:** Layer 0/1 mechanisms with invariants and persistence verified in isolation. It
is not yet "working with real HA" and closes no gap: a validated active source is missing.

## Phase B — cross the HA boundary with the minimum Layer 2 needed

### B1. Real Sensor ingress from the isolated HA V3

First sub-blocks: pure assessment of Sensor availability conditions
(`testing/B1_SENSOR_ASSESSMENT.md`) and in-memory State/attribute/calendar reader
(`testing/B1_HA_SENSOR_READER.md`). The bridge `testing/B1_SENSOR_ADMISSION.md` builds a
`HouseFact` with the held source and generation; the probe in the HA V3 lab verified real State,
`last_reported`, unit drift and facts. Remaining: the active calendar source and the connection to
the D1 queue/inventory. The first mechanism of the calendar timeline is verified in
`testing/B1_CALENDAR_TIMELINE.md`. The `active_now` view frozen at the Sensor boundary is verified
in `testing/B1_CALENDAR_SENSOR_VIEW.md`. Asynchronous fetch/parse from `calendar.get_events` is
verified in `testing/B1_HA_CALENDAR_PROVIDER.md`. Scheduling per change/boundary and the probe with
a real calendar in the lab are verified in `testing/B1_CALENDAR_REFRESH_LIFECYCLE.md`; the
connection to the valid generation and to the active cycle with a complete inventory remains.

- **Depends on:** M1; Sensor/Room/Zone/Topology candidates, without activating them.
- **Reason:** Layer 0/1 cannot prove fresh intake with invented test ports. An authentic Layer 2
  ingress is needed before the rest of the registries (Layer 2 §§3.1–3.3, 4; Layer 1 §§3–4).
- **Result:** adapters for HA State/attribute/calendar and Sensor interpretation into
  `HouseFact`/`Provenance`, with unit, age, bounds, unavailable, source-shape drift and diagnostics.
  The proof uses real HA objects in the lab.
- **Acceptance:** absent, stale, non-numeric, out-of-bounds or incompatible data produce the
  prescribed outcome; a current HA read is not passed off as a new device measurement; candidate
  configuration does not become active through the probe.
- **Required tests:** source/shape/validity table; age and bounds ±epsilon; MC/DC of the
  availability gates; unit/provenance properties; mutants; probe and live scenario only in the
  isolated HA V3 instance.
- **Unblocks:** the real data path to the runner, conditional on a valid manifest; makes the gap
  between M1 and M2 measurable.

**Milestone M2 (partial):** Layer 0/1 and minimal Layer 2 process real HA input in the lab, but
without an active manifest they do not declare an active cycle, complete fresh intake or complete
history.

## Phase C — valid composed generation before activation

### C1. Complete the Layer 2 RegistryGeneration

The composition of one candidate for spatial registries, Persons, declared context, Sensors,
Fusions, Actuators and the Recovery set is verified in `testing/C1_REGISTRY_CANDIDATE.md`.
Remaining: semantic fingerprints and manifest, cross-layer index, atomic commit and activation in
the lifecycle. The unit check of Formula claims follows CA4-153 (`668c43d`): a typed value contract
and a four-argument validator. The type and the pure numeric validators are verified; DAG
derivation and registry integration remain in C1.
The semantic fingerprints of Person and Actuator are now exposed in their immutable inventories
(`testing/C1_PERSON_ACTUATOR_FINGERPRINTS.md`); the impact comparison between generations remains
to be built.
The resolved Fusion semantic fingerprint is verified in
`testing/C1_FUSION_SEMANTIC_FINGERPRINT.md`.
The resolved Sensor semantic fingerprint is verified in
`testing/C1_SENSOR_SEMANTIC_FINGERPRINT.md`. The impact comparison, complete definition
fingerprints and the composed manifest remain open beyond the local Layer 2 delta.
The local Layer 2 delta between candidates, with transitive DAG closure and rewrite/termination
addresses, is verified in `testing/C1_LAYER2_IMPACT_DELTA.md`. Remaining: cross-layer
classification, administrative confirmation, the manifest and the atomic cutover.
The `previous_cycle` declarations and the selection of Fusion resets/retention are prepared by a
verified pure plan in `testing/C1_LAYER2_CUTOVER_PLAN.md`; applying it to the runtime owners,
including re-arming the preserved timers, remains to be implemented.
The pure rebinding of unaffected Fusion state to the new generation is verified in
`testing/C1_FUSION_STABILITY_REBASE.md`; the timer still has to be re-armed by the cycle owner at
the cutover.
Elapsed re-arming with an unchanged deadline, immediate re-evaluation if already expired and
settlement of an unrepresentable deadline is verified in `testing/C1_FUSION_CUTOVER_REARM.md`. The
connection to the atomic cutover of the composed generation remains.
Serial application of the plan to Fusion timers/states, with immutable results to install in the
new owner, is verified in `testing/C1_FUSION_CUTOVER_APPLY.md`; the durable manifest and the
handover of owners between cycles are missing.
The new Fusion owner installs the prepared retained state once, before the first cycle and for the
correct composed generation; proof in `testing/C1_FUSION_CUTOVER_INSTALL.md`. The atomic owner
handover at the cycle boundary remains.
The complete Layer 2 definition fingerprint, distinct from the semantic fingerprints, is verified
in `testing/C1_REGISTRY_DEFINITION_FINGERPRINT.md`. The durable Layer 2 record uses exactly those
bytes and their SHA-256; staging and SQL roundtrip are verified in
`testing/C1_LAYER2_DURABLE_RECORD.md`. Missing: reversible decoding, the validated composition with
Layers 3–6 and the cutover of the composed manifest.
The history reader now also verifies the SHA-256 of the Layer 2 bytes at restart; proof in
`testing/C1_LAYER2_READ_DIGEST.md`.
The Layer 2 envelope reader verifies type, fields and resolved fingerprints and returns two
immutable canonical sections; proof in `testing/C1_LAYER2_ARCHIVE_ENVELOPE.md`. Remaining: typed
reconstruction and staging against core registrations and fresh HA snapshots.
Room/Zone/role/Opening declarations are now rebuilt typed and restaged against a fresh HA
snapshot; proof in `testing/C1_SPATIAL_ARCHIVE_DECODE.md`. The other Layer 2 registries remain.
Persons, calendar sources of the declared context and guest defaults are now rebuilt typed and
restaged against fresh HA inventories; proof in `testing/C1_CONTEXT_ARCHIVE_DECODE.md`.
Archived Actuator definitions are now rebuilt typed and restaged against core bindings and current
HA snapshots; the Recovery set follows the three expected policies. Proof in
`testing/C1_ACTUATOR_ARCHIVE_DECODE.md`.
Typed reconstruction of Sensors and Fusions is now implemented in
`decode_layer2_sensor_inventory.py`, `decode_layer2_fusion.py` and
`restage_supported_layer2_archive.py`, with dedicated tests in `tests/v3/storage`. The composition
and activation of the complete cross-layer generation remain.
The canonical impact record of the composition binds the base, the fingerprints of the five layers
and the ordered causes; proof in `testing/C1_COMPOSED_IMPACT_RECORD.md`. Missing: the
classification of cross-layer consumers and the confirmation/activation of the manifest.
The pure confirmation guard checks the active base, the reviewed fingerprint and the integrity of
the preview; proof in `testing/C1_IMPACT_CONFIRMATION_GUARD.md`. The guard remains to be connected
to the authenticated command.
The check of the preview and the confirmation now runs in the SQLite transaction of the manifest,
with an identical retry without writes; proof in `testing/C1_CONFIRMED_COMPOSED_SQL.md`. Remaining:
command authentication, cross-layer validation and the swap of owners at the cycle boundary.
The composed command now goes through the shared writer host and returns its result only after the
matched settlement; proof in `testing/C1_COMPOSED_WRITER_HANDOFF.md`.

The core producers derived from `Person` now generate one evidence Sensor per person, the
`presence.household` Fusion for tracked residents only, and the claim without a rule in the
zero-tracked case; proof in `testing/C1_PERSON_PRODUCERS.md`. Remaining: the initial unavailable
emission, the HA diagnostics and the complete composition/activation of the generation.
The builder of the initial unavailable fact and of the internal diagnostic, bound to the active
generation, is verified in `testing/C1_INITIAL_UNAVAILABLE_PRESENCE.md`; the one-time call from the
activation lifecycle, with admission and publication of the diagnostic, remains.
The preparation of the declaration commands `household/declare` and `household/end` is verified in
`testing/C1_DECLARATION_COMMANDS.md`; their authenticated ingress and the use of the writer host
remain to be connected.
Append-only SQLite storage of declarations, with an atomic revision, exact retry per
`operation_id` and read after restart, is verified in `testing/C1_DECLARATION_SQLITE.md`.
The transactional handoff to the writer host is verified in `testing/C1_DECLARATION_WRITER.md`;
the authenticated websocket command and the publication to the cycle evaluator remain.

First Actuator candidate sub-block: endpoint/Opening/channel and Recovery identity frozen in
`testing/C1_ACTUATOR_CANDIDATE.md`. Fusions, the core binding registry, cross-registry effective
names and the complete composition remain open.
The non-formula Fusion candidate validates claims, references, coverage and DAG in
`testing/C1_FUSION_DEPENDENCY_CANDIDATE.md`; Formula and real evaluation remain open.
Stability shapes and cumulative latency summaries are verified in
`testing/C1_FUSION_STABILITY_PATHS.md`; the dwell/grace runtime remains open.
The bootstrap-only Formula catalog and the JSON boundary are verified in
`testing/C1_FORMULA_REGISTRY_CORE.md`; the Formula binding with `previous_cycle` permissions and
core destination is verified in `testing/C1_FORMULA_FUSION_BINDING.md`. Core formulas and
execution remain open.
The common Formula execution boundary, including availability floors, result validation and
confidence, is verified in `testing/C1_FORMULA_RESULT_BOUNDARY.md`; integrated Fusion evaluation
remains open.
The four generic mechanisms now have a pure evaluator for availability, votes and confidence in
`testing/C1_GENERIC_FUSION_EVALUATION.md`; emission, stability and integrated Formula evaluation
remain open.
The Fusion source route has a stable fingerprint verified in
`testing/C1_FUSION_ROUTE_FINGERPRINT.md`; the derived fact is not emitted yet.
The three confidence functions are now centralized in Layer 1 and used by the Formula/Fusion
evaluators; fix verified in `testing/L1_CENTRAL_CONFIDENCE.md`.
The analyzer port with a variable route and an active-generation guard is verified in
`testing/C1_VARIABLE_ROUTE_PRODUCER.md`; the C1 composer still has to bind it to the authentic
Fusion claims.
The assembly of one Fusion fact from evaluation, route and active port is verified in
`testing/C1_FUSION_FACT_COMPOSITION.md`; dwell/grace, the DAG cycle and the generational composer
remain open.
The pure dwell/grace core with tokens and deadlines is verified in
`testing/C1_FUSION_STABILITY_RUNTIME.md`; the `AtJob` adapter and the DAG cycle remain open.
The elapsed `AtJob` adapter is verified in `testing/C1_FUSION_DEADLINE_ATJOB.md`; the callback
still has to be connected to the targeted DAG recomputation.
The targeted recomputation order for each Fusion rule is frozen at staging in
`testing/C1_FUSION_TARGETED_DAG_ORDER.md`; the callback still has to run the cycle and publish the
outcomes.
Admission of analyzer facts with a variable route shares index, order, deduplication and
diagnostics with the state fact coordinator; proof in `testing/C1_VARIABLE_ROUTE_ADMISSION.md`.
The Fusion cycle remains to be connected.
Fusion input resolution keeps the configured positions, uses previous-cycle memory only for
Formula self-memory and materializes unavailable absences only for evaluation; proof in
`testing/C1_FUSION_INPUT_RESOLUTION.md`. Binding the ports to the cycle remains.
Live views are now connected to the state index and the sealed snapshot through a validated
WHAT+WHERE key; proof in `testing/C1_FUSION_LIVE_INPUT_VIEWS.md`. Remaining: the authentic
producer fallback and running the callback under lease.
The unavailable fallback of a missing input now uses the authentic Sensor or Fusion port of the
active generation without publishing a fact; proof in `testing/C1_FUSION_UNAVAILABLE_FALLBACK.md`.
Running the DAG remains.
A Fusion step resolves live inputs, builds the authentic candidate and computes dwell/grace
against the last committed output without effects; proof in `testing/C1_FUSION_RULE_STEP.md`.
Remaining: serial application of timers, admission and forwarding in DAG order.
Deadline settlement discards the pending state if a new arm is not representable, keeping the
token counter; proof in `testing/C1_FUSION_DEADLINE_SETTLEMENT.md`.
The serial Fusion cycle owner runs the DAG after the intake barrier, publishes and forwards every
ancestor before its descendants, and verifies generation/token of callbacks for targeted
recomputation from fresh inputs; proof in `testing/C1_FUSION_CYCLE_OWNER.md`. Remaining: connecting
the callback to the external lease and composing the complete C1 generation.
The elapsed callback now has a bridge that opens and closes the `Layer01CycleRunner` lease, seals
the declared final facts and aborts on errors; proof in `testing/C1_FUSION_DEADLINE_CYCLE.md`.
Remaining: HA adapter wiring and the C1 composer.
The JSON configuration of the core Formula `physical_evidence.weighted_evidence` is compiled into
an immutable type with validated indexes, weights and thresholds; proof in
`testing/C1_PHYSICAL_EVIDENCE_CONFIG.md`. Remaining: Sensor profile binding, evaluation and core
registration.
The pure physical evidence evaluation reduces correlated groups, discards conflicts and computes
the immediate shortcut, thresholds and categorical confidence; proof in
`testing/C1_PHYSICAL_EVIDENCE_COMPUTE.md`. Remaining: Sensor binding and registration in the core
catalog.
Staging of `Person` classifications with role and user link checks the IDs against HA registry
snapshots and freezes the candidate maps; proof in `testing/C1_PERSON_CANDIDATE.md`. Remaining: the
derived core producers and inclusion in the composed generation.
The declared calendar sources of §2.9 and the guest room defaults are immutable candidates with
verified HA/Room references and separate classifiers for the two facts; proof in
`testing/C1_DECLARED_CONTEXT_CANDIDATE.md`. Remaining: the frozen Layer 0 calendar view and the two
runtime computations.
The declared sources now generate one `CalendarViewRequirement` per category/calendar pair, with a
fixed horizon of one hour or 14 days; proof in `testing/C1_DECLARED_CALENDAR_REQUIREMENTS.md`.
Remaining: the connection to the cache and the two runtime computations.
The frozen calendar view captures active/future reads from the cache after the first refresh per
entity, keeps the `failed` state and computes a canonical fingerprint; proof in
`testing/C1_FROZEN_CALENDAR_VIEW.md`. Remaining: the connection to the composed cycle and the two
runtime computations.
The runner now exposes the frozen view only under an active lease and after the already captured
intake barrier; proof in `testing/C1_CALENDAR_VIEW_CYCLE_LEASE.md`. Remaining: the computations of
the two declared facts and inclusion in the composed cycle.
The pure computation of `household.guest_stay` merges active windows and panel declarations, keeps
calendar unavailability unless a declaration is active and filters removed Rooms; proof in
`testing/C1_GUEST_STAY_EVALUATION.md`. Remaining: persistence/authorization of declarations and
integration in the composed cycle.
The pure computation of `household.planned_absence` merges calendar intervals and active
declarations, coalescing overlaps/adjacencies and limiting the final end to the 14-day horizon;
proof in `testing/C1_PLANNED_ABSENCE_EVALUATION.md`. Remaining: integration in the cycle and
persistence/authorization of declarations.

- **Depends on:** B1 and existing spatial candidates.
- **Reason:** a Sensor candidate does not define all producers; Fusions, Actuators and the
  validation of effective names are still missing (Layer 1 §§6–7; Layer 2 §§2.3–2.7, 3–6).
- **Result:** immutable staging of Room/Zone/Topology/Sensor/Fusion/Actuator, DAG, formulas,
  uniqueness, references and semantic fingerprints. Effective Opening names use the renderers and
  locales actually shipped.
- **Acceptance:** every producer and channel is enumerable and unique; non-existent references,
  cycles, explicit/fallback collisions and incompatible claims are rejected. Nothing is activated by
  staging alone.
- **Required tests:** type and dependency matrices, name cardinality and bounds, MC/DC of
  validation, DAG/uniqueness properties, mutants on collisions and fingerprints; tests with
  representative HA cases.
- **Unblocks:** an authoritative inventory for A1/A4 and the Layer 3–6 dependencies.

### C2. Real Layer 3–6 staging and cross-layer impact

> Superseded as a separate phase by the P-16 reordering (2026-10-28): each layer is staged when an I1–I4 step consumes it. The criteria below remain valid for that work.

- **Depends on:** C1, current Layer 3–6 contracts.
- **Reason:** the Layer 0 §4.7 spec requires validated references for all layers of the
  composition, not placeholders. The L0 interfaces for outbox, hold and recovery must be verified
  against their consumers.
- **Result:** real definitions and validators for Learning, Semantic, Action/Reaction and
  Notification; check of references, dependencies and change impact in a composed candidate.
- **Acceptance:** no required layer is a fictitious definition; every reference resolves and every
  incompatibility blocks staging; the candidate stays distinct from the active one and from an
  unproven "complete" state.
- **Required tests:** compatible/breaking change and reference matrix; cardinality/time bounds;
  MC/DC of the impact gates; determinism properties of validation; mutants on references; full V3
  suite.
- **Unblocks:** C3.

### C3. Atomic commit and activation of the composed generation

- **Depends on:** C1–C2, A4 and actor/preview/confirmation control.
- **Reason:** manifest storage alone does not guarantee semantic validation, base CAS or swap at
  the cycle boundary (Layer 0 §4.7; Layer 2 §2.5).
- **Result:** staging, impact preview, authenticated actor, fingerprint confirmation, base CAS,
  atomic SQLite transaction and active pointer swapped at the cycle boundary; restart rebuilds all
  layers.
- **Acceptance:** the active manifest contains only real, validated definitions; a failure leaves
  the previous generation and pointer unchanged; no cycle reads a mix of generations.
- **Required tests:** authorization/CAS/impact decision table; effective_at boundaries; MC/DC of
  the gates; atomicity and idempotence properties; mutants on pointer and receipt; SQLite
  crash/restart and a test on the isolated HA V3.
- **Unblocks:** a certifiable active inventory and milestone M3.

**Milestone M3:** first valid and active Layer 2–6 composed generation. This is the prerequisite,
not the proof, of complete HA intake.

## Phase D — end-to-end completion and gap closure

### D1. HA active cycle, complete intake and history

- **Depends on:** M3, A1–A4 and B1.
- **Reason:** only the active manifest can determine the complete set of bindings and producers of
  each cycle (Layer 0 §§4.1, 4.4, 4.6–4.7).
- **Result:** generation lease, fresh read of all active bindings, complete evaluation,
  fact/audit/loss accounting, COMMIT and historical assessment. Process/global closure is a
  separate transition.
- **Acceptance:** a missing source, drift, loss, uncertain writer or unaccounted producer prevents
  closure; valid fresh intake and every durable obligation can close the gap at the expected
  boundary. The reader reports the same coverage after restart.
- **Required tests:** isolated HA V3 instance with a real manifest, state/attribute/calendar,
  writer stall, overflow, generation change, shutdown and hard kill before/during/after COMMIT;
  decision table of incompleteness reasons, time boundaries, MC/DC, monotonicity properties,
  mutants on intake authority. Collect the lab DB and diagnostic logs.
- **Unblocks:** milestone M4, Layer 0/1 working with real HA and a valid composed generation; only
  here can the process gap be closed if all concrete proofs are satisfied.

### D2. Cross-cutting Layer 0 obligations and complete acceptance

- **Depends on:** D1 and real Layer 5/6 implementations.
- **Reason:** notification outbox, hold/divergence, Recovery/Checkpoint, observers and health need
  actual producers and consumers; they cannot be declared complete with the Sensor path alone
  (Layer 0 §§4.5, 4.8, 5–10).
- **Recovery confirmation (decision 2026-12-01):** wire the L0 §7.4.1 runtime in production
  (`compose_recovery_bootstrap`, recovery cycle, checkpoint, cutover, Layer-5
  `RecoveryProposalOutcome`) and, in the same slice, the Layer-6 kind
  `recovery.confirmation_request` (L6 §9.4) on the I8 infrastructure.
- **Result:** integration of the cross-cutting contracts, restart/replay and diagnostics; updated
  Layer 0/1 and Layer 2–6 acceptance matrix.
- **Acceptance:** every required contract has an owner, a positive and a negative scenario, and a
  durability proof where prescribed; any open CA4 decisions stay explicit and block only the
  dependent behavior.
- **Required tests:** the five techniques on every new behavior; V3 suite, Ruff, mypy, format,
  diff, targeted mutations and the required HA/restart scenarios.
- **Unblocks:** a bounded and verifiable statement of V3 conformance.

## Next executable actions

> Superseded by the P-16 reordering (2026-10-28): the next action is I1, see the section at the top and `WORKING_CONTEXT.md`.

1. **A1:** define the obligation matrix (state, event, audit, continuity, empty cycle, producer
   missing), then add a failing regression and a small extension of the owner. Keep
   `inventory_complete` as an absent proof while the validated generation is missing.
2. **A2:** compose loss/baseline/receipt in SQLite, with in-flight overflow and replay after an
   uncertain COMMIT. No watermark before the complete prefix.
3. **A3–A4:** historical reader and Layer 0/1 lifecycle/stop/crash. Only after these blocks move to
   B1, the minimal real HA adapter.

Each action closes separately with evidence and a DCO commit. Before implementing a new rule,
recheck the planning HEAD/status and the dependency closure of the affected contract.
