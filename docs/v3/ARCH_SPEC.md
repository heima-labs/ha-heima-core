# ARCH — one format for every layer generation record (L2–L6)

Status: APPROVED 2026-12-24 (developer, v6 after two independent audits). Base: planning `560fa250`, implementation `0489f605`.

Developer decisions (2026-12-24): one codec (codec B) for every layer record, record entries in
`{definition, assigned}` form; no backward compatibility, V3 storage restarts empty (nobody but the
developer runs `v3.0.0b1`); objects in canonical id order everywhere; one storage format number,
raised by every ARCH slice; the code-site inventory is made per slice at preflight, not in this
document.

## 1. Spec basis

- L8 §6.2 "Definition encoding (CA4-193)" (layer8_administration_spec.md 582-604): payload and
  canonical definition are the same JSON object, the owning layer's configuration dataclass field
  for field; only staging-assigned fields are excluded; a Layer-2 configuration dataclass has none.
  L8 2709: an unchanged `objects/get` definition sent as `replace` is a revalidation.
- L8 §6.2 kinds (556).
- L2 §2.5 (256-258): canonical definitions and per-producer execution semantic fingerprints become
  part of the composed generation. L2 §4 (1797): `CalendarInterpretation`, `CalendarWindowReadBinding`.
- L4 (179-195, 218-222): `ResolvedSemanticResolver` = definition + implementation_version,
  zone_members, execution_fingerprint, definition_fingerprint; generation fingerprint over the
  `[resolver_id, definition_fingerprint]` list (code: sha256, sqlite_composed_generation.py 100-106).
- L5 (1940-1953): Layer-8 reaction definition = configuration generation without staging-assigned
  fields; the Layer-5 layer generation is the Reaction catalog.
- L6 (664-677): `Layer6Generation`.
- L0 §4.7 (1717-1888): no rule for layer `generation_id`; history retained and readable by id within
  one installation. A storage reset starts a new installation (first start, no manifest); it is not
  a code upgrade, so no Layer 0 amendment is needed.

## 2. Decisions

- **D-ARCH-1 One codec.** Codec B (`_encode`/`_decode` of `runtime/layer2_definition_json.py`) moves
  to one shared module and is the only encoder and decoder of layer records. `_encode` keeps plain
  JSON values (None, str, bool, int, float, str-keyed mappings, lists; tuples become lists) and
  encodes dataclasses as plain objects, a `kind` tag only on unions of two or more dataclasses,
  frozensets as sorted arrays, FactRef-keyed mappings as `{key, value}` arrays and `NoDefault` as
  `{"kind": "no_default"}`. `_decode` takes a target type. B covers every type a stored record holds:
  - all 14 Layer-2 kinds and the Layer-2 inputs (D-ARCH-3). Today B decodes 8 kinds
    (`_KINDS`: room, opening, zone, sensor, fusion_rule, actuator, actuator_defaults, person); it
    gains zone_role_binding, declared_context_source, guest_stay_defaults, derivation_exclusion,
    reconciliation_hold, derivation_answer, the inputs and the calendar Sensor
    (`CalendarInterpretation`, `CalendarWindowReadBinding`);
  - the Layer-4 `SemanticResolverDefinition`;
  - Layer-5 and Layer-6 definitions, which are plain JSON decoded by their owner decoders
    (`decode_layer5_definition`, recipient decode).
  The validations that today live only in the codec-A decoders (canonical sorted unique order of
  set-like sequences; answer pointers limited to the fields the kind names) move to the B decode or
  to staging, with the same error codes. The slice preflight lists every stored sequence as set-like
  (sorted, checked) or ordered (kept as staged, never sorted or checked for order).
- **D-ARCH-2 Record shape**, the same for every layer:
  `{"layer", "objects": [{"object_kind", "object_id", "definition", "assigned"}], "inputs": {...},
  "assigned": {...}}`. `objects` is sorted by `(object_kind, object_id)` compared as Python `str`;
  canonical JSON (RFC 8785) then fixes the bytes.
- **D-ARCH-3 Content per layer.**
  - L2 objects (id): room (room_id), opening (opening_id), zone (zone_id), zone_role_binding (role;
    new rule, one binding per role, L1 860), person (ha_person_id), declared_context_source
    (fact_type; new rule, one source per fact, L2 734), guest_stay_defaults (id = kind; always one
    object, the field is not optional, registry_candidate.py 80; precedent declared_context_staging.py
    109), actuator_defaults (id = kind; an object only when authored, absent when the field is None,
    as `authored` in object_websocket.py 177-189), sensor (sensor_id), fusion_rule (fusion_id,
    authored only), actuator (actuator_id), derivation_exclusion (`<source>:<source_id>`, D-RC4-1),
    reconciliation_hold (`<kind>:<id>`, D-RC3-5), derivation_answer (`<source>:<source_id>`; new rule
    on the D-RC4-1 precedent). Derived Rooms are stored as Room objects, as today. Per-object
    `assigned` is `{}`. `inputs`: `inventory_snapshot`, `person_sources`, `generated_stability`.
    Layer `assigned`: `resolved_execution` (persons, sensors, fusions, actuators, core_producers).
  - L3: no objects; `inputs` and `assigned` are `{}`.
  - L4 objects: semantic_resolver_definition (resolver_id); `definition` = `SemanticResolverDefinition`;
    `assigned` = implementation_version, zone_members, execution_fingerprint, definition_fingerprint.
  - L5 objects: reaction (reaction_id), `definition` = §6.2 (`encode_layer5_definition`, with
    display_name and group_label), `assigned` = compiled_bundle, guard_profile_definition_fingerprint,
    execution_mode, plan_fingerprint, and configuration_generation_id when the internal item has it
    (successors and re-added Reactions); guard_profile (guard_profile_id), `definition` = §6.2,
    `assigned` = `{}`.
  - L6 objects: recipient (recipient_id), `definition` = §6.2, `assigned` = `{}`.
- **D-ARCH-4 Canonical order in staging.** Every stager emits its object tuples in the canonical id
  order of D-ARCH-2, so the view rebuilt from a record equals the staged view. Known positional
  dependencies to rewrite by key: the retained-Reaction path zips retained originals with the first
  `len(retained_originals)` candidate definitions twice (routine_reaction_staging.py 988-991, which
  sets configuration_generation_id and the names, and 1009-1012, which builds `retained`); both match
  by reaction_id instead, and the `retained` / `expected_retained` comparison (1036) compares
  definitions in canonical order.
  The slice preflight looks for other order dependencies (Fusion evaluation order is computed
  separately, fusion_staging.py 276, 1265).
- **D-ARCH-5 Identity and integrity.**
  - L2, L3, L5, L6 keep today's `generation_id` and `definition_fingerprint` rules (L2 id from the
    change-set digest, operation id or fingerprint; L2 fingerprint and L3/L5/L6 ids = sha256 of the
    record bytes). The L2 two-pass staging at bootstrap stays (the id enters the recovery handoff).
  - L4 `generation_id` becomes `"layer4-" + sha256(record bytes)` for every commit; its
    `definition_fingerprint` stays the CA4-161 digest. `stage_layer4_semantic_record` builds the
    bytes first and then derives the id (today it takes the id as a parameter, change_set_preview.py
    248-250). The bootstrap special case (bootstrap_composition.py 172-177), its second preview pass
    (178-189) and the `bootstrap_layer4_generation_id` parameter are removed. This closes the
    latent L4 "same id, different bytes" rejection (sqlite_composed_generation.py 341-344).
  - Reading an L4 record recomputes the CA4-161 digest from the objects' `assigned.definition_fingerprint`
    and checks it against the ref, and checks the id against the bytes; this replaces `archive_digest`.
- **D-ARCH-6 No legacy reading.** B is the only stored form. Codec A
  (`runtime/registry_definition_fingerprint.py` projection; also used to hash the resolved formula
  plan in the Fusion semantic fingerprint, fusion_staging.py 328-331, which switches to the B
  canonical form: fingerprints are recomputed after the storage reset, and a fingerprint no longer
  depends on Python module names), the codec-A decoders
  (`storage/decode_layer2_*.py`), the `$fields` form of `drop_layer2_archive_object.py` (the drop is
  rewritten on B objects, D-ARCH-9),
  `migrate_legacy_room_archive.py` with its D-RC1-1/D-RC1-2 bootstrap path, the legacy empty L6
  acceptance and `archive_digest` are removed. D-RC1-1 and D-RC1-2 are marked superseded.
- **D-ARCH-7 Storage format gate.** One integer `V3_STORAGE_FORMAT`, stored as SQLite
  `PRAGMA user_version`. Every ARCH slice that changes a stored shape raises it. At startup, before
  any schema is prepared:
  - a database with no Heima table gets `user_version = V3_STORAGE_FORMAT` in the schema
    transaction (reported as a mutation);
  - a database with Heima tables and another `user_version` (including 0) is refused by a read-only
    check that runs before the schema transaction, so the writer never records an uncertain write;
    `start_ha_runtime` raises a dedicated exception, and `async_setup_entry` catches that type and
    logs one error naming `heima_v3.sqlite3` and the action (remove it to start empty), then returns
    False. Heima never deletes the file.
  "Heima table" means a table of `_REQUIRED_TABLES` (adapters/ha/startup.py).
  The developer removes the lab and production files at the deploy of each ARCH slice.
- **D-ARCH-8 Internal views.** The runtime keeps its internal models (`RegistryDefinitions`, the
  internal Layer-5 dict, `ResolvedSemanticResolver`, recipients). One reader per layer turns a B
  record into that view; no other code parses record bytes. `read_current_invalidated_dependents`
  (read_composed_generation.py 234-276) reads every historical L5 record through the same L5 reader,
  so its guard identity is still hashed on the internal definition.
  Content identities (plan_fingerprint,
  guard_profile_definition_fingerprint, guard-profile generation ids, the guard identity in
  `read_current_invalidated_dependents`) stay computed on the internal view. The L5 reader splits
  display_name and group_label out of the `decode_layer5_definition` result into the item, as
  staging writes them; staging always writes both keys, so the restage `pop` of absent names
  (routine_reaction_staging.py 999-1002) is removed. The L5 reader takes record bytes and lives
  next to `layer5_definition_json.py`, never in `routine_reaction_staging.py`, which imports
  `StoredLayerDefinition` from read_composed_generation.py (an import there would be a cycle). A record rebuilt from a filtered view (the
  retained-Reaction path, routine_reaction_staging.py 1081-1106; the bootstrap trimmed L5) is
  encoded from the view, never by editing record bytes.
- **D-ARCH-9 Restart of Layer 2.** ARCH changes no restart behavior. The restart reads the B record
  and stages it with the HA snapshot.
  - Units: as today, the restart passes the snapshot unit as `staged_source_unit`
    (decode_layer2_quantitative_sensor.py 88-98, restage_supported_layer2_archive.py 95). A changed
    HA unit then fails in `stage_sensor_input` with a plain `ValueError`
    (sensor_input_staging.py 128) before the candidate check at registry_candidate.py 234, and the
    restart fails as today. The other paths keep their unit source: the impact path
    (bootstrap_composed_impact.py 48) uses the stored units, successor_change_set.py 211 the active
    registry units. `archived_state_source_units` (restart_composition.py 37) is replaced by an L2
    reader function that returns the stored units of HA-state Sensors from the B record.
  - The runtime drift gate (`check_live_source_unit`, sensor_assessment.py 62) is unchanged. The restart
  compares the restaged `resolved_execution` with the stored one. The bootstrap drop keeps
  today's scope: a `StagingFailure` bound to one of the 7 kinds of `_INVENTORY`
  (drop_layer2_archive_object.py 10-18: room, zone, opening, person, sensor, fusion_rule, actuator)
  removes the entry with that `(object_kind, object_id)` from `objects`, and for a Person also its
  `person_sources` entry; a dependent that then fails with a bound failure of those kinds is dropped
  in the next round. Any other failure propagates as today (unbound `ValueError`s of zone roles and
  declared-context sources, zone_staging.py 96-105 and declared_context_staging.py 117-120; a failure
  bound to guest_stay_defaults, declared_context_staging.py 109, which today ends in a `KeyError` at
  `_INVENTORY[kind]`, drop_layer2_archive_object.py 25).
- **D-ARCH-10 Empty records.** An empty L3, L5 or L6 record is the B shape with no objects; every
  place that builds or recognises an empty record uses that form. `stage_empty_layer_generation` and
  `restage_empty_layer_generation` (empty_layer_generation.py 14-31) serve L3 and L5 today; ARCH-0
  splits them per layer so that the empty L5 keeps its current form until ARCH-2.
- **D-ARCH-11 Consumers in the same slice (P-13).** Restart of the layer; `objects/list` and
  `objects/get` read `definition` from the record for the kinds they serve today (L2 core-generated
  Fusions stay on the registry; L3/L4 kinds are not served today and stay so); diagnostics show the
  B record; the frontend `unwrap()` branches for `$fields`, `$map`, `$set`, `$type`
  (frontend/src/forms.js 468-477, with `savedPayload` at 481; callers in groups.js and panel.js) are
  removed when no served payload carries them.
- **D-ARCH-12 D-RC2-2.** The snapshot in the reconciliation operation id is encoded with B.

## 3. Slices

All Sol; mutmut on `storage/` and bootstrap (C-08). Each ARCH slice changes stored bytes (ARCH-1a
changes object order) and raises `V3_STORAGE_FORMAT`.

- ARCH-0: shared codec module, record shape, reader frame, D-ARCH-7 gate; L3 and L6 records
  (D-ARCH-10 for both) and every consumer of those two layers.
- ARCH-1a: B coverage of all L2 types (D-ARCH-1) and D-ARCH-4 for L2 stagers, with their tests;
  codec A still writes the record.
- ARCH-1b: L2 record written and read in B (restart, D-ARCH-9, bootstrap drop, `objects/*`,
  inventory reconciliation, D-ARCH-12, diagnostics, frontend, Fusion fingerprint) and removal of
  codec A and its decoders; the slice gate applies here.
- ARCH-2: L5 (D-ARCH-8, D-ARCH-10 for L5).
- ARCH-3: L4 (D-ARCH-5 L4 rules).
- Then RC-6.

**Slice preflight (mandatory).** Before the Codex prompt, inventory at the current HEAD every site of
that slice that reads or compares record bytes or calls a removed function (`rg` over
`definition_bytes`, `definitions_bytes`, `resolved_execution_bytes`, `read_layer2_definition_archive`,
`Layer2DefinitionArchive`, `project_registry_definition`, `canonical_registry_definition`,
`archive_digest`, `"$fields"`, `"$type"`, and the names of the removed decoders), with the
independent verifier. The canonical-JSON parser `_decode` of read_composed_generation.py is not a
codec-A site. **Slice gate:** after the slice, the same `rg` finds no such site outside the layer's
reader.

## 4. Scenarios (each applies to the layers of its slice)

- S1 Round trip: staging → record → restart reproduces the staged internal view exactly
  (property-based), with fixtures for every kind and shape — L2: mapping, numeric, bucket and
  calendar Sensors; unit_contract with conversion_ref; AttributeReadBinding; authored Fusion
  (non-formula, weighted, formula); Person; declared-context source; guest-stay defaults; actuator
  defaults present and absent; zone role; hold; exclusion; answer; generated stability; person
  sources. L5: every
  registered descriptor shape and every routine guard capability — ambient_dark, occupancy,
  opening_security, precipitation and wind (both `reading` and `hazard_state`), quiet_hours.v1.
  Every registered formula configuration (today solar, difference, hysteresis, physical-evidence)
  encodes, and its Fusion semantic fingerprint is stable across restart.
  L4: every resolver kind the core registers (the preflight lists them). L6: recipient with endpoints.
- S2 `definition` equals `objects/get` for every served kind; an unchanged `replace` is a
  revalidation with the same fingerprint (L8 2709).
- S3 Restart leaves plan_fingerprint, guard_profile_definition_fingerprint and guard-profile
  generation ids unchanged and reports no CA4-200 mismatch.
- S4 Record bytes contain no `$type`, `$fields`, `$set`, `$map`, `$bytes`.
- S5 After a restart, a commit with unchanged L4 resolvers succeeds; a tampered L4 record fails the
  read check.
- S6 First start and restart with empty L3, L5 and L6 records.
- S7 Storage gate: a file with no Heima table starts and gets the format number; a file with Heima
  tables and user_version 0 or another number does not start, logs the file and the action, and its
  Heima tables keep their rows (compared by content, not file bytes, because opening creates WAL
  files). Test fixtures that create Heima tables before `start_ha_runtime` set the format number.
- S8 Quantitative Sensor restart from the L2 B record with unchanged HA units succeeds; with a changed
  HA unit the restart fails as today (sensor_input_staging.py 128).
- S9 `read_current_invalidated_dependents` gives the expected set over several B generations with a
  guard-profile change.
- S10 Objects that staging receives in non-canonical order are stored and rebuilt in canonical order.
- S11 Diagnostics output and the panel forms work with B records.
- S12 For each of the 7 droppable kinds, a bootstrap staging failure bound to that kind drops the
  object (and a Person's `person_sources` entry) and startup continues.
- S13 The storage gate refusal is logged by the dedicated message, not as an uncertain write.
- S14 The retained-Reaction restage with an added Reaction whose id sorts before retained ids keeps
  every Reaction and each one's configuration_generation_id and names.
- S15 An L4 change of `assigned` only (implementation_version or execution_fingerprint) gives a new
  L4 id with the same `definition_fingerprint`, and the impact record is consistent.

## 5. Tracked (not ARCH)

- `derivation_answer` kind absent in code (L8 556, CA4-256).
- L5 catalog carries configuration_generation_id only for successors and re-added Reactions
  (L5 1949-1953).
- L5 `execution_mode` is written and never read for behavior.
- The L6 stored record lacks house_endpoints, silenced_families and the publication (L6 664-677).
- L3 `learning_definition` and Layer-7 kinds of L8 556 are not implemented.
- L2 core-generated Fusions are not stored as objects (RC-6 decision).
- Bootstrap failures that are not droppable make Heima V3 not start (today and after ARCH): a changed
  HA unit of a quantitative HA-state Sensor; a zone role or declared-context source that fails after
  a drop; a guest-stay default that refers to a dropped Room. Needs a developer decision (slice after
  ARCH).
