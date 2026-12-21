"""Room edit validation reuses the real Layer-2 Room stager and HA area snapshot."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import (
    change_set_snapshot,
    change_set_websocket,
)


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
    Required = staticmethod(lambda key: key)

    def __init__(self):
        self.handler = None

    def websocket_command(self, schema):
        assert schema["type"] == "heima/v3/change_set/validate_edit"
        assert schema["change_set"] is dict
        return lambda handler: handler

    def async_response(self, handler):
        return handler

    def require_admin(self, handler):
        async def guarded(hass, connection, message):
            if not connection.user.is_admin:
                connection.send_error(message["id"], "unauthorized", "Admin required")
                return
            await handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.handler = handler


def _registered(monkeypatch, *, stored=None, areas=None):
    api = _WebsocketAPI()
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas=areas or {}))

    def imported(name):
        if name == "homeassistant.components.websocket_api":
            return api
        if name == "voluptuous":
            return api
        assert name == "homeassistant.helpers.area_registry"
        return area_registry

    monkeypatch.setattr(change_set_websocket, "import_module", imported)
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    original_decode = change_set_websocket.decode_change_set

    def decode_with_stored_room(change_set, **kwargs):
        from custom_components.heima.v3.runtime.room_staging import Room
        from tests.v3.support.room_builders import room_inputs

        decoded = original_decode(change_set, **kwargs)
        inventory, answers = room_inputs((Room("living", "living", "Living", 0),))
        return replace(
            decoded,
            definitions=replace(
                decoded.definitions, inventory_snapshot=inventory, derivation_answers=answers
            ),
        )

    monkeypatch.setattr(change_set_websocket, "decode_change_set", decode_with_stored_room)
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    change_set_websocket.register_validate_edit_websocket(
        hass, SimpleNamespace(stored_composition=stored, active_composition=None)
    )
    return api.handler, hass


def _room_edit(**changes):
    payload = {
        "room_id": "living",
        "ha_area_id": None,
        "display_name": "Living",
        "floor": 0,
        "enclosure": "interior",
    }
    payload.update(changes)
    return {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "living",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def _request(message_id, edit, *, edits=None):
    return {
        "id": message_id,
        "edit": edit,
        "change_set": {
            "base_composed_generation_id": None,
            "edits": [edit] if edits is None else edits,
        },
    }


@pytest.mark.spec("CA4-245/S39")
@pytest.mark.asyncio
@pytest.mark.parametrize("power,required", [(True, True), (False, False)])
async def test_reaction_validation_exposes_member_guard_capabilities(monkeypatch, power, required):
    from tests.v3.support.first_start_builders import routine_change_set, sample_states

    handler, hass = _registered(monkeypatch)
    hass.states = sample_states()
    edits = routine_change_set(power=power)["edits"]
    reaction = next(edit for edit in edits if edit["object_kind"] == "reaction")
    connection = _Connection()
    await handler(hass, connection, _request(20, reaction, edits=edits))
    result = connection.results[0][1]
    assert result["errors"] == []
    assert result["permitted_guard_capabilities"] == [
        {"capability_id": "ambient_dark", "version": "1"},
        {"capability_id": "occupancy", "version": "1"},
        {"capability_id": "opening_security", "version": "1"},
        {"capability_id": "precipitation", "version": "1"},
        {"capability_id": "quiet_hours.v1", "version": "1"},
        {"capability_id": "wind", "version": "1"},
    ]
    assert result["required_guard_capabilities"] == (
        [
            {
                "capability": {"capability_id": "occupancy", "version": "1"},
                "default_binding": {
                    "capability": {"capability_id": "occupancy", "version": "1"},
                    "canonical_binding": {
                        "fact_type": "occupancy",
                        "where": {
                            "scope": "casa",
                            "room_id": None,
                            "zone_id": None,
                            "room_ids": None,
                        },
                    },
                },
            }
        ]
        if required
        else []
    )


@pytest.mark.spec("CA4-245/S39")
@pytest.mark.asyncio
async def test_reaction_guard_capabilities_survive_profile_error_but_not_member_error(monkeypatch):
    from tests.v3.support.first_start_builders import routine_change_set, sample_states

    handler, hass = _registered(monkeypatch)
    hass.states = sample_states()
    edits = routine_change_set(power=True)["edits"]
    reaction = next(edit for edit in edits if edit["object_kind"] == "reaction")
    profile = next(edit for edit in edits if edit["object_kind"] == "guard_profile")
    profile["payload"]["bindings"] = []
    connection = _Connection()
    await handler(hass, connection, _request(21, reaction, edits=edits))
    result = connection.results[-1][1]
    assert (
        result["errors"][0]["field_path"] == "/canonical_descriptor_configuration/guard_profile_id"
    )
    assert result["required_guard_capabilities"][0]["capability"]["capability_id"] == "occupancy"
    assert len(result["permitted_guard_capabilities"]) == 6
    reaction["payload"]["canonical_descriptor_configuration"]["bundle"][0]["actuator_id"] = (
        "missing"
    )
    await handler(hass, connection, _request(22, reaction, edits=edits))
    result = connection.results[-1][1]
    assert result["errors"][0]["field_path"].startswith(
        "/canonical_descriptor_configuration/bundle/0"
    )
    assert "required_guard_capabilities" not in result
    assert "permitted_guard_capabilities" not in result


@pytest.mark.spec("CA4-245/S39")
@pytest.mark.asyncio
async def test_reaction_guard_capabilities_survive_null_trigger(monkeypatch):
    from tests.v3.support.first_start_builders import routine_change_set, sample_states

    handler, hass = _registered(monkeypatch)
    hass.states = sample_states()
    edits = routine_change_set(power=True)["edits"]
    reaction = next(edit for edit in edits if edit["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"]["trigger"] = None
    connection = _Connection()
    await handler(hass, connection, _request(23, reaction, edits=edits))
    result = connection.results[-1][1]
    assert result["errors"][0]["field_path"] == "/canonical_descriptor_configuration/trigger"
    assert result["required_guard_capabilities"][0]["capability"]["capability_id"] == "occupancy"
    assert len(result["permitted_guard_capabilities"]) == 6


@pytest.mark.spec("CA4-245/S39")
@pytest.mark.asyncio
async def test_reaction_guard_capabilities_survive_id_error(monkeypatch):
    from tests.v3.support.first_start_builders import routine_change_set, sample_states

    handler, hass = _registered(monkeypatch)
    hass.states = sample_states()
    edits = routine_change_set(power=True)["edits"]
    reaction = next(edit for edit in edits if edit["object_kind"] == "reaction")
    reaction["payload"]["reaction_id"] = "different"
    connection = _Connection()
    await handler(hass, connection, _request(24, reaction, edits=edits))
    result = connection.results[-1][1]
    assert result["errors"][0]["field_path"] == "/reaction_id"
    assert result["required_guard_capabilities"][0]["capability"]["capability_id"] == "occupancy"
    assert len(result["permitted_guard_capabilities"]) == 6


@pytest.mark.spec("CA4-245/S41")
@pytest.mark.asyncio
@pytest.mark.parametrize("needed", [None, "actuator"])
async def test_reaction_guard_capabilities_after_earlier_failing_edit(monkeypatch, needed):
    from copy import deepcopy

    from tests.v3.support.first_start_builders import routine_change_set, sample_states

    handler, hass = _registered(monkeypatch)
    hass.states = sample_states()
    edits = routine_change_set(power=True)["edits"]
    reaction = next(edit for edit in edits if edit["object_kind"] == "reaction")
    if needed == "actuator":
        failing = next(edit for edit in edits if edit["object_kind"] == "actuator")
        failing["payload"]["hold_duration"] = True
    else:
        failing = deepcopy(next(edit for edit in edits if edit["object_kind"] == "actuator"))
        failing["object_id"] = "spare"
        failing["payload"]["actuator_id"] = "spare"
        edits.append(failing)
        failing["payload"]["hold_duration"] = True

    connection = _Connection()
    await handler(hass, connection, _request(25, reaction, edits=edits))
    result = connection.results[-1][1]
    assert result["errors"] == [
        {
            "owner_layer": failing["owner_layer"],
            "object_kind": failing["object_kind"],
            "object_id": failing["object_id"],
            "field_path": "/hold_duration",
            "code": "invalid_type",
            "params": {},
        }
    ]
    if needed:
        assert "required_guard_capabilities" not in result
        assert "permitted_guard_capabilities" not in result
    else:
        assert result["required_guard_capabilities"][0]["capability"] == {
            "capability_id": "occupancy",
            "version": "1",
        }
        assert len(result["permitted_guard_capabilities"]) == 6


@pytest.mark.asyncio
async def test_room_add_conflicts_even_with_a_live_ha_area(monkeypatch):
    handler, hass = _registered(monkeypatch, areas={"area-living": SimpleNamespace(name="Living")})
    connection = _Connection()
    await handler(
        hass,
        connection,
        _request(1, _room_edit(ha_area_id="area-living", display_name=None)),
    )
    assert connection.results[0][1]["errors"][0]["code"] == "conflict"
    assert connection.results[0][1]["errors"][0]["field_path"] == "/object_kind"
    await handler(hass, connection, _request(2, _room_edit(ha_area_id="missing")))
    assert connection.results[1][1]["errors"][0]["code"] == "conflict"


@pytest.mark.asyncio
async def test_invalid_room_shape_and_non_admin_reject_before_staging(monkeypatch):
    handler, hass = _registered(monkeypatch)
    admin = _Connection()
    await handler(hass, admin, _request(3, _room_edit(floor=True)))
    assert admin.results[0][1]["errors"][0]["code"] == "conflict"
    assert admin.results[0][1]["errors"][0]["field_path"] == "/object_kind"
    user = _Connection(admin=False)
    await handler(hass, user, _request(4, _room_edit()))
    assert user.errors[0][:2] == (4, "unauthorized")
    assert user.results == []


@pytest.mark.asyncio
async def test_stored_manifest_cannot_be_validated_before_restage(monkeypatch):
    handler, hass = _registered(monkeypatch, stored=object())
    admin = _Connection()
    await handler(hass, admin, _request(5, _room_edit()))
    assert admin.errors[0][:2] == (5, "not_ready")


@pytest.mark.asyncio
async def test_sensor_edit_uses_stored_room_and_room_add_conflicts(monkeypatch):
    handler, hass = _registered(monkeypatch)
    room = _room_edit()
    sensor = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "motion",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "sensor_id": "motion",
            "binding": {
                "kind": "state_read_binding",
                "entity_id": "binary_sensor.motion",
                "source": "state",
            },
            "where": {
                "scope": "room",
                "room_id": "living",
                "zone_id": None,
                "room_ids": None,
            },
            "fact_type": "occupancy.evidence.motion.motion",
            "interpretation": {
                "kind": "mapping_interpretation",
                "mapping": {"on": True, "off": False},
                "default": False,
            },
            "device_id": None,
            "related_opening_id": None,
            "unit": None,
            "unit_contract": None,
            "max_source_age": None,
            "numeric_bounds": None,
            "expected_device_class": None,
            "expected_state_class": None,
            "reliability": 1.0,
            "physical_evidence_admission": "immediate",
            "physical_evidence_vacancy": "required",
            "correlation_group": "pir-living",
            "recovery_observation": "observed",
            "display_name": None,
        },
    }
    connection = _Connection()
    await handler(hass, connection, _request(6, sensor, edits=[room, sensor]))
    assert connection.results[0][1]["errors"][0]["code"] == "conflict"
    await handler(hass, connection, _request(7, sensor, edits=[sensor]))
    assert connection.results[1] == (7, {"errors": []})


@pytest.mark.asyncio
async def test_hysteresis_compiler_rejection_is_a_typed_edit_error(monkeypatch):
    from tests.v3.runtime.test_ambient_dark_guard import _dark_change_set, _lux_states

    handler, hass = _registered(monkeypatch)
    hass.states = _lux_states()
    request = _dark_change_set()
    fusion = next(edit for edit in request["edits"] if edit["object_id"] == "living_dark")
    fusion["payload"]["strategy"]["configuration"]["exit_threshold"] = "4"
    connection = _Connection()
    await handler(hass, connection, _request(13, fusion, edits=request["edits"]))
    assert connection.errors == []
    assert connection.results == [
        (
            13,
            {
                "errors": [
                    {
                        "owner_layer": "layer2",
                        "object_kind": "fusion_rule",
                        "object_id": "living_dark",
                        "field_path": "/strategy/configuration",
                        "code": "invalid_value",
                        "params": {},
                    }
                ]
            },
        )
    ]


@pytest.mark.asyncio
async def test_unbound_typed_failure_is_invalid_format(monkeypatch):
    from custom_components.heima.v3.runtime.staging_error import StagingFailure

    handler, hass = _registered(monkeypatch)

    def fail(_request, **_kwargs):
        raise StagingFailure("invalid_value", None, "candidate failure")

    monkeypatch.setattr(change_set_websocket, "decode_change_set", fail)
    connection = _Connection()
    await handler(hass, connection, _request(12, _room_edit()))
    assert connection.errors[0][:2] == (12, "invalid_format")
    assert connection.results == []


@pytest.mark.asyncio
async def test_validate_edit_on_a_stale_base_answers_conflict(monkeypatch):
    from custom_components.heima.v3.runtime.staging_error import StaleChangeSetBase

    api = _WebsocketAPI()
    monkeypatch.setattr(change_set_websocket, "import_module", lambda _name: api)

    def stale(_change_set, _active, *, target_edit, consent_authority_person_ids):
        assert consent_authority_person_ids == ("p",)
        raise StaleChangeSetBase()

    async def authority_ids():
        return ("p",)

    monkeypatch.setattr(change_set_websocket, "decode_successor_change_set", stale)
    change_set_websocket.register_validate_edit_websocket(
        SimpleNamespace(),
        SimpleNamespace(
            stored_composition=object(),
            active_composition=object(),
            consent_authority_person_ids=authority_ids,
        ),
    )
    connection = _Connection()
    await api.handler(SimpleNamespace(), connection, _request(9, _room_edit()))
    assert [error[:2] for error in connection.errors] == [(9, "conflict")]
    assert connection.results == []
