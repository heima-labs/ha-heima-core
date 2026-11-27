# CA4-209 Producer requirements — microtasks

Planning `7970bbd3`. Spec: Layer 8 §6.5 table row, `SuggestionSource`, "Computed on demand",
"Producer requirements (CA4-209)", "Card summary"; Layer 8 §6.6 `FieldPresentation.requirement`,
`FusionRequirement`, `ProducerRequirement`, `VariantPresentation.match` (relative pointer), "Producer
fields (CA4-209)"; Layer 8 §16 "Producer requirements"; Layer 2 §3.4 "Requirement sources".
Review `docs/specs/v3/reviews/CA4-209.md` S1–S16 and its amendment. Panel scenarios have Node
tests, which the CA4 coverage checker does not read: cite them in the commit message.

Scope cut (P-13, developer-approved 2026-11-27): the only implemented consumer whose input has a
producer requirement is the routine guard capability `ambient_dark`
(`runtime/reaction_guard_capabilities.py`, D-AD-1; `occupancy` has a fixed binding). Implement the
generic mechanism with that consumer only: requirement in the schema, filtered producer field,
two-step creation with a Fusion, and the `producer_requirement` suggestion. The boolean and
categorical source rules and the attribute rows of Layer 2 §3.4 have no consumer yet and come with
their first consumer (`quiet_hours.v1`, `thermal_bounds`, `wind`, ...). Not covered now, reason
"no consumer at this HEAD": S1, S5, S6, S7, S8, S9, S10, S14, S15.

Already decided (do not re-open):
- `ProducerRequirement` and `FusionRequirement` exactly as Layer 8 §6.6 writes them;
  `FieldPresentation.requirement` is set only on a `reference="state_producer"` field.
- A guard binding `{capability, canonical_binding}` is a `variant` per capability that the guard
  contract permits (`ROUTINE_PERMITTED_CAPABILITIES`), matched by
  `{"/capability/capability_id": <id>}`; the variant id is the capability id.
  `occupancy`: `default` is the complete `OCCUPANCY_BINDING`, no producer field.
  `ambient_dark`: its `canonical_binding/fact_type` field carries
  `ProducerRequirement(fact_type=None, value_contract=FactValueContract("boolean"),
  location_kinds=frozenset({"room", "zone", "casa"}), slot=None,
  fusion=FusionRequirement("numeric.hysteresis_condition.v1", {"direction": "below"},
  ("illuminance",)))`. Derive it from the constants of `reaction_guard_capabilities.py`; do not
  copy literals into `form_schema.py`.
- Field choices: the producers, active or pending `add`, whose claim satisfies the requirement
  (equal `fact_type` when fixed, equal `value_contract`, a legal `Location`, and with `fusion` a
  Fusion rule of that strategy and parameters). Staging stays the authority (the subject-Room and
  `lx` checks of `validate_ambient_dark_binding`).
- "Create from an HA entity" with a `fusion`: step 1 the input, step 2 the Fusion rule `add`.
  Thresholds (`entry_threshold`, `exit_threshold`) are empty required decisions, never prefilled.
  The output `fact_type` is a required decision (the requirement fixes none). The Fusion `where`
  is the consumer subject's `Location` when `location_kinds` admits it, else a required decision.
- Entities are listed by default only when eligible (enabled, not hidden, no entity category:
  Layer 8 §6.5 "Eligible entities"), with "show all" for any other.
- A `producer_requirement` suggestion is derived only from the open change set's staging errors.
  Its key is `SuggestionKey("producer_requirement", "<object_kind>:<object_id>:<field_path>")`.

## PRQ-1 — backend requirement in the form schema (Sol Medium)

- MT1 Contracts: add `FusionRequirement` and `ProducerRequirement` beside `FieldPresentation`
  in `runtime/form_schema.py` (`:53`) and the field `requirement: ProducerRequirement | None = None`.
  `asdict` encodes `value_contract` and the `frozenset` as canonical JSON (sorted list).
- MT2 Guard binding variant: replace the `_GuardBinding` object presentation of `/bindings` items
  (`_GuardBinding` `:115`, `fact_type` branch `:232`) with a `variant` field as decided above.
  The archive shape `{capability, canonical_binding}` does not change.
- MT3 Choices: the `ambient_dark` `fact_type` choices are only the active Fusion outputs that
  satisfy the requirement. `SchemaReferences` (`:93`) gets what the filter needs from
  `registry.fusions.rules` (strategy `formula_id`, configuration `direction`, `produces`, `where`);
  fill it in `adapters/ha/object_websocket.py` (`:293`). `refs.fact_types` stays for other fields.
- MT4 Suggestion source: `producer_requirement` in `SuggestionSource`
  (`runtime/configuration_suggestions.py:23`), in the dismissal store sources
  (`adapters/ha/suggestion_dismissal_store.py:9`) and in `_suggestion_key`
  (`adapters/ha/object_websocket.py:73`). `suggestions/list` does not compute it (no change set).
- MT5 Panel pointer match (moved from PRQ-2, so the guard profile form keeps working):
  `schemaVariantFor` (`frontend/src/forms.js:68`) resolves a `match` key that starts with `/` as
  a pointer relative to the value; the member hiding at `frontend/src/panel.js:1215` hides the
  top-level member named by the pointer's first segment (Layer 8 §6.6 "Labels": a member named
  in `match` is fixed and not shown). Member-name matches keep working.
- Tests: CA4-209/S16 (variant per capability; `ambient_dark` choices filtered: a `below`
  hysteresis output is listed, an `above` one and a Sensor fact type are not; `occupancy` default
  is `OCCUPANCY_BINDING`); S4 (the requirement has a `fusion`, so no Sensor or binary_sensor
  fact type is a choice); S11 (`suggestions/list` over a snapshot with `weather`, `climate`,
  `input_boolean` and `schedule` entities yields no suggestion for them). Update
  `tests/v3/runtime/test_form_schema.py::test_guard_fact_type_choices_follow_active_fact_types`
  (CA4-213/S11) to the variant shape. Node: pointer match selects the `ambient_dark` and
  `occupancy` variants of existing guard bindings; existing guard profile form tests stay green.
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh CA4-209 CA4-213`. mutmut does not apply (schema projection,
  C-08).

## PRQ-2 — panel producer field and two-step creation (Luna High)

- MT1 (moved to PRQ-1 MT5: without it the guard profile form breaks after PRQ-1.)
- MT0 PRQ-1 review follow-up (`00638e96`): one constant for the `ambient_dark` binding version in
  `runtime/reaction_guard_capabilities.py`, used by `validate_ambient_dark_binding` (`:67`) and by
  the variant default in `runtime/form_schema.py` (`:345`); rename `form_schema._plain` to a public
  name (it is imported by `adapters/ha/object_websocket.py:17`).
- MT2 Pending adds: `referenceChoices` (`forms.js:92`) adds a pending `add` to a field with a
  `requirement` only when it satisfies the requirement (for `fusion`: a `fusion_rule` add with
  that `formula_id` and parameters, at a Location kind in `location_kinds`).
- MT3 "Create from an HA entity" next to a field with a `requirement.fusion`:
  - Step 1, the input: the existing producers of an `input_slots` slot (active Sensors from
    `objects/list` and pending Sensor adds whose `expected_device_class` is in the picker
    `device_classes` of the Sensor purpose template `layer2.environmental.<slot>`, from
    `forms/schema` `sensor`), or "create" with an entity of that template's picker, eligible by
    default, "show all" for any entity. Creating calls `forms/template_prefill` with that template
    (as `panel.js:483`) and opens the Sensor add form; its location defaults to the consumer
    subject's `Location`.
  - Step 2: the Fusion rule add form prefilled with the strategy, the requirement `parameters`,
    the input `FactRef`, `source_unit` from the input Sensor's `unit`, and `where` as decided;
    thresholds and output `fact_type` empty and required.
  - Both `add` edits enter the session change set; the Fusion output is chosen in the field at
    once (CA4-198 S9).
  - The panel holds one `_draft`; the flow suspends the consumer draft, stages each `add` through
    the ordinary path, and resumes the consumer draft with the field set. The Automations section
    loads the `sensor` and `fusion_rule` schemas it needs (`formKinds`, `forms.js:1`).
- Tests (Node): S2 (lux Sensor exists: step 1 lists it, step 2 prefill has no thresholds), S3 (no
  lux Sensor: step 1 creates it from an `illuminance` entity), S13 (a hidden entity is not listed
  until "show all"); MT2: a pending Sensor `add` is not a choice of the `ambient_dark` field (S4).
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh CA4-209`.

## PRQ-3 — panel `producer_requirement` suggestion (Sol Medium)

Planning `57da502c` (CA4-209 amendments: no dismissal, S17; variant-label summary, S18).

- MT1 Derivation: in the consumer's form, a staging error returned by `change_set/validate_edit`
  for the draft whose `field_path` is a field with a `requirement` in that object's schema and
  whose code is `unknown_reference` (as `validate_ambient_dark_binding` raises at
  `/bindings/0/canonical_binding/fact_type`) yields one suggestion card next to that field. It
  disappears when the error is gone.
- MT2 Card (Layer 8 §6.5 "Card summary"): the requirement's `fact_type`, or `slot.<slot>`, or,
  when it fixes neither, the label of the variant that carries the field
  (`variant.bindings.ambient_dark`), and the consumer's label. Accepting starts the PRQ-2 MT3
  flow for that field (`_startProducerFlow`). No dismiss and no restore.
- MT3 Cleanup: remove `producer_requirement` from the dismissal store sources
  (`adapters/ha/suggestion_dismissal_store.py:18`) and from `_suggestion_key`
  (`adapters/ha/object_websocket.py:86`); `SuggestionSource` keeps it (the card key).
- Tests: Node S12 (a guard profile draft whose `ambient_dark` binding names a Fusion output removed
  in the change set shows the card; after the flow the error and the card are gone), S17 (no
  dismiss control), S18 (summary "variant.bindings.ambient_dark" and the guard profile label).
  Python: a dismiss of a `producer_requirement` key is rejected as `invalid_format` (existing
  `_suggestion_key` rejection path).
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh CA4-209`.
