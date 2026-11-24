"""First-start object queries expose the null generation and enforce HA admin."""

import json
from hashlib import sha256
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import object_websocket
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
)
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from custom_components.heima.v3.runtime.suggestion_snapshot import (
    AreaSnapshot,
    EntitySnapshot,
    FloorSnapshot,
    SuggestionHASnapshot,
)
from tests.v3.adapters.ha.test_first_start_change_set import (
    _change_set,
    _routine_change_set,
    _stage_routine,
    stage_first_start_change_set,
    stage_first_start_preview,
)


@pytest.mark.spec("CA4-193/S11")
@pytest.mark.spec("CA4-193/S12")
def test_active_routine_and_guard_profile_are_queryable(monkeypatch):
    active = _stage_routine(_routine_change_set())
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 20, "object_kind": "reaction"})
    commands["heima/v3/objects/get"](
        hass,
        admin,
        {"id": 21, "object_kind": "guard_profile", "object_id": "living_occupancy"},
    )
    assert admin.results[0][1]["objects"][0]["object_id"] == "living_lights"
    assert admin.results[0][1]["objects"][0]["definition"]["reaction_id"] == "living_lights"
    reaction_definition = admin.results[0][1]["objects"][0]["definition"]
    assert set(reaction_definition) == {
        "reaction_id",
        "reaction_descriptor_id",
        "reaction_descriptor_version",
        "relation_profile",
        "subject",
        "canonical_descriptor_configuration",
        "display_name",
    }
    assert reaction_definition["relation_profile"] is None
    assert "trigger" in reaction_definition["canonical_descriptor_configuration"]
    assert "compiled_bundle" not in reaction_definition
    assert admin.results[1][1]["object"]["object_id"] == "living_occupancy"
    profile = admin.results[1][1]["object"]
    assert profile["used_by"] == ["living_lights"]
    assert set(profile["definition"]) == {"guard_profile_id", "subject", "bindings"}
    assert set(profile["definition"]["bindings"][0]) == {"capability", "canonical_binding"}
    assert profile["fingerprint"] == sha256(canonical_json_bytes(profile["definition"])).hexdigest()
    queried = admin.results[0][1]["objects"][0]
    edit = {
        "owner_layer": "layer5",
        "object_kind": "reaction",
        "object_id": queried["object_id"],
        "operation": "remove",
        "expected_fingerprint": queried["fingerprint"],
        "payload": None,
    }
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        active,
    )
    assert decoded.layer5_edits[0]["object_id"] == queried["object_id"]


@pytest.mark.spec("CA4-207/S5")
def test_guard_profile_query_lists_current_reactions_in_sorted_order(monkeypatch):
    active = _stage_routine(_routine_change_set())
    archive = json.loads(active.records[3].definition_bytes)
    second_reaction = dict(archive["definitions"][0])
    second_reaction["reaction_id"] = "alpha_lights"
    archive["definitions"].append(second_reaction)
    archive["definitions"].reverse()
    active = SimpleNamespace(
        records=(
            None,
            None,
            None,
            SimpleNamespace(definition_bytes=canonical_json_bytes(archive)),
        ),
        producers=active.producers,
    )
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()

    commands["heima/v3/objects/get"](
        hass,
        admin,
        {"id": 22, "object_kind": "guard_profile", "object_id": "living_occupancy"},
    )

    assert admin.results[0][1]["object"]["used_by"] == ["alpha_lights", "living_lights"]


@pytest.mark.spec("CA4-207/S8")
def test_guard_profile_query_has_empty_used_by_without_current_reactions(monkeypatch):
    active = _stage_routine(_routine_change_set())
    archive = json.loads(active.records[3].definition_bytes)
    archive["definitions"] = []
    active = SimpleNamespace(
        records=(
            None,
            None,
            None,
            SimpleNamespace(definition_bytes=canonical_json_bytes(archive)),
        ),
        producers=active.producers,
    )
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()

    commands["heima/v3/objects/get"](
        hass,
        admin,
        {"id": 23, "object_kind": "guard_profile", "object_id": "living_occupancy"},
    )

    assert admin.results[0][1]["object"]["used_by"] == []


class _Connection:
    def __init__(self, *, admin=True):
        self.user = SimpleNamespace(is_admin=admin)
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


class _WebsocketAPI:
    def __init__(self):
        self.commands = {}

    def websocket_command(self, schema):
        def decorate(handler):
            handler.command_schema = schema
            return handler

        return decorate

    def require_admin(self, handler):
        def guarded(hass, connection, message):
            if not connection.user.is_admin:
                connection.send_error(message["id"], "unauthorized", "Admin required")
                return
            handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.commands[handler.command_schema["type"]] = (hass, handler)


def _commands(monkeypatch, stored_composition=None, active_composition=None):
    api = _WebsocketAPI()
    monkeypatch.setattr(object_websocket, "import_module", lambda _: api)
    hass = object()
    object_websocket.register_object_websocket(
        hass,
        SimpleNamespace(
            stored_composition=stored_composition, active_composition=active_composition
        ),
    )
    assert set(api.commands) == {
        "heima/v3/objects/list",
        "heima/v3/objects/get",
        "heima/v3/reactions/descriptors",
        "heima/v3/suggestions/list",
    }
    return {name: handler for name, (_, handler) in api.commands.items()}, hass


def test_first_start_object_queries_return_null_generation(monkeypatch):
    commands, hass = _commands(monkeypatch)
    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 1, "object_kind": "room"})
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 2, "object_kind": "sensor", "object_id": "motion"}
    )
    assert admin.results == [
        (1, {"composed_generation_id": None, "objects": []}),
        (2, {"composed_generation_id": None, "object": None}),
    ]


def test_first_start_suggestions_list_all_ha_areas_and_reject_non_admin(monkeypatch):
    snapshot = SuggestionHASnapshot(
        (AreaSnapshot("living", "Living", "ground", frozenset()),),
        (FloorSnapshot("ground", "Ground", 0),),
        (),
        (),
        (),
        (),
        (),
    )
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    commands, hass = _commands(monkeypatch)
    non_admin = _Connection(admin=False)
    commands["heima/v3/suggestions/list"](hass, non_admin, {"id": 1})
    assert non_admin.results == []
    assert non_admin.errors[0][1] == "unauthorized"
    admin = _Connection()
    commands["heima/v3/suggestions/list"](hass, admin, {"id": 2})
    result = admin.results[0][1]
    assert result["composed_generation_id"] is None
    assert result["suggestions"][0]["key"] == {"source": "ha_area", "source_id": "living"}
    assert result["suggestions"][0]["definition"]["floor"] == 0


@pytest.mark.spec("CA4-197/S8")
def test_active_suggestions_use_registered_actuator_endpoints(monkeypatch):
    active = _stage_routine(_routine_change_set())
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        (
            EntitySnapshot("light.lamp", "light", None, None, None, None, None),
            EntitySnapshot("light.other", "light", None, None, None, None, None),
        ),
        (),
        (),
    )
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/suggestions/list"](hass, admin, {"id": 1})
    keys = [item["key"]["source_id"] for item in admin.results[0][1]["suggestions"]]
    assert keys == ["light.other:ha_light_v1"]


def test_non_admin_rejects_before_runtime_and_unknown_kind_rejects(monkeypatch):
    commands, hass = _commands(monkeypatch, stored_composition=object())
    user = _Connection(admin=False)
    for name, message in (
        ("heima/v3/objects/list", {"id": 3, "object_kind": "room"}),
        ("heima/v3/objects/get", {"id": 4, "object_kind": "room", "object_id": "x"}),
    ):
        commands[name](hass, user, message)
    assert [error[:2] for error in user.errors] == [
        (3, "unauthorized"),
        (4, "unauthorized"),
    ]
    assert user.results == []

    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 5, "object_kind": "unknown"})
    commands["heima/v3/objects/list"](hass, admin, {"id": 6, "object_kind": "room"})
    assert [error[:2] for error in admin.errors] == [
        (5, "invalid_format"),
        (6, "not_ready"),
    ]


def test_active_object_queries_read_staged_room_and_manifest_id(monkeypatch):
    change_set = {
        "base_composed_generation_id": None,
        "edits": [
            edit for edit in _change_set()["edits"] if edit["object_kind"] in ("room", "sensor")
        ],
    }
    registry = stage_first_start_change_set(
        change_set, area_names={}, states=SimpleNamespace(get=lambda _entity_id: None)
    )
    active = stage_first_start_preview(registry)
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 7, "object_kind": "room"})
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 8, "object_kind": "room", "object_id": "living"}
    )
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 9, "object_kind": "sensor", "object_id": "motion"}
    )
    generation_id = active.producers.manifest.composed_generation_id
    assert admin.results[0][1]["composed_generation_id"] == generation_id
    assert admin.results[0][1]["objects"][0]["object_id"] == "living"
    assert admin.results[1][1]["composed_generation_id"] == generation_id
    assert admin.results[1][1]["object"] == admin.results[0][1]["objects"][0]
    assert admin.results[2][1]["composed_generation_id"] == generation_id
    assert admin.results[2][1]["object"]["object_id"] == "motion"
    sensor_definition = admin.results[2][1]["object"]["definition"]
    assert sensor_definition["fact_type"] == "occupancy.evidence.motion.motion"
    json.dumps(sensor_definition)


@pytest.mark.spec("CA4-203/S12")
def test_generated_fusion_query_exposes_stability_edit_pointer(monkeypatch):
    from tests.v3.runtime.test_successor_change_set import _base

    active, _ = _base()
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 40, "object_kind": "fusion_rule", "object_id": "room_occupancy.living"}
    )
    commands["heima/v3/objects/list"](hass, admin, {"id": 41, "object_kind": "sensor"})
    assert admin.results[0][1]["object"]["editable_fields"] == ["/stability"]
    assert all(item["editable_fields"] is None for item in admin.results[1][1]["objects"])


def test_fusion_person_and_registered_descriptor_queries(monkeypatch):
    living = Location("room", room_id="living")
    fusion = FusionRule(
        "physical_living",
        (FactRef("occupancy.evidence.motion.motion", living),),
        DirectStrategy(),
        "occupancy.physical",
        living,
    )
    person = Person("ha-person", "resident", "ha-user")
    active = SimpleNamespace(
        records=(),
        registry=SimpleNamespace(
            generated_ids=frozenset(),
            fusions=SimpleNamespace(by_id={"physical_living": fusion}),
            persons=SimpleNamespace(by_person_id={"ha-person": person}),
        ),
        producers=SimpleNamespace(manifest=SimpleNamespace(composed_generation_id="generation")),
    )
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 30, "object_kind": "fusion_rule"})
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 31, "object_kind": "person", "object_id": "ha-person"}
    )
    commands["heima/v3/reactions/descriptors"](hass, admin, {"id": 32})
    assert admin.results[0][1]["objects"][0]["object_id"] == "physical_living"
    assert admin.results[1][1]["object"]["definition"]["household_role"] == "resident"
    descriptors = admin.results[2][1]["descriptors"]
    assert len(descriptors) == 1
    assert descriptors[0]["reaction_descriptor_id"] == "routine.actuation_bundle"
    assert descriptors[0]["version"] == "1"
    assert descriptors[0]["max_actuation_members"] == 8
    assert descriptors[0]["legal_action_intents"] == ["light_state"]
    json.dumps(descriptors)
    descriptors[0]["permitted_direct_envelope"]["axes"].append("tampered")
    commands["heima/v3/reactions/descriptors"](hass, admin, {"id": 34})
    assert admin.results[3][1]["descriptors"][0]["permitted_direct_envelope"]["axes"] == []
    user = _Connection(admin=False)
    commands["heima/v3/reactions/descriptors"](hass, user, {"id": 33})
    assert user.errors[0][:2] == (33, "unauthorized")
