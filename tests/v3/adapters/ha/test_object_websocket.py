"""First-start object queries expose the null generation and enforce HA admin."""

import asyncio
import json
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import object_websocket
from custom_components.heima.v3.adapters.ha.suggestion_dismissal_store import (
    SuggestionDismissalStore,
)
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import ActuatorDefaults
from custom_components.heima.v3.runtime.configuration_suggestions import (
    ConfigurationSuggestion,
    SuggestionKey,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationExclusion,
    DerivationKey,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.layer2_record import layer2_objects, read_layer2_record
from custom_components.heima.v3.runtime.layer6_recipient_staging import stage_layer6_recipients
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.staging_error import StagingFailure, StaleChangeSetBase
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from custom_components.heima.v3.runtime.suggestion_snapshot import (
    AreaSnapshot,
    EntitySnapshot,
    FloorSnapshot,
    StateSnapshot,
    SuggestionHASnapshot,
)
from custom_components.heima.v3.runtime.zone_staging import Zone
from tests.v3.support.first_start_builders import (
    make_change_set,
    routine_change_set,
    stage_first_start_change_set,
    stage_first_start_preview,
    stage_routine,
)
from tests.v3.support.layer2_record_views import layer2_record_with_objects
from tests.v3.support.successor_builders import successor_edit


@pytest.mark.spec("CA4-216/S3")
def test_zone_list_exposes_display_name_for_reference_choices():
    zone = Zone("upstairs", "Upstairs", frozenset({"bedroom"}))
    active = SimpleNamespace(
        records=(
            layer2_record_with_objects(
                (("zone", "upstairs", encode_layer2_definition("zone", zone)),)
            ),
        ),
        registry=SimpleNamespace(
            zones=SimpleNamespace(by_id={"upstairs": zone}), generated_ids=frozenset()
        ),
    )
    objects = object_websocket._objects(active, "zone")
    assert objects[0]["definition"]["display_name"] == "Upstairs"


@pytest.mark.spec("CA4-239/S1")
@pytest.mark.spec("CA4-239/S2")
def test_actuator_defaults_list_shows_effective_value_and_authored_state():
    active = SimpleNamespace(
        records=(layer2_record_with_objects(()),),
        registry=SimpleNamespace(actuator_defaults=None),
    )
    item = object_websocket._objects(active, "actuator_defaults")[0]
    assert item["definition"] == {"hold_duration": {"seconds": 1800}}
    assert item["authored"] is False and item["fingerprint"] is None
    defaults = ActuatorDefaults(Window(600))
    active.registry.actuator_defaults = defaults
    active.records = (
        layer2_record_with_objects(
            (
                (
                    "actuator_defaults",
                    "actuator_defaults",
                    encode_layer2_definition("actuator_defaults", defaults),
                ),
            )
        ),
    )
    item = object_websocket._objects(active, "actuator_defaults")[0]
    assert item["definition"] == {"hold_duration": {"seconds": 600}}
    assert item["authored"] is True
    assert item["fingerprint"] == object_definition_fingerprint("actuator_defaults", defaults)


def test_arch_s2_served_layer2_definitions_are_record_objects():
    active = stage_routine(routine_change_set())
    record = read_layer2_record(active.records[0])
    for kind in ("room", "opening", "sensor", "actuator"):
        stored = {
            item.object_id: item.definition
            for item in record.frame.objects
            if item.object_kind == kind
        }
        values = layer2_objects(record, kind)
        for item, value in zip(object_websocket._objects(active, kind), values):
            assert item["definition"] == stored[item["object_id"]]
            assert item["fingerprint"] == object_definition_fingerprint(kind, value)

    zone = Zone("upper", "Upper", frozenset({"living"}))
    person = Person("p1", "resident", None)
    fusion = FusionRule(
        "direct",
        (FactRef("lab.motion", Location("casa")),),
        DirectStrategy(),
        "lab.copy",
        Location("casa"),
    )
    defaults = ActuatorDefaults(Window(600))
    exclusion = DerivationExclusion(DerivationKey("ha_area", "living"))
    hold = ReconciliationHold("room", "living", None, "staging_error", ())
    extra = (
        ("zone", "upper", zone),
        ("person", "p1", person),
        ("fusion_rule", "direct", fusion),
        ("actuator_defaults", "actuator_defaults", defaults),
        ("derivation_exclusion", "ha_area:living", exclusion),
        ("reconciliation_hold", "room:living", hold),
    )
    staged = layer2_record_with_objects(
        tuple(
            (kind, object_id, encode_layer2_definition(kind, value))
            for kind, object_id, value in extra
        )
    )
    synthetic = SimpleNamespace(
        records=(staged, None, None, SimpleNamespace(definition_bytes=b'{"definitions":[]}')),
        registry=SimpleNamespace(
            zones=SimpleNamespace(by_id={"upper": zone}),
            persons=SimpleNamespace(by_person_id={"p1": person}),
            fusions=SimpleNamespace(by_id={"direct": fusion}),
            actuator_defaults=defaults,
            generated_ids=frozenset(),
        ),
    )
    frame = read_layer2_record(staged).frame
    for kind, object_id, value in extra:
        item = object_websocket._objects(synthetic, kind)[0]
        stored = next(
            row.definition
            for row in frame.objects
            if (row.object_kind, row.object_id) == (kind, object_id)
        )
        assert item["definition"] == stored
        assert item["fingerprint"] == object_definition_fingerprint(kind, value)


def test_arch_s2_unchanged_room_replace_revalidates_same_fingerprint():
    from tests.v3.support.successor_builders import successor_base

    active, _ = successor_base()
    item = object_websocket._objects(active, "room")[0]
    edit = {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": item["object_id"],
        "operation": "replace",
        "expected_fingerprint": item["fingerprint"],
        "payload": item["definition"],
    }
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        active,
    )
    assert (
        object_definition_fingerprint("room", decoded.definitions.rooms[0]) == item["fingerprint"]
    )


@pytest.mark.spec("CA4-193/S11")
@pytest.mark.spec("CA4-193/S12")
def test_active_routine_and_guard_profile_are_queryable(monkeypatch):
    active = stage_routine(routine_change_set())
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
        "group_label",
    }
    assert reaction_definition["relation_profile"] is None
    assert "trigger" in reaction_definition["canonical_descriptor_configuration"]
    assert "compiled_bundle" not in reaction_definition
    assert admin.results[1][1]["object"]["object_id"] == "living_occupancy"
    profile = admin.results[1][1]["object"]
    assert profile["used_by"] == ["living_lights"]
    assert set(profile["definition"]) == {"guard_profile_id", "subject", "bindings"}
    assert set(profile["definition"]["bindings"][0]) == {
        "capability",
        "canonical_binding",
    }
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
    active = stage_routine(routine_change_set())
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
    active = stage_routine(routine_change_set())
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


@pytest.mark.spec("CA4-245/S19")
def test_actuator_list_and_get_report_sorted_current_reactions(monkeypatch):
    active = stage_routine(routine_change_set(member_count=2))
    archive = json.loads(active.records[3].definition_bytes)
    second = deepcopy(archive["definitions"][0])
    second["reaction_id"] = "alpha_lights"
    archive["definitions"].append(second)
    archive["definitions"].reverse()
    active = SimpleNamespace(
        records=(
            *active.records[:3],
            SimpleNamespace(definition_bytes=canonical_json_bytes(archive)),
        ),
        registry=active.registry,
        producers=active.producers,
    )
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 24, "object_kind": "actuator"})
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 25, "object_kind": "actuator", "object_id": "lamp"}
    )
    assert admin.results[0][1]["objects"][0]["used_by"] == ["alpha_lights", "living_lights"]
    assert admin.results[1][1]["object"]["used_by"] == ["alpha_lights", "living_lights"]


@pytest.mark.spec("CA4-245/S19")
def test_actuator_used_by_ignores_removed_reactions(monkeypatch):
    active = stage_routine(routine_change_set())
    archive = json.loads(active.records[3].definition_bytes)
    archive["definitions"] = []
    active = SimpleNamespace(
        records=(
            *active.records[:3],
            SimpleNamespace(definition_bytes=canonical_json_bytes(archive)),
        ),
        registry=active.registry,
        producers=active.producers,
    )
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 26, "object_kind": "actuator", "object_id": "lamp"}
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
            return handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.commands[handler.command_schema["type"]] = (hass, handler)

    def async_response(self, handler):
        return handler


class _MemoryStore:
    def __init__(self):
        self.data = None

    async def async_load(self):
        return self.data

    async def async_save(self, data):
        self.data = data


@given(
    st.sets(
        st.tuples(
            st.sampled_from(
                (
                    "ha_area",
                    "ha_label",
                    "floor",
                    "person_user",
                    "actuator_entity",
                    "discovery_entity",
                    "device_sibling",
                )
            ),
            st.text(min_size=1, max_size=12),
        ),
        max_size=8,
    )
)
def test_dismissal_store_round_trips_any_valid_key_set(key_pairs):
    keys = frozenset(SuggestionKey(source, source_id) for source, source_id in key_pairs)
    storage = _MemoryStore()

    async def round_trip():
        writer = SuggestionDismissalStore(storage)
        for key in keys:
            await writer.dismiss(key)
        reader = SuggestionDismissalStore(storage)
        assert await reader.keys() == keys

    asyncio.run(round_trip())


def _commands(monkeypatch, stored_composition=None, active_composition=None, store=None):
    api = _WebsocketAPI()
    persistent_store = store or _MemoryStore()

    async def consent_authority_person_ids():
        return ()

    def import_module(name):
        if name == "homeassistant.components.websocket_api":
            return api
        if name == "homeassistant.helpers.storage":
            return SimpleNamespace(Store=lambda *_args: persistent_store)
        if name == "voluptuous":
            return SimpleNamespace(Required=lambda key: key, Optional=lambda key, **_kwargs: key)
        raise AssertionError(name)

    monkeypatch.setattr(object_websocket, "import_module", import_module)
    hass = object()
    object_websocket.register_object_websocket(
        hass,
        SimpleNamespace(
            stored_composition=stored_composition,
            active_composition=active_composition,
            consent_authority_person_ids=consent_authority_person_ids,
        ),
    )
    assert set(api.commands) == {
        "heima/v3/objects/list",
        "heima/v3/objects/get",
        "heima/v3/reactions/descriptors",
        "heima/v3/forms/schema",
        "heima/v3/forms/template_prefill",
        "heima/v3/suggestions/list",
        "heima/v3/goals/list",
        "heima/v3/suggestions/dismiss",
        "heima/v3/suggestions/restore",
    }
    return {name: handler for name, (_, handler) in api.commands.items()}, hass


@pytest.mark.spec("CA4-198/S13")
def test_form_schema_is_admin_only_and_works_before_first_start(monkeypatch):
    commands, hass = _commands(monkeypatch)
    non_admin = _Connection(admin=False)
    commands["heima/v3/forms/schema"](hass, non_admin, {"id": 61, "object_kind": "room"})
    assert non_admin.errors[0][1] == "unauthorized"
    admin = _Connection()
    commands["heima/v3/forms/schema"](hass, admin, {"id": 62, "object_kind": "room"})
    assert admin.results[0][1]["object_kind"] == "room"
    assert admin.results[0][1]["fields"]


def test_arch_s2_recipient_schema_and_object_queries(monkeypatch):
    generation, record, _ = stage_layer6_recipients(
        frozenset(),
        edits=(
            {
                "object_id": "installer",
                "operation": "add",
                "payload": {
                    "recipient_id": "installer",
                    "ha_person_id": None,
                    "endpoints": [],
                    "administrator": True,
                },
            },
        ),
    )
    active = SimpleNamespace(
        layer6=generation,
        records=(None, None, None, None, record),
        producers=SimpleNamespace(manifest=SimpleNamespace(composed_generation_id="g1")),
        registry=SimpleNamespace(
            rooms=SimpleNamespace(by_id={}),
            zones=SimpleNamespace(by_id={}),
            topology=SimpleNamespace(by_opening_id={}),
            sensors=SimpleNamespace(sensors=()),
            fusions=SimpleNamespace(rules=()),
            producers=SimpleNamespace(state_claims=()),
        ),
    )
    commands, _ = _commands(monkeypatch, active_composition=active)
    services = SimpleNamespace(
        async_services_for_domain=lambda domain: {"mobile_app_phone": object(), "email": object()}
    )
    hass = SimpleNamespace(services=services)
    admin = _Connection()
    commands["heima/v3/forms/schema"](hass, admin, {"id": 71, "object_kind": "recipient"})
    fields = {item["field_path"]: item for item in admin.results[-1][1]["fields"]}
    assert fields["/ha_person_id"]["widget"] == "ha_picker"
    assert fields["/ha_person_id"]["picker"]["registry"] == "person"
    endpoint = next(
        item for item in fields["/endpoints"]["item_fields"] if item["field_path"] == "/service"
    )
    assert endpoint["widget"] == "choice"
    assert endpoint["choices"] == ["notify.email", "notify.mobile_app_phone"]
    commands["heima/v3/objects/list"](hass, admin, {"id": 72, "object_kind": "recipient"})
    listed = admin.results[-1][1]["objects"]
    assert len(listed) == 1
    assert listed[0]["definition"] == {
        "recipient_id": "installer",
        "ha_person_id": None,
        "endpoints": [],
        "administrator": True,
    }
    assert (
        listed[0]["definition"] == json.loads(record.definition_bytes)["objects"][0]["definition"]
    )
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 73, "object_kind": "recipient", "object_id": "installer"}
    )
    assert admin.results[-1][1]["object"] == listed[0]


@pytest.mark.spec("CA4-215/S1")
@pytest.mark.spec("CA4-215/S2")
@pytest.mark.spec("CA4-215/S3")
@pytest.mark.spec("CA4-215/S4")
@pytest.mark.spec("CA4-215/S6")
@pytest.mark.spec("CA4-215/S7")
def test_template_prefill_matches_suggestion_and_reports_inapplicable(monkeypatch):
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        (
            EntitySnapshot("sensor.temp", "sensor", "temperature", "measurement", "°C", None, None),
            EntitySnapshot(
                "sensor.wrong_unit",
                "sensor",
                "temperature",
                "measurement",
                "W",
                None,
                None,
            ),
            EntitySnapshot(
                "sensor.pressure",
                "sensor",
                "atmospheric_pressure",
                "measurement",
                "hPa",
                None,
                None,
            ),
            EntitySnapshot("switch.x", "switch", None, None, None, None, None),
        ),
        (),
        (),
    )
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    commands, hass = _commands(monkeypatch)
    admin = _Connection()
    commands["heima/v3/forms/template_prefill"](
        hass,
        admin,
        {
            "id": 1,
            "template_id": "layer2.environmental.temperature",
            "entity_id": "sensor.temp",
        },
    )
    asyncio.run(commands["heima/v3/suggestions/list"](hass, admin, {"id": 2}))
    result = admin.results[0][1]
    suggestion = next(
        item
        for item in admin.results[1][1]["suggestions"]
        if item["definition"].get("binding", {}).get("entity_id") == "sensor.temp"
    )
    assert result == {
        key: value
        for key, value in suggestion.items()
        if key not in {"key", "operation", "expected_fingerprint", "dismissed"}
    }
    commands["heima/v3/forms/template_prefill"](
        hass,
        admin,
        {
            "id": 3,
            "template_id": "layer2.environmental.temperature",
            "entity_id": "sensor.wrong_unit",
        },
    )
    commands["heima/v3/forms/template_prefill"](
        hass,
        admin,
        {
            "id": 4,
            "template_id": "layer2.environmental.pressure",
            "entity_id": "sensor.pressure",
        },
    )
    assert admin.results[-1][1]["template_id"] == "layer2.environmental.pressure"
    commands["heima/v3/forms/template_prefill"](
        hass,
        admin,
        {"id": 5, "template_id": "layer2.channel.ha_light_v1", "entity_id": "switch.x"},
    )
    commands["heima/v3/forms/template_prefill"](
        hass,
        admin,
        {
            "id": 6,
            "template_id": "layer2.occupancy_evidence",
            "entity_id": "binary_sensor.gone",
        },
    )
    commands["heima/v3/forms/template_prefill"](
        hass, admin, {"id": 7, "template_id": "missing", "entity_id": "sensor.temp"}
    )
    assert [item[1] for item in admin.errors] == [
        "template_not_applicable",
        "template_not_applicable",
        "template_not_applicable",
        "invalid_format",
    ]
    assert [item[2] for item in admin.errors[:3]] == [
        "template_not_applicable.rule_mismatch",
        "template_not_applicable.rule_mismatch",
        "template_not_applicable.entity_missing",
    ]


@pytest.mark.spec("CA4-248/S7")
def test_weather_attribute_template_requires_declared_unit(monkeypatch):
    entity = EntitySnapshot("weather.home", "weather", None, None, None, None, None)
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        (entity,),
        (StateSnapshot("weather.home", "sunny", {"wind_speed_unit": "km/h"}),),
        (),
    )
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    commands, hass = _commands(monkeypatch)
    admin = _Connection()
    request = {"template_id": "layer2.attribute.weather.wind_speed", "entity_id": "weather.home"}
    commands["heima/v3/forms/template_prefill"](hass, admin, {"id": 1, **request})
    assert admin.results[-1][1]["definition"]["binding"]["attribute"] == "wind_speed"
    for index, attributes in enumerate(({}, {"wind_speed_unit": "unknown"}), start=2):
        missing = SuggestionHASnapshot(
            (), (), (), (), (entity,), (StateSnapshot("weather.home", "sunny", attributes),), ()
        )
        monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: missing)
        commands["heima/v3/forms/template_prefill"](hass, admin, {"id": index, **request})
        assert admin.errors[-1][1] == "template_not_applicable"


@pytest.mark.spec("CA4-215/S8")
def test_template_prefill_ignores_dismissal_and_requires_admin(monkeypatch):
    entity = EntitySnapshot("sensor.temp", "sensor", "temperature", "measurement", "°C", None, None)
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    store = _MemoryStore()
    key = SuggestionKey("discovery_entity", "sensor.temp:state")
    asyncio.run(SuggestionDismissalStore(store).dismiss(key))
    commands, hass = _commands(monkeypatch, store=store)
    message = {
        "id": 1,
        "template_id": "layer2.environmental.temperature",
        "entity_id": "sensor.temp",
    }
    non_admin = _Connection(admin=False)
    commands["heima/v3/forms/template_prefill"](hass, non_admin, message)
    assert non_admin.errors[0][1] == "unauthorized"
    admin = _Connection()
    commands["heima/v3/forms/template_prefill"](hass, admin, message)
    assert admin.results[0][1]["definition"]["binding"]["entity_id"] == "sensor.temp"
    assert asyncio.run(SuggestionDismissalStore(store).keys()) == frozenset({key})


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


def test_first_start_room_suggestions_are_empty_and_non_admin_is_rejected(monkeypatch):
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
    asyncio.run(commands["heima/v3/suggestions/list"](hass, admin, {"id": 2}))
    result = admin.results[0][1]
    assert result["composed_generation_id"] is None
    assert result["suggestions"] == []


def test_suggestion_commands_require_admin_and_valid_identity(monkeypatch):
    commands, hass = _commands(monkeypatch)
    non_admin = _Connection(admin=False)
    commands["heima/v3/suggestions/dismiss"](
        hass,
        non_admin,
        {
            "id": 3,
            "operation_id": "dismiss-unauthorized",
            "key": {"source": "ha_area", "source_id": "living"},
        },
    )
    assert non_admin.errors[0][:2] == (3, "unauthorized")

    admin = _Connection()
    asyncio.run(
        commands["heima/v3/suggestions/dismiss"](
            hass,
            admin,
            {
                "id": 4,
                "operation_id": "",
                "key": {"source": "ha_area", "source_id": "living"},
            },
        )
    )
    asyncio.run(
        commands["heima/v3/suggestions/restore"](
            hass,
            admin,
            {
                "id": 5,
                "operation_id": "restore-invalid-key",
                "key": {"source": "unsupported", "source_id": "living"},
            },
        )
    )
    assert [error[:2] for error in admin.errors] == [
        (4, "invalid_format"),
        (5, "invalid_format"),
    ]


@pytest.mark.parametrize(
    ("operation_id", "key"),
    [
        (7, {"source": "ha_area", "source_id": "living"}),
        ("", {"source": "ha_area", "source_id": "living"}),
        ("bad-key-shape", {"source": "ha_area"}),
        ("bad-source-type", {"source": [], "source_id": "living"}),
        ("bad-source-id-type", {"source": "ha_area", "source_id": 7}),
        ("empty-source-id", {"source": "ha_area", "source_id": ""}),
        (
            "producer-requirement",
            {
                "source": "producer_requirement",
                "source_id": "guard_profile:kitchen_guard:/bindings/0/canonical_binding/fact_type",
            },
        ),
    ],
)
def test_suggestion_dismiss_rejects_invalid_operation_or_key(monkeypatch, operation_id, key):
    commands, hass = _commands(monkeypatch)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/suggestions/dismiss"](
            hass,
            admin,
            {"id": 6, "operation_id": operation_id, "key": key},
        )
    )
    assert admin.errors[0][:2] == (6, "invalid_format")


@pytest.mark.parametrize(
    "stored",
    [
        [],
        {},
        {"keys": {}},
        {"keys": ["bad-key"]},
        {"keys": [{"source": "ha_area", "source_id": "living", "extra": True}]},
        {"keys": [{"source": [], "source_id": "living"}]},
        {"keys": [{"source": "unknown", "source_id": "living"}]},
        {"keys": [{"source": "ha_area", "source_id": 7}]},
        {"keys": [{"source": "ha_area", "source_id": ""}]},
    ],
)
def test_dismissal_store_rejects_invalid_persisted_shapes(stored):
    storage = _MemoryStore()
    storage.data = stored
    dismissal_store = SuggestionDismissalStore(storage)

    async def read():
        await dismissal_store.keys()

    with pytest.raises(RuntimeError):
        asyncio.run(read())


@pytest.mark.spec("CA4-197/S15")
def test_dismissal_is_shared_persistent_restorable_and_recomputed(monkeypatch):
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
    store = _MemoryStore()
    change_set = {
        "base_composed_generation_id": None,
        "edits": [edit for edit in make_change_set()["edits"] if edit["object_kind"] == "room"],
    }
    registry = stage_first_start_change_set(
        change_set, area_names={}, states=SimpleNamespace(get=lambda _entity_id: None)
    )
    active = stage_first_start_preview(registry)
    commands, hass = _commands(monkeypatch, store=store, active_composition=active)
    key = {"source": "ha_area", "source_id": "living"}
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/suggestions/dismiss"](
            hass, admin, {"id": 10, "operation_id": "dismiss-1", "key": key}
        )
    )
    assert admin.results[-1][1] == {
        "operation_id": "dismiss-1",
        "key": key,
        "dismissed": True,
    }

    # The shared Store hides the key for every administrator.
    another_admin = _Connection()
    asyncio.run(commands["heima/v3/suggestions/list"](hass, another_admin, {"id": 11}))
    assert another_admin.results[0][1]["suggestions"] == []

    # HA-area dismissal keys remain valid for derived Room cards; there are no Room suggestions.
    restarted, restarted_hass = _commands(monkeypatch, store=store, active_composition=active)
    asyncio.run(
        restarted["heima/v3/suggestions/list"](
            restarted_hass, another_admin, {"id": 12, "show_dismissed": True}
        )
    )
    assert another_admin.results[-1][1]["suggestions"] == []
    assert store.data == {"keys": [key]}

    asyncio.run(
        restarted["heima/v3/suggestions/restore"](
            restarted_hass, admin, {"id": 13, "operation_id": "restore-1", "key": key}
        )
    )
    asyncio.run(restarted["heima/v3/suggestions/list"](restarted_hass, admin, {"id": 14}))
    assert admin.results[-1][1]["suggestions"] == []
    assert store.data == {"keys": []}


@pytest.mark.spec("CA4-197/S15")
def test_list_drops_dismissal_when_its_source_disappears(monkeypatch):
    snapshot = SuggestionHASnapshot(
        (AreaSnapshot("living", "Living", None, frozenset()),), (), (), (), (), (), ()
    )
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    store = _MemoryStore()
    commands, hass = _commands(monkeypatch, store=store)
    admin = _Connection()
    key = {"source": "ha_area", "source_id": "living"}
    asyncio.run(
        commands["heima/v3/suggestions/dismiss"](
            hass, admin, {"id": 20, "operation_id": "dismiss-2", "key": key}
        )
    )
    snapshot = SuggestionHASnapshot((), (), (), (), (), (), ())
    asyncio.run(
        commands["heima/v3/suggestions/list"](hass, admin, {"id": 21, "show_dismissed": True})
    )
    assert admin.results[-1][1]["suggestions"] == []
    assert store.data == {"keys": []}


@pytest.mark.spec("CA4-211/S6")
def test_list_drops_sibling_dismissal_when_entity_matches_catalog(monkeypatch):
    sibling = ConfigurationSuggestion(
        SuggestionKey("device_sibling", "device-1:light.lamp"), "sensor", {}, ()
    )
    actuator = ConfigurationSuggestion(
        SuggestionKey("actuator_entity", "light.lamp:ha_light_v1"), "actuator", {}, ()
    )
    current = [sibling]
    monkeypatch.setattr(
        object_websocket,
        "compute_configuration_suggestions",
        lambda *_args: tuple(current),
    )
    monkeypatch.setattr(
        object_websocket,
        "snapshot_suggestion_ha",
        lambda _hass: SuggestionHASnapshot((), (), (), (), (), (), ()),
    )
    store = _MemoryStore()
    commands, hass = _commands(monkeypatch, store=store)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/suggestions/dismiss"](
            hass,
            admin,
            {
                "id": 30,
                "operation_id": "dismiss-sibling",
                "key": {"source": "device_sibling", "source_id": "device-1:light.lamp"},
            },
        )
    )

    current[:] = [actuator]
    asyncio.run(
        commands["heima/v3/suggestions/list"](hass, admin, {"id": 31, "show_dismissed": True})
    )
    assert admin.results[-1][1]["suggestions"][0]["key"] == {
        "source": "actuator_entity",
        "source_id": "light.lamp:ha_light_v1",
    }
    assert store.data == {"keys": []}


@pytest.mark.spec("CA4-197/S8")
def test_active_suggestions_use_registered_actuator_endpoints(monkeypatch):
    active = stage_routine(routine_change_set())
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
    asyncio.run(commands["heima/v3/suggestions/list"](hass, admin, {"id": 1}))
    keys = [item["key"]["source_id"] for item in admin.results[0][1]["suggestions"]]
    assert keys == ["light.other:ha_light_v1"]


@pytest.mark.spec("CA4-239/S11")
@pytest.mark.spec("CA4-229/S18")
def test_goals_query_accepts_pending_room_and_returns_not_found(monkeypatch):
    active = stage_routine(routine_change_set())
    change_set = {
        "base_composed_generation_id": active.producers.manifest.composed_generation_id,
        "edits": [],
    }
    snapshot = SuggestionHASnapshot(
        (AreaSnapshot("living", "Living", None, frozenset()),),
        (),
        (),
        (),
        (EntitySnapshot("light.other", "light", None, None, None, None, "living"),),
        (),
        (),
    )
    monkeypatch.setattr(object_websocket, "snapshot_suggestion_ha", lambda _hass: snapshot)
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass, admin, {"id": 1, "room_id": "living", "change_set": change_set}
        )
    )
    result = admin.results[0][1]
    assert result["room_id"] == "living"
    assert result["goals"][0]["required_guard_bindings"] == [
        {
            "capability": {"capability_id": "occupancy", "version": "1"},
            "canonical_binding": {
                "fact_type": "occupancy",
                "where": {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None},
            },
        }
    ]
    assert result["goals"][0]["needs"][0]["suggestion_keys"] == [
        {"source": "actuator_entity", "source_id": "light.other:ha_light_v1"}
    ]
    assert result["errors"] == []
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass, admin, {"id": 2, "room_id": "unknown", "change_set": change_set}
        )
    )
    assert admin.results[1][1]["goals"] is None
    assert admin.results[1][1]["staged_reactions"] == []


@pytest.mark.spec("CA4-259/S15")
def test_goals_list_returns_resolved_preset_drafts(monkeypatch):
    active = stage_routine(routine_change_set())
    monkeypatch.setattr(
        object_websocket,
        "snapshot_suggestion_ha",
        lambda _hass: SuggestionHASnapshot((), (), (), (), (), (), ()),
    )
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass,
            admin,
            {
                "id": 1,
                "room_id": "living",
                "change_set": {
                    "base_composed_generation_id": active.producers.manifest.composed_generation_id,
                    "edits": [],
                },
            },
        )
    )
    entry, vacancy = admin.results[0][1]["goals"]
    assert [entry["preset_id"], vacancy["preset_id"]] == ["room_entry_light", "room_vacancy_off"]
    assert entry["configuration"]["reaction_id"] == "living_routine_actuation_bundle"
    assert (
        entry["configuration"]["canonical_descriptor_configuration"]["guard_profile_id"]
        == "living_occupancy"
    )
    assert (
        entry["configuration"]["canonical_descriptor_configuration"]["bundle"][0]["actuator_id"]
        == "lamp"
    )
    assert vacancy["configuration"]["canonical_descriptor_configuration"]["bundle"][0][
        "parameters"
    ] == {"power": False}


@pytest.mark.spec("CA4-259/S15")
def test_goals_list_pending_reaction_remove_keeps_id_reserved(monkeypatch):
    change_set = routine_change_set()
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    reaction_id = "living_routine_actuation_bundle"
    reaction["object_id"] = reaction_id
    reaction["payload"]["reaction_id"] = reaction_id
    base = stage_routine(change_set)
    definition = next(
        item
        for item in json.loads(base.records[3].definition_bytes)["definitions"]
        if item["reaction_id"] == reaction_id
    )
    remove = {
        "owner_layer": "layer5",
        "object_kind": "reaction",
        "object_id": reaction_id,
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("reaction", definition),
        "payload": None,
    }
    monkeypatch.setattr(
        object_websocket,
        "snapshot_suggestion_ha",
        lambda _hass: SuggestionHASnapshot((), (), (), (), (), (), ()),
    )
    commands, hass = _commands(monkeypatch, active_composition=base)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass,
            admin,
            {
                "id": 1,
                "room_id": "living",
                "change_set": {
                    "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                    "edits": [remove],
                },
            },
        )
    )
    assert admin.errors == []
    assert admin.results[0][1]["goals"][0]["configuration"]["reaction_id"] == (
        "living_routine_actuation_bundle_2"
    )


def _successor_goals(monkeypatch, edits, *, room_id="living"):
    base = stage_routine(routine_change_set())
    monkeypatch.setattr(
        object_websocket,
        "snapshot_suggestion_ha",
        lambda _hass: SuggestionHASnapshot((), (), (), (), (), (), ()),
    )
    reaction = deepcopy(
        next(edit for edit in routine_change_set()["edits"] if edit["object_kind"] == "reaction")
    )
    reaction["object_id"] = "pending_lights"
    reaction["payload"]["reaction_id"] = "pending_lights"
    edits.append(reaction)
    edits.sort(key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"]))
    commands, hass = _commands(monkeypatch, active_composition=base)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass,
            admin,
            {
                "id": 1,
                "room_id": room_id,
                "change_set": {
                    "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                    "edits": edits,
                },
            },
        )
    )
    assert admin.errors == []
    return admin.results[0][1]


def test_goals_query_empty_successor_uses_active_room(monkeypatch):
    base = stage_routine(routine_change_set())
    monkeypatch.setattr(
        object_websocket,
        "snapshot_suggestion_ha",
        lambda _hass: SuggestionHASnapshot((), (), (), (), (), (), ()),
    )
    commands, hass = _commands(monkeypatch, active_composition=base)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass,
            admin,
            {
                "id": 1,
                "room_id": "living",
                "change_set": {
                    "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                    "edits": [],
                },
            },
        )
    )
    assert admin.errors == []
    assert admin.results[0][1]["goals"]
    assert admin.results[0][1]["room_id"] == "living"


def test_goals_query_empty_successor_rejects_stale_base(monkeypatch):
    base = stage_routine(routine_change_set())
    commands, hass = _commands(monkeypatch, active_composition=base)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass,
            admin,
            {
                "id": 1,
                "room_id": "living",
                "change_set": {"base_composed_generation_id": "stale", "edits": []},
            },
        )
    )
    assert admin.results == []
    assert admin.errors[0][1] == "conflict"


def _base_object(kind, object_id):
    base = stage_routine(routine_change_set())
    objects = getattr(
        base.registry, {"room": "rooms", "sensor": "sensors", "actuator": "actuators"}[kind]
    )
    return objects.by_id[object_id]


@pytest.mark.spec("CA4-230/S4")
def test_goals_query_pending_actuator_remove_unmeets_channel(monkeypatch):
    result = _successor_goals(
        monkeypatch,
        [successor_edit("actuator", "lamp", _base_object("actuator", "lamp"), "remove", None)],
    )
    assert result["errors"] == []
    needs = result["staged_reactions"][0]["needs"]
    assert needs[0]["kind"] == "channel"
    assert needs[0]["met"] is False


@pytest.mark.spec("CA4-230/S5")
def test_goals_query_pending_sensor_move_unmeets_old_room_producer(monkeypatch):
    sensor = _base_object("sensor", "motion")
    moved = deepcopy(
        next(
            item
            for item in object_websocket._objects(stage_routine(routine_change_set()), "sensor")
            if item["object_id"] == "motion"
        )["definition"]
    )
    moved["where"] = {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
    result = _successor_goals(
        monkeypatch,
        [successor_edit("sensor", "motion", sensor, "replace", moved)],
    )
    assert result["errors"] == []
    needs = result["staged_reactions"][0]["needs"]
    assert needs[1]["kind"] == "generated_producer"
    assert needs[1]["met"] is False


@pytest.mark.spec("CA4-230/S6")
def test_goals_query_pending_room_remove_conflicts(monkeypatch):
    result = _successor_goals(
        monkeypatch,
        [successor_edit("room", "living", _base_object("room", "living"), "remove", None)],
    )
    assert result["errors"][0]["code"] == "conflict"
    assert result["errors"][0]["field_path"] == "/object_kind"


def test_goals_query_admin_readiness_and_decode_errors(monkeypatch):
    commands, hass = _commands(monkeypatch, stored_composition=object())
    denied = _Connection(admin=False)
    commands["heima/v3/goals/list"](hass, denied, {"id": 1, "room_id": "x"})
    assert denied.errors[0][1] == "unauthorized"
    admin = _Connection()
    asyncio.run(commands["heima/v3/goals/list"](hass, admin, {"id": 2, "room_id": "x"}))
    assert admin.errors[0][1] == "not_ready"
    commands, hass = _commands(monkeypatch)
    admin = _Connection()
    asyncio.run(
        commands["heima/v3/goals/list"](hass, admin, {"id": 3, "room_id": "x", "change_set": {}})
    )
    assert admin.errors[0][1] == "invalid_format"
    monkeypatch.setattr(
        object_websocket,
        "snapshot_suggestion_ha",
        lambda _hass: SuggestionHASnapshot((), (), (), (), (), (), ()),
    )
    asyncio.run(commands["heima/v3/goals/list"](hass, admin, {"id": 4, "room_id": "x"}))
    assert admin.results[0][1] == {
        "composed_generation_id": None,
        "room_id": "x",
        "goals": None,
        "staged_reactions": [],
        "errors": [],
    }


def test_goals_query_reports_stale_base_and_bound_decode_failure(monkeypatch):
    commands, hass = _commands(monkeypatch)
    admin = _Connection()

    def stale(_change_set):
        raise StaleChangeSetBase()

    monkeypatch.setattr(object_websocket, "decode_change_set", stale)
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass, admin, {"id": 1, "room_id": "living", "change_set": {}}
        )
    )
    assert admin.errors[0][1] == "conflict"

    def bound(_change_set):
        raise StagingFailure("required", "/payload", "Missing field").bind(
            "layer2", "room", "living"
        )

    monkeypatch.setattr(object_websocket, "decode_change_set", bound)
    asyncio.run(
        commands["heima/v3/goals/list"](
            hass, admin, {"id": 2, "room_id": "living", "change_set": {}}
        )
    )
    assert admin.results[0][1]["errors"][0] == {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "living",
        "code": "required",
        "field_path": "/payload",
        "params": {},
    }


def test_device_suggestions_use_derived_room_without_room_suggestion(monkeypatch):
    generation = object_websocket.SuggestionGeneration(
        (Room("living", "kitchen", "Living", 0),),
    )
    snapshot = SuggestionHASnapshot(
        (
            AreaSnapshot("kitchen", "Kitchen", None, frozenset()),
            AreaSnapshot("other", "Other", None, frozenset()),
        ),
        (),
        (),
        (),
        (EntitySnapshot("light.other", "light", None, None, None, None, "kitchen"),),
        (),
        (),
    )
    suggestions = object_websocket.compute_configuration_suggestions(generation, snapshot)
    assert (
        next(item for item in suggestions if item.key.source == "actuator_entity").as_dict()[
            "room_id"
        ]
        == "living"
    )
    assert all(item.object_kind != "room" for item in suggestions)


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
            edit for edit in make_change_set()["edits"] if edit["object_kind"] in ("room", "sensor")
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
    listed_room = admin.results[0][1]["objects"][0]
    fetched_room = admin.results[1][1]["object"]
    assert "derivation_key" not in listed_room
    assert fetched_room["derivation_key"] == {"source": "ha_area", "source_id": "living"}
    assert admin.results[2][1]["composed_generation_id"] == generation_id
    assert admin.results[2][1]["object"]["object_id"] == "motion"
    assert "derivation_key" not in admin.results[2][1]["object"]
    sensor_definition = admin.results[2][1]["object"]["definition"]
    assert sensor_definition["fact_type"] == "occupancy.evidence.motion.motion"
    json.dumps(sensor_definition)


@pytest.mark.spec("CA4-203/S12")
def test_generated_fusion_query_exposes_stability_edit_pointer(monkeypatch):
    from tests.v3.support.successor_builders import successor_base

    active, _ = successor_base()
    commands, hass = _commands(monkeypatch, active_composition=active)
    admin = _Connection()
    commands["heima/v3/objects/get"](
        hass,
        admin,
        {"id": 40, "object_kind": "fusion_rule", "object_id": "room_occupancy.living"},
    )
    commands["heima/v3/objects/list"](hass, admin, {"id": 41, "object_kind": "sensor"})
    assert admin.results[0][1]["object"]["editable_fields"] == ["/stability"]
    assert all(item["editable_fields"] is None for item in admin.results[1][1]["objects"])


@pytest.mark.spec("CA4-231/S1")
@pytest.mark.spec("CA4-244/S10")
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
        records=(
            layer2_record_with_objects(
                (
                    (
                        "fusion_rule",
                        "physical_living",
                        encode_layer2_definition("fusion_rule", fusion),
                    ),
                    ("person", "ha-person", encode_layer2_definition("person", person)),
                )
            ),
        ),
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
    assert descriptors[0]["single_member_timing_paths"] == ["room_vacancy_return_delay"]
    assert descriptors[0]["legal_action_intents"] == ["light_state"]
    assert descriptors[0]["member_channel_pairs"] == {
        "light_state": [
            {"channel_kind": "light", "actuation_adapter_id": "ha_light_v1"},
            {"channel_kind": "light", "actuation_adapter_id": "ha_switch_v1"},
        ]
    }
    json.dumps(descriptors)
    descriptors[0]["permitted_direct_envelope"]["axes"].append("tampered")
    commands["heima/v3/reactions/descriptors"](hass, admin, {"id": 34})
    assert admin.results[3][1]["descriptors"][0]["permitted_direct_envelope"]["axes"] == []
    user = _Connection(admin=False)
    commands["heima/v3/reactions/descriptors"](hass, user, {"id": 33})
    assert user.errors[0][:2] == (33, "unauthorized")
