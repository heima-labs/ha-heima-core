# CA4-220 Group entities and switch suggestions — microtasks

Planning `0e0eae1f`. Spec: Layer 2 §6.1 "Actuator suggestions (CA4-197)", "Group entities
(CA4-220)"; Layer 8 §6.5 table row and "Multiple selection", §6.6 "Group overlap (CA4-220)",
§16 "Actuator suggestions", "Eligible entities". Review `docs/specs/v3/reviews/CA4-220.md`
S1–S10. Superseded scenarios: CA4-218/S4 and CA4-197/S2, S6, S12 (switch suggestion). Origin: the
Hue room group `light.cucina_2` and 15 home switches suggested as lights (2026-11-27).

Already decided (do not re-open):
- Group entity: its current state carries the attribute `entity_id` holding a list or set of
  entity id strings, or the attribute `group_entities`; its members are those ids. Read only on
  the slow configuration path (suggestions, template prefill, panel form), never in staging.
- A group entity yields no suggestion. A `review_required` catalog row (`ha_switch_v1`) yields no
  suggestion. Both entities match a catalog row, so neither falls through to `discovery_entity`
  or `device_sibling` (Layer 8 §6.5 "One suggestion per entity", CA4-211).
- `actuator_prefill` stays unchanged: `forms/template_prefill` uses it, and the switch template and
  a group entity chosen through a template keep their prefill.
- The Actuator form states, without blocking, the overlap of a group Actuator with an Actuator of
  one of its members, in both directions, against active Actuators and pending `add` edits.
  `ChangePreview` does not change.

## GSW-1 — suggestions and form overlap (Sol Medium)

- MT1 Suggestions: in `runtime/configuration_suggestions.py::compute_configuration_suggestions`
  (`:140`, entity loop near `:252`), skip an entity whose matching catalog row has
  `suggestion_match == "review_required"`, and skip a group entity, using `snapshot.states`
  attributes. One pure helper for the group rule.
- MT2 Panel overlap: in the Actuator form (`frontend/src/panel.js`, actuator draft), when
  `payload.entity_id` is a group entity in `hass.states` whose members include the `entity_id` of
  an active Actuator (`this._items.actuator`) or a pending Actuator `add`, or is a member of such a
  group entity that backs one, show one statement naming the other Actuators. New en/it key.
- Tests: Python `@pytest.mark.spec("CA4-220/S1")`, `S2`, `S5`, `S6` (group with `entity_id` list,
  Hue-like set, `group_entities`: no group suggestion; members suggested), `S7` (eligible switch:
  no suggestion), `S8` (switch template prefill still returns the question), `S10` (light without
  the attribute: suggested). Update `test_visible_relay_offers_switch_question` (CA4-218/S4) to
  the superseded result. Node `S3`, `S4` (overlap statement both directions, pending `add`
  included). S9 has no code path (membership is never stored): state it in the commit message.
- Gate: `bash scripts/v3_gates.sh CA4-220`; `npm test`; `npm run build`. mutmut applies to the
  group helper (C-08: a pure decision rule), not to the panel.
