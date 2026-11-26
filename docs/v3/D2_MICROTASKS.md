# D2 microtasks (post-I7 block D2, then deployment D2)

Terse. One slice per Codex session. Order: SUG-1 → SUG-2 → SUG-3 → SUG-4 → FORM-1 → FORM-2 →
FORM-3 → INFO-1. Names, not line numbers: re-find each symbol with `rg -n` at slice start.
Planning base `ecde7157`. Impl base `18e7c9ac`.
Every slice: `v3-slice-start`; `v3-slice-gates`; `v3-slice-close`; commit `-s`; no deploy.
Stop only: SIZE (more points than listed) or SPEC-GAP (case not decided by cited text).
Registering a key, stream, binding, port or websocket command in an existing family follows that
family's pattern; it is not a new point and not a stop reason.

Models (AGENTS.md "Model selection"): main thread as listed per slice. In every slice delegate
`rg` sweeps and gate runs to `gpt-6-luna` subagents (`fork_turns="none"`, self-contained brief);
delegate the panel MT when marked (luna). Run subagents one at a time; review each diff.

State at base: no discovery, suggestion, dismissal, form-schema or build-info code exists.
HA registry reads live only in `adapters/ha/change_set_snapshot.py` (area, entity, person);
`runtime/registry_candidate.py::RegistryHASnapshot` is the staging snapshot. Panel templates are
hard-coded in `frontend/src/forms.js::newPayload`.

## Shared rules (all slices)

- Suggestions are computed on demand, never stored (except dismissed keys), never evaluated in a
  cycle, never data for a lower layer (L8 §6.5 "Computed on demand").
- Accepting = the ordinary add form, prefilled; every `required_admin_decisions` item and every
  field the source cannot determine is marked and mandatory; result is an `add` edit (L8 §6.5).
  Exception (CA4-210): `person_user` concerns an existing Person; accepting it yields a `replace`
  of that Person with `ha_user_id` prefilled and its current fingerprint.
- A satisfied suggestion disappears without dismissal (CA4-196 S20, CA4-197 S8).
- HA objects only in `adapters/ha`. Prefill rules are pure `runtime` functions over a frozen
  snapshot.
- Out of block D2: `extension_requirement` (Layer 7 not implemented); `review_required` Sensor
  candidates other than occupancy evidence (CA4-209, open); learner-origin anything (I9).

## Prefill defaults (developer decision 2026-11-24)

- Room from HA area: `room_id` = the HA `area_id` (+ `_2`, `_3` … when taken); `display_name` =
  area name; `ha_area_id` = area id; `floor` = the area's HA floor `level` when it has one, else a
  required decision; `enclosure` always a required decision.
- Zone from HA label: `zone_id` = label id (+ suffix); `display_name` = label name; `room_ids` =
  Rooms linked to areas carrying the label; no suggestion with zero such Rooms.
- Zone from floor: key = Heima `Room.floor` number; `zone_id` = `floor_<n>` (+ suffix);
  `display_name` = the HA floor name with that level, else a required decision; `room_ids` = the
  Rooms with that floor; offered only with two or more Rooms.

## SUG-1 — `suggestions/list` core (Sol Medium)

Spec: L8 §6.5 table rows ha_area, ha_label/floor, person_user; `SuggestionKey`;
L1 §6, §7.1; L2 §2.6, §2.8, §3 (`device_id`). Review `reviews/CA4-107.md`.

- MT1 Snapshot. New adapter read of HA area (name, floor_id), floor (id, name, level), label,
  device and entity registries (entity: domain, device_class, state_class, unit, device_id,
  area_id) plus current state objects, into one frozen runtime dataclass. Reuse the
  `import_module` pattern of `change_set_snapshot.py`.
- MT2 Pure `runtime` module: active generation + snapshot → tuple of suggestions, each with
  `SuggestionKey(source, source_id)`, `object_kind`, prefilled definition in the §6.2 encoding,
  `required_decisions` (RFC 6901 pointers). Sources in this slice: `ha_area`, `ha_label`, `floor`,
  `person_user` (existing Person whose HA
  person has a linked user different from the stored `ha_user_id`, including `None`; payload is a
  `replace` with the current fingerprint, CA4-210 S1–S4). Deterministic order.
- MT3 Websocket `heima/v3/suggestions/list`, admin only (`require_admin`), slow path; works
  without an active manifest (first start: every area is a Room suggestion).
- Tests: CA4-107 scenarios with an ID column do not exist (review has none); test by behavior:
  area → Room prefill; linked area → no suggestion; label → Zone; floor with 2 Rooms → Zone,
  with 1 → none; non-admin rejected; no manifest works.
  `@pytest.mark.spec` CA4-210/S1–S4 (person_user replace); S5, S6 are ordinary preview/rebase
  paths, already covered by existing Person-edit tests (cite them, no new code).
- Gate: `bash scripts/v3_gates.sh` (no CA4 coverage gate). mutmut (C-08): MT2 decisions.
- Out: discovery_entity, actuator_entity, device_sibling (SUG-2, CA4-211); dismissal (SUG-3);
  panel (SUG-4).

## SUG-2 — Layer 2 prefill rules: `discovery_entity`, `actuator_entity`, `device_sibling` (Sol Medium)

Spec: L2 §3.4 (occupancy evidence candidate; "Environmental slot prefill (CA4-208)"); L2 §6.1
"Actuator suggestions (CA4-197)"; L8 §6.5 "One suggestion per entity (CA4-211)", §6.6 "Purpose
templates". Reviews CA4-196 S16–S20, CA4-197, CA4-208, CA4-211.

- MT1 One runtime module of prefill rules, used by SUG and FORM: input = entity snapshot row
  (+ chosen location when needed) + active generation ids; output = §6.2 definition +
  `required_decisions` + `template_id` (`layer2.occupancy_evidence`,
  `layer2.environmental.<slot>`, `layer2.channel.<actuation_adapter_id>`).
- MT2 `discovery_entity`: occupancy evidence exactly as L2 §3.4 (kind map, `<room_id>_<kind>`,
  `correlation_group` `device:<id>` | `sensor:<sensor_id>`, decisions Room/kind/admission,
  vacancy unset). Environmental `auto_compatible` slots per CA4-208 (ids derived only after the
  location decision; numeric interpretation, `unit_contract`, source shape). An entity already a
  Sensor's read path yields none.
- MT3 `actuator_entity`: one suggestion per entity matching a catalog row of
  `runtime/actuator_staging.py` core channel bindings and not an Actuator `entity_id`; `auto` row
  prefills the channel; `review_required` row carries the row question; ids `<room_id>_<channel_kind>`
  (+ suffix); Room from area, else device area, else required (CA4-197 S10).
- MT4 Add the sources to `suggestions/list` with CA4-211 precedence, one suggestion per entity:
  `actuator_entity` if a catalog row matches, else `discovery_entity`, else `device_sibling`
  (only when the entity's device backs a registered Sensor or Actuator): a `Sensor` add prefilled
  with binding and `device_id` only, key `device_id` + `entity_id`, every semantic field a required
  decision. A suggestion whose entity's device backs a registered role is also listed on that
  device with the same key (a `device_id` field on the suggestion suffices; no second entry).
- Tests: `@pytest.mark.spec` CA4-196/S16–S20; CA4-197/S1, S2, S6–S12, S15, S16; CA4-208/S1–S6;
  CA4-211/S1–S5 (S6 needs dismissal: SUG-3 test).
  S11 multiple selection and S12 are panel rules: test the shared-decision grouping key here
  (same Room + same row) and the UI in SUG-4.
- Exempt: CA4-197/S4 (`security.presence_simulation` not implemented), S5 and S14 (switch-row
  runtime behaviors, outside D2); CA4-196/S14, S15, S22 (pre-existing, outside D2).
- Gate: `bash scripts/v3_gates.sh CA4-208`. mutmut (C-08): kind map, id suffixing, row match.

## SUG-3 — dismissal (Luna High)

Spec: L8 §6.5 "Dismissing". Review CA4-197 S15.

- MT1 Adapter store: HA storage helper (`homeassistant.helpers.storage.Store`), one
  installation-wide key set; never in the composed generation.
- MT2 Commands `heima/v3/suggestions/dismiss`, `.../restore` (admin, `operation_id` like other
  commands); `suggestions/list` hides dismissed, `show_dismissed` lists them; a key whose source no
  longer exists is dropped at the next list.
- Tests: dismiss hides for every admin; restore; vanished source dropped; restart keeps keys and
  recomputes suggestions (CA4-197/S15); dismissed `device_sibling` key dropped when the entity
  becomes a catalog match (CA4-211/S6).
- Gate: `bash scripts/v3_gates.sh`.

## SUG-4 — panel surfaces (Luna High; panel MT luna)

Spec: L8 §6.5 table "Shown in", "Accepting", "Multiple selection", §11 first start.

- MT1 House: Room and Zone suggestions; Devices: Sensors under the suggested Room, Actuators
  under their Room, device siblings on their device; People: `person_user`.
- MT2 Accept → prefilled add form; required decisions marked, empty, mandatory. Multiple selection
  for Rooms from areas (floor, enclosure each) and for Actuators of one Room and one row (Room,
  row question, `hold_duration` once; one `add` each, ids suffixed) — CA4-197 S11, S12.
- MT3 Dismiss / Show dismissed / restore. First start (`frontend/src/setup.js`) uses the same list.
- Tests: Node tests for grouping, required marking, multiple selection; CA4-197/S11, S12 UI.
- Gate: `bash scripts/v3_gates.sh`; `npm test`; `npm run build`.

## FORM-1 — `forms/schema` (Sol Medium)

Spec: L8 §6.6 types `FormSchema`, `FieldPresentation`, `HAPickerFilter`, "Choices", "Composite
choices", "Nested and repeated fields", "HA references", "Advanced fields", "Not presentation";
"Variants", "Maps and fixed tuples", "Choice scope", "Closure"; §13; L2 §6.1 catalog row
identity. Reviews CA4-198 S4, S10, S11, S13; CA4-212 (planning `08906140`, gap of `38788807`);
CA4-213 (planning `51308844`, gap of `ff2c0f91`); CA4-214 (planning `f800c584`, gap of
`1603e0c6`; supersedes CA4-213 `discriminator` with `VariantPresentation.match` and corrects the
§6.6 code block).

- MT1 Pure runtime: one `FormSchema` per editable `object_kind`, derived from the owning
  dataclasses (Literal → `choice`), core registries (channel catalog rows, registered formulas,
  resolver kinds) and active-generation ids for references; `advanced` / `required_decision` per
  §6.6 (`physical_evidence_admission` required decision; `physical_evidence_vacancy` choice,
  default `required`).
  Channel row = `choice` at the channel item: value `actuation_adapter_id`, `choice_values` with
  `channel_kind`, `observable_state_contract_id`, `actuation_adapter_id`, `controlled_channel`.
  `object`/`list` fields carry `item_fields` (item-relative pointers, no index, no wildcard).
  Building the core channel catalog with two rows for one adapter fails (CA4-212 S6).
  CA4-213: unions, optionals of objects/`Window`/tuples and `Location` are `variant` fields
  (`VariantPresentation` with `match` and complete defaults, CA4-214); `mapping` is a `map`;
  `numeric_bounds` is a `list` with `length` 2; `""` is the item itself; no choice depends on
  another field. Reactions are not in `forms/schema`.
  CA4-214: (a) add `RegisteredFormula.configuration_type`; declare one frozen dataclass per
  registered formula whose L8 §6.2 JSON image equals what its compiler accepts (four formulas:
  `numeric.difference.v1`, `numeric.hysteresis_condition.v1`,
  `physical_evidence.weighted_evidence`, `environment.solar_incidence.v1`); a test per formula
  checks that the dataclass's JSON member names equal the key set its compiler requires and that
  one filled valid instance compiles (defaults with required `null` fields are not compilable). (b) Strategy variants:
  `match` on `kind` for the four non-Formula strategies, on `kind` + `formula_id` per formula.
  (c) L8 §6.2 encoding in `runtime/layer2_definition_json.py`: a non-string-key mapping
  (`WeightedQuorumStrategy.weights`) is an array of `{key, value}` ordered by canonical key bytes,
  both directions; remove the `unsupported` rejection of non-Formula strategies in
  `decode_layer2_definition` (L2 §5.1 admits all five; the storage archive already decodes them).
  Before code: walk every type reachable from each editable definition and map it to one
  presentation. If any type fits none, record ALL unfitting types found in one SPEC-GAP stop,
  never only the first.
- MT2 Websocket `heima/v3/forms/schema`, admin only.
- Tests: CA4-198/S4, S10, S11, S13; CA4-212/S1–S7, CA4-213/S1–S12, CA4-214/S1–S9 schema-side (panel
  rendering in FORM-3); a closure test that walks every editable definition type and fails on an
  unmapped type; a value outside `choices` still a `StagingError`.
- Gate: `bash scripts/v3_gates.sh`. mutmut (C-08): advanced/required classification.

## FORM-2 — purpose templates (Sol Medium)

Spec: L8 §6.6 "Purpose templates", "Template prefill (CA4-215)"; §13 `forms/template_prefill`;
L2 §3.4, §6.1. Reviews CA4-198 S1, S3, S7; CA4-208 S7; CA4-215 S1–S9 (planning `4e2e676d`).

- MT1 `FormSchema.templates` = exactly the SUG-2 prefill rules (no Layer 8 template of its own):
  `layer2.occupancy_evidence` (entity, `binary_sensor`, `motion`/`occupancy`/`presence`); one
  `layer2.environmental.<slot>` per slot of `_ENVIRONMENTAL_SLOTS` (domain `sensor`, device
  classes = the keys mapping to that slot, so `pressure` lists `pressure` and
  `atmospheric_pressure`); one `layer2.channel.<actuation_adapter_id>` per catalog row (domains =
  `ha_domains`, question = `suggestion_question`). Sensor and Actuator schemas only.
- MT2 Admin websocket `heima/v3/forms/template_prefill` {`template_id`, `entity_id`}. Build the
  entity's `EntitySnapshot` the way `suggestions/list` does, and the Room from its area as for a
  suggestion. Apply only the template's rule: occupancy → `occupancy_prefill`; environmental →
  `environmental_prefill(entity, None, …)`; channel → `actuator_prefill(…, bindings=(that row,))`.
  Taken ids from the active generation. Return the suggestion item fields (`object_kind`,
  `template_id`, `definition`, `required_decisions`, `device_id`, `question`, `grouping_key`,
  `suggested_location`, as `ConfigurationSuggestion.as_dict` minus `key`, `operation`,
  `expected_fingerprint`) in the same encoding as `suggestions/list`. No dismissal lookup; do not
  skip entities a Sensor or Actuator already uses.
  Errors: rule returns `None`, or a prefill whose `template_id` differs from the requested one, or
  the entity is not in HA → `template_not_applicable` with the reason; unknown `template_id` →
  `invalid_format`. No partial prefill.
- Tests: CA4-198/S1, S3, S7; CA4-208/S7; CA4-215/S1–S8 (S9 is panel re-derivation, already
  `rederiveSuggestionId`; cover it in FORM-3); equality template prefill vs suggestion for the
  same entity.
- Gate: `bash scripts/v3_gates.sh CA4-208 CA4-215`.

## FORM-3a — schema references, label keys and resources (Sol Medium)

Spec: L8 §6.6 `FieldPresentation.reference`, `PurposeTemplate.question`, "Choices", "Labels";
§12. Review CA4-216 S1–S12 (planning `fe7b2d9e`). Split from FORM-3 before start.

- MT1 `runtime/form_schema.py`: set `reference` on every reference choice: `room` for `room_id`,
  the `room_ids` and `guest_room_ids` items and `Opening.other_side` (whose `"outside"` stays a
  choice value); `zone` for `zone_id`; `opening` for `opening_id` and `related_opening_id`;
  `state_producer` for the FactRef choices (`/inputs` item, `/weights` key) and the guard
  `canonical_binding.fact_type`. Every other choice keeps `reference` `None`.
- MT2 Question key: `CoreChannelBinding.suggestion_question` carries
  `question.layer2.channel.<actuation_adapter_id>` (the template id), not a sentence; the sentence
  moves to `frontend/locales/en.json` and `it.json`. `suggestions/list` and
  `forms/template_prefill` send the key. Replace the panel's `actuator_question.<adapter>` lookup
  (`frontend/src/panel.js:385`) with `this._t(suggestion.question)`; remove the
  `actuator_question.*` keys.
- MT3 Locale keys in `en` and `it` for every key that `forms/schema` reaches for every
  `object_kind` and every template, by the "Labels" rules: `field.<name>`, `choice.<name>.<value>`,
  `variant.<name>.<variant>` / `variant.<generic>`, `template.<template_id>`,
  `question.<template_id>`; `.help` for non-generic variants, channel rows and guard capabilities.
  No key for `match` members or reference values (except reserved values such as
  `choice.other_side.outside`).
- MT4 Resource test (pytest, under `tests/v3/`): walk `form_schema(kind)` for all eleven kinds and
  the templates with `SchemaReferences()` plus one id per reference kind; derive each key by the
  "Labels" rules; fail on a key missing in `en.json` or `it.json`. The test owns this derivation;
  the panel (FORM-3b) applies the same rules.
- Tests: CA4-216/S1, S2, S6, S7, S8, S9, S10, S11 (schema and resource side); S12 staging
  rejection of a stale reference value (pytest); S3–S5 panel labels go to FORM-3b.
- Gate: `bash scripts/v3_gates.sh CA4-216`; `npm test`; `npm run build`.

## FORM-3b — panel renderer, split after the SIZE stop of `2d514315`

FORM-3b measured seven behaviors (limit five). The renderer is generic over `FormSchema`, so a
split by object kind would repeat the same renderer in every slice; it is split by behavior layer
instead. FORM-3b1 draws every kind's form from `forms/schema`; FORM-3b2 and FORM-3b3 add to that
renderer.
Spec for all three: L8 §6.6 all bullets; §12 (CA4-198, CA4-212–216, amendment planning
`36d2b77d`).

### FORM-3b1 — generic schema renderer (Luna High; panel MT luna)

- MT1 Fetch `forms/schema` per `object_kind`; replace hard-coded `forms.js::newPayload` templates
  for the empty form. Render `text`, `number`, `boolean`, `duration` and closed-vocabulary
  `choice` with CA4-216 labels (`field.<name>`, `choice.<name>.<value>`); no value list in the
  panel. Remove the old `kind.<kind>.<variant>` template keys when unused.
- MT2 Recursive `object`, `list` (with `length`), `map` (free-text keys, value at `""`); a new list
  item starts from its `item_fields` defaults; a row choice copies its `choice_values`;
  `weights` items are key/value rows.
- MT3 `variant`: identify the current variant by `match` (JSON type for `null`/`value`/scalars);
  choosing a variant replaces the whole value with its `default`; `match` members have no control;
  labels `variant.<name>.<variant>` / `variant.<generic>`.
- MT4 Advanced section closed, opening when one of its fields has a `StagingError`; required
  decisions always visible, empty, mandatory; the error stays next to its field, also inside a
  list item.
- Tests (Node): CA4-198/S2, S5, S12; CA4-212/S7; CA4-213/S1–S9 UI; CA4-214/S3, S9.
- Gate: `bash scripts/v3_gates.sh CA4-198`; `npm test`; `npm run build`.

### FORM-3b2 — references and HA pickers (Luna High; panel MT luna)

- MT0 Fix from the review of `a532e074` (FORM-1 defect, `runtime/form_schema.py:392`): the map
  value of `/interpretation/mapping` (`dict[str, bool | str]`) has two variants both named
  `value` (`boolean`, `text`), so the panel can never choose the string variant. L8 §6.6
  `VariantPresentation.variant`: `"value"` is the non-null member of an optional; a scalar member
  of a union of two or more non-null members is `"boolean"`, `"string"` or `"number"`. Name scalar
  variants by type whenever the union has two or more non-null members. Add a pytest that every
  `variants` tuple of every `object_kind` has unique ids, and Node tests for the FORM-3b1 cases
  without one: a map row added and its key renamed (CA4-213/S7), the mapping value switched to the
  string variant, a fixed-length `numeric_bounds` list (CA4-213/S8), an error at a list item field
  opening that item's Advanced section (CA4-212/S7), and `weights` key/value rows (CA4-214/S3).
- MT1 Reference choices (`reference` set): add the change set's pending `add` ids of that kind
  (`state_producer`: Sensor `fact_type`/`where`, Fusion `produces`/`where`); label values by object
  `display_name` or id; reserved values (`outside`) by `choice.<name>.<value>`.
- MT2 CA4-216 amendment: Location labels (`scope.casa`, Room/Zone label, `Intl.ListFormat` in the
  HA user's language for `rooms`); `choice.previous_cycle.true` appended for a `previous_cycle`
  FactRef (add the key to `en`/`it` and to `tests/v3/runtime/test_form_schema_resources.py`); a
  current value outside the choices stays offered (core room occupancy rule input,
  `runtime/fusion_staging.py:640`).
- MT3 `ha_picker` fields with HA's picker components and the schema filter; HA person →
  `ha_user_id` from the linked user; entity → `device_id`; area → `floor` suggested from the HA
  floor level (CA4-198/S8).
- Tests (Node): CA4-198/S6, S8, S9; CA4-216/S3–S5, S13–S15.
- Gate: `bash scripts/v3_gates.sh CA4-198 CA4-216`; `npm test`; `npm run build`.

### FORM-3b3 — templates in the form and field-bound staging errors (Luna High; MT3 Sol Medium)

- MT1 New Sensor/Actuator form starts with a template choice (`template.<template_id>`) or the
  empty form; after the template, the entity picker uses the template filter; the chosen entity
  calls `forms/template_prefill`; `template_not_applicable` shows its reason next to the entity
  picker; the question uses `question.<template_id>`; required decisions marked as for a
  suggestion.
- MT2 After a template prefill, ids are re-derived as for an accepted suggestion
  (`rederiveSuggestionId`), against pending `add` ids and after the location decision.
- MT3 Field paths (pytest): `runtime/actuator_staging.py:250` splits into a duplicate
  `actuator_id` → `/actuator_id` and a duplicate HA entity ownership → `/entity_id`. Already decided,
  not to change: the duplicate effective Room name stays at the form top (`field_path` `None`,
  CA4-180/S3, `runtime/room_staging.py:133`); the duplicate core context producer
  (`runtime/fusion_staging.py:877`) is unreachable from forms (`context_types` is a fixed tuple,
  `runtime/registry_candidate.py:127`).
- Tests: Node CA4-198 template flow (S1, S3, S7 UI), CA4-215/S2 UI, CA4-215/S9; pytest for MT3
  (CA4-215/S5 now at `/entity_id`).
- Gate: `bash scripts/v3_gates.sh CA4-198 CA4-215`; `npm test`; `npm run build`.

## INFO-1 — CA4-206 build and runtime info (Sol Medium; panel MT luna)

Spec: L8 §14.2, §5.2 "Panel outdated", §13 `session`, `system/info`. Review `reviews/CA4-206.md`.
Plan entry `DEVELOPMENT_PLAN.md` INFO-1 (points a–e).

- MT0 Fix from the review of `ec25d6cf` (L8 §12: error messages use translation keys; L8 §6.6
  "Template prefill": `template_not_applicable` with its reason). `frontend/src/panel.js:402`
  shows the backend's English `error.message`. Send the reason as a key:
  `adapters/ha/object_websocket.py:347` → `template_not_applicable.entity_missing`, `:354` →
  `template_not_applicable.rule_mismatch`. The panel shows `this._t(error.message)`, else
  `this._t('template_not_applicable')` (also for `invalid_format`). Add both keys to `en`/`it`.
  Tests: websocket test for each message key; Node test that the panel shows the translated reason.
- MT1 `build_fingerprint` once at load (executor); `frontend/build.js` embeds `panel_bundle_id`
  and writes the build record (`panel_bundle_id`, optional `source_revision`).
- MT2 `restart_required` by rehashing disk files on each `system/info`.
- MT3 `system/info` admin query, `versions` section; works with health `error`, recovery, no
  manifest.
- MT4 `session.panel_bundle_id`; §5.2 banner after unreachable states, every role.
- MT5 Panel System section with Info only, address `/heima/system/info` (luna).
- Tests: CA4-206/S1–S7, S9–S11. Exempt S8 (§14.1 download not implemented).
- Gate: `bash scripts/v3_gates.sh CA4-206`; `npm test`; `npm run build`.

## Post-D2 fixes (from the home trial after deployment D2, 2026-11-25)

### FIX-D2-3 — prefilled choices render empty (Luna High; panel only) — do first

Spec: L8 §6.5 "Accepting" opens the ordinary add form, prefilled; §6.6 (schema renderer).
Origin: home trial 2026-11-25: accepting the floor Zone suggestion opened a form whose Room
choices looked empty, although the suggestion's `definition.room_ids` holds the floor's Rooms
(`runtime/configuration_suggestions.py:195-214`; `suggestionPayload` copies it,
`frontend/src/suggestions.js:36`).

- Cause: `frontend/src/panel.js:1000-1005` binds `<select .value=${offered.selected}>` while its
  `<option>`s come from a `map()` child part. Lit commits the `.value` property before the dynamic
  options exist, so the browser keeps the first option (`""`); the same value is not set again on
  later renders. The variant select (`:969`) and the kind select (`:1154`) avoid it with
  `?selected=` on each option. The payload is correct; only the display is empty, so an
  administrator re-picks values or abandons the form.
- MT1 Add `?selected=${choice === offered.selected}` to every dynamically generated `<option>` of
  a select bound with `.value`: the schema choice (`:1003`), `action_intent` (`:1183`),
  `timing_path_id` (`:1188`) and the template select (`:1279`). Keep `.value` as is.
- Tests (Node): render a schema choice with a prefilled value (a Zone `room_ids` item and a
  `hold_scope` default) and assert the matching option carries `selected`; same for a reference
  choice whose value is a pending `add` id.
- Gate: `bash scripts/v3_gates.sh`; `npm test`; `npm run build`.

### FIX-D2-5 — HA entity picker lists nothing (Luna High; panel only) — do first

Spec: L8 §6.6 `HAPickerFilter` (`domains`/`device_classes` empty: any domain or device class);
"HA references". Origin: home trial 2026-11-25: accepting a Sensor suggestion showed the
prefilled entity as "Entità sconosciuta selezionata" and the picker list "Nessun elemento
disponibile".

- Cause: `frontend/src/panel.js:1014-1015` (schema `ha_picker`) and `:1285-1286` (template
  picker) pass `.includeDomains=${filters.domains || []}` and
  `.includeDeviceClasses=${... || []}`. HA's `ha-entity-picker` treats a defined empty array as a
  filter that admits nothing, so every entity, the prefilled one included, is excluded.
- MT1 Pass `undefined` when the schema tuple is empty, the array otherwise, at both places.
- Tests (Node): an `ha_picker` with empty `domains`/`device_classes` binds `undefined`; one with
  `("calendar",)` binds `["calendar"]`.
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh`.

### FIX-D2-7 — readable edit forms: one label per field, optional fields in Advanced (Sol Medium + panel MT luna)

Spec: L8 §6.6 "Advanced fields" (a field with a default is advanced unless it is a required
decision; `unit_contract`, an optional field without a declared default, is an example), §6.2
(an absent optional value is `null`), "Variants", "Maps and fixed tuples". Origin: home trial
2026-11-25, edit form of Sensor `presenza_cucina`: labels repeated two or three times and
optional technical fields in the main section.

- MT1 `runtime/form_schema.py::_classification` (`:404-417`): a nullable field without a declared
  default has the default `null`, so it is `advanced` unless it is a required decision
  (`advanced = has_default or nullable or name in _ADVANCED`). `physical_evidence_admission`
  stays a required decision, outside Advanced. Run mutmut on `_classification` (C-08, as FORM-1).
- MT2 Panel: a field named in the draft's `requiredDecisions` (suggestion, template or batch
  draft, e.g. Actuator `/hold_duration`, Sensor `/where`) is rendered outside Advanced even when
  the schema marks it `advanced`.
- MT3 Panel, one label per field (`frontend/src/panel.js`, `_renderSchemaField`, variant branch
  `:962`): the variant fieldset's legend carries the label; the variant select carries no
  repeated label (use `aria-label`); the selected variant's scalar control carries none either. A
  map value (the `""` item) shows only the key input, the variant select (if any) and the value,
  without its own legend. Labels of nested object fields stay (`field.<name>` of each member).
- Tests: pytest for MT1 (e.g. Sensor `/max_source_age`, `/numeric_bounds`, `/unit`,
  `/related_opening_id`, Actuator `/hold_duration` are advanced; `/physical_evidence_admission`
  is not); Node for MT2 (a required-decision path inside Advanced renders in the main section)
  and MT3 (Sensor `/binding` and one `/interpretation/mapping` value render their label once).
- Gate: `bash scripts/v3_gates.sh CA4-198`; `npm test`; `npm run build`.

### FIX-D2-6 — the opened form is out of view (Luna High; panel only)

Origin: home trial 2026-11-25: in a long Devices list, "Accetta" opens the form in the inspector
(`<aside>`, `frontend/src/panel.js:1504`), which sits at the top of the page; nothing visible
happens where the administrator clicked.

- MT1 When a draft starts (`_startDraft`, `_startSuggestion`, `_startSuggestionBatch`, edit of an
  existing object), scroll the inspector into view after the update (`updateComplete`, then
  `scrollIntoView({block: 'start'})`) and focus its first control. On a wide layout keep the
  inspector visible while the list scrolls (`position: sticky; top: 0; max-height: 100vh;
  overflow: auto`).
- Tests (Node): starting a suggestion draft calls `scrollIntoView` on the inspector.
- Gate: `npm test`; `npm run build`.

### FIX-D2-1 — confirm only prefilled required decisions (Luna High; panel only)

Spec: L8 §6.5 "Accepting" (every `required_admin_decisions` item is marked and mandatory); §6.6
`required_decision` (no default, always visible, empty, mandatory). Origin: the Room suggestion
form shows "Conferma piano" / "Conferma ambiente" checkboxes above `/floor` and `/enclosure`,
which are empty mandatory fields (`runtime/configuration_suggestions.py:168-170`), so the
administrator confirms the same decision twice.

- MT1 `frontend/src/panel.js:1299-1303` renders one confirm checkbox per required decision, and
  `_missingSuggestionDecision` (`:494`) blocks staging until every path is ticked. Change: a
  required decision is satisfied when the administrator changes the field at that path or below
  it in this draft, or ticks its checkbox. Show the checkbox only when the field already holds a
  value staging could accept as-is: a value that is not empty (`null`, `""`, `[]`), or a
  `variant` field whose current variant is `null` (for example the Actuator `/hold_duration`,
  where `null` is a valid answer). An empty field shows no checkbox and keeps staging blocked
  until it is filled. Applies to suggestion, template-prefill and batch drafts alike.
- Tests (Node): Room suggestion with `/floor` and `/enclosure` empty: no checkbox; staging blocked
  until both are set; no tick needed. Occupancy suggestion with `/where` prefilled from the area:
  checkbox shown; ticking it or changing the Room satisfies it. Actuator `/hold_duration` `null`:
  checkbox shown. Batch actuator draft: same rules.
- Gate: `bash scripts/v3_gates.sh`; `npm test`; `npm run build`.

### FIX-D2-2 — suggestion card summary (Luna High; panel only)

Spec: L8 §6.5 "Card summary (CA4-217)"; §6.6 "Labels" (CA4-216). Review CA4-217 S1–S9 (planning
`4450297b`). Origin: floor Zone cards showed only "Zona · 0" with Accept and Dismiss.

- MT1 Card title in `frontend/src/panel.js` (suggestion card, around `:461`): `kind.<object_kind>`
  and the prefilled `display_name`; without it, a `floor` Zone uses `suggestion.floor_zone` with
  `{level}` (the `SuggestionKey.source_id`), any other suggestion its entity id or source id.
- MT2 One summary line per `SuggestionSource`, from the suggestion's `definition`,
  `template_id` and `suggested_location`, with the existing CA4-216 helpers (`locationLabel`,
  object labels): Room (`ha_area`): area name and floor level or `suggestion.floor_undecided`;
  Zone (`ha_label`, `floor`): member Room labels with `Intl.ListFormat`; Sensor/Actuator
  (`discovery_entity`, `device_sibling`, `actuator_entity`): the entity's HA `friendly_name` from
  `hass.states` (else `entity_id`; the entity is `definition.binding.entity_id` for a Sensor,
  `definition.entity_id` for an Actuator), `template.<template_id>` when present, the suggested
  Location's label when present; `person_user`: Person label and the linked HA user's name
  (admin websocket `config/auth/list`); `extension_requirement`: not produced at HEAD (Layer 7
  not implemented), no code.
- MT3 Required decisions listed on the card as `field.<name>` labels marked as decisions.
- Keys `suggestion.floor_zone` and `suggestion.floor_undecided` in `en`/`it`.
- Tests (Node): CA4-217/S1–S8 card content; S9 unchanged accept behavior.
- Gate: `bash scripts/v3_gates.sh`; `npm test`; `npm run build`.

### FIX-D2-4 — eligible entities for suggestions (Sol Medium)

Spec: L8 §6.5 "Eligible entities (CA4-218)"; L2 §3.4, §6.1. Review CA4-218 S1–S7 (planning
`bd040663`). Origin: home trial, 150 `switch` suggestions of which 86 are `config` settings and
49 disabled.

- MT1 `runtime/suggestion_snapshot.py::EntitySnapshot`: add `suggestible: bool` (default `True`
  for existing test builders). `adapters/ha/suggestion_snapshot.py:84-95` sets it from the HA
  registry entry: `disabled_by is None and hidden_by is None and entity_category is None`. Keep
  every entity in the snapshot: `forms/template_prefill` must still find a hidden or categorized
  entity (CA4-218/S6).
- MT2 `runtime/configuration_suggestions.py` (entity loop, `for entity in sorted(snapshot.entities`):
  skip entities with `suggestible` false for `actuator_entity`, `discovery_entity` and
  `device_sibling`. `template_prefill` ignores the flag.
- Tests: CA4-218/S1–S7 (S3: hidden switch plus visible light yields only the light; S6 via
  `template_prefill`).
- Gate: `bash scripts/v3_gates.sh CA4-218`.

### FIX-D2-8 — say when a replace changes no field (Luna High; panel only)

Spec: L8 §6.3 (the preview's "what changes" block lists field-level old/new values, CA4-181).
Origin: home trial 2026-11-25: a `replace` of Sensor `presenza_cucina` whose vacancy was already
`sufficient` previewed as "Sensore presenza_cucina Sostituisci" with an empty list.

- MT1 `frontend/src/panel.js` preview block (`change.fields.map`, around `:822`): when a `replace`
  change has no field, show the key `preview_no_field_change` ("No field changes." / "Nessun campo
  cambia.") under the object instead of an empty list. Add the key to `en`/`it`.
- Tests (Node): a preview change with `operation: 'replace'` and `fields: []` renders the key.
- Gate: `npm test`; `npm run build`.

### FIX-D2-9 — a stale Fusion deadline blocks the active cycle (Sol Medium)

Spec: L2 §5.2 "Stability is orthogonal to strategy": "At its deadline, a dwell `AtJob` triggers a generation- and
token-checked, targeted evaluation ... a stale callback cannot write a value that later evidence
has withdrawn." A callback whose generation is not current is discarded, never an error.
Origin: Codex gate runs 2026-11-25/26:
`test_active_cycle.py::test_relocated_sensor_uses_new_stream_and_terminals_old_address` failed
intermittently with `ValueError: Targeted Fusion callback needs a staged rule and deadline`.

- Cause: `runtime/fusion_cycle.py::run` (`:154-157`) checks `fusion_id not in
  self._candidate.by_id` and raises before it checks `callback.generation_id != generation_id`
  (return empty). A deadline for a rule removed by a successor (a relocated Sensor) that reaches
  `run` after the cutover raises. In `adapters/ha/active_cycle.py::_drain` (`:426-429`) any
  exception sets `_blocked = True`: the active cycle stops in production.
- MT1 Discard a callback whose `generation_id` is not the current generation before the rule
  lookup, as the existing empty `FusionCycleResult`. Keep the error for a current-generation
  callback whose rule is not staged (a real defect).
- MT2 Find how the stale deadline reaches `run` after `_swap_composition` (which cancels
  `layer2.fusion` jobs and clears `_deadlines`). If a fired job callback can still append after
  the swap, make the test deterministic for that interleaving.
- MT3 The other intermittent active-cycle failures in the same runs:
  `test_failed_clock_boundary_retries_before_original_batch` (`:3090`, 9 hits) and
  `test_global_queue_overflow_is_durable_and_cannot_close_process_gap` (`:2314`, 2 hits). Find the
  nondeterminism (wall clock, task ordering) and make each test deterministic. If the cause is a
  production defect, fix it under the owning spec rule.
- Tests: a regression for MT1 that fails on the old code (a stale-generation deadline for a removed
  rule returns an empty result and does not block the cycle); repeat each MT3 test at least 50
  times (`pytest --count` is not installed: use a loop) with no failure.
- Gate: `bash scripts/v3_gates.sh`; mutmut on the changed `run` branch (C-08).

## After the block

Deployment D2 (developer authorization): rerun the opt-in home-copy restart test on a fresh copy;
deploy with `scripts/deploy_heima_v3.sh`. Then at home: `presenza_cucina` vacancy `sufficient`;
`cucina_spegnimento` binding removal with "Adopt in all" (CA4-207).
