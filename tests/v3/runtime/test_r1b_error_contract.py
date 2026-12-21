"""Public error metadata for Actuator and core-channel staging."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime import actuator_staging as staging_module
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    StagedActuatorInventory,
    stage_actuators,
)
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms


def _failure(action, code, path, params=None, identity=None):
    with pytest.raises(StagingFailure) as caught:
        action()
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        code,
        path,
        params or {},
    )
    if identity is not None:
        assert (failure.owner_layer, failure.object_kind, failure.object_id) == identity


def _channel(**changes):
    return replace(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"), **changes)


def _actuator(**changes):
    return replace(
        ActuatorDefinition(
            "lamp",
            "light.lamp",
            Location("room", room_id="living"),
            channels=(_channel(),),
        ),
        **changes,
    )


def _binding(**changes):
    return replace(
        CoreChannelBinding("light", "light_state_v1", "ha_light_v1", frozenset({"light"}), True),
        **changes,
    )


def _corrupt(item, **changes):
    for key, value in changes.items():
        object.__setattr__(item, key, value)
    return item


def _stage(*actuators, bindings=None, names=None, mismatch=None):
    rooms = stage_test_rooms(
        (
            Room("living", "living", "Living", 0),
            Room("bed", "bed", "Bed", 0),
            Room("yard", "yard", "Yard", 0, "exterior"),
        ),
        ha_area_names={},
    )
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology(
        (
            Opening("window", "living", "window", "east"),
            Opening("passage", "living", "passage", None, "bed"),
        ),
        rooms=rooms,
    )
    if mismatch == "zones":
        zones = stage_zones((), (), rooms=stage_test_rooms((), ha_area_names={}))
    if mismatch == "topology":
        topology = stage_topology((), rooms=stage_test_rooms((), ha_area_names={}))
    return stage_actuators(
        tuple(actuators),
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={"light.lamp": "Lamp", "switch.plug": "Plug"} if names is None else names,
        core_bindings=(_binding(),) if bindings is None else bindings,
    )


@pytest.mark.parametrize(
    ("action", "code", "path"),
    [
        (lambda: _channel(controlled_channel=""), "required", "/controlled_channel"),
        (lambda: _channel(channel_kind=""), "required", "/channel_kind"),
        (
            lambda: _channel(observable_state_contract_id=""),
            "required",
            "/observable_state_contract_id",
        ),
        (
            lambda: _channel(actuation_adapter_id=""),
            "required",
            "/actuation_adapter_id",
        ),
        (
            lambda: _channel(controlled_channel="\ud800"),
            "invalid_value",
            "/controlled_channel",
        ),
        (lambda: _channel(hold_scope="other"), "invalid_value", "/hold_scope"),
        (lambda: _actuator(actuator_id=""), "required", "/actuator_id"),
        (lambda: _actuator(actuator_id="\ud800"), "invalid_value", "/actuator_id"),
        (lambda: _actuator(entity_id="invalid"), "invalid_value", "/entity_id"),
        (
            lambda: _actuator(where=_corrupt(Location("room", room_id="living"), room_id="")),
            "invalid_value",
            "/where",
        ),
        (lambda: _actuator(opening_id=""), "required", "/opening_id"),
        (lambda: _actuator(device_id=""), "required", "/device_id"),
        (lambda: _actuator(actuator_role=""), "required", "/actuator_role"),
        (lambda: _actuator(is_external=1), "invalid_type", "/is_external"),
        (lambda: _actuator(display_name=" "), "required", "/display_name"),
        (lambda: _actuator(display_name="x" * 65), "out_of_range", "/display_name"),
        (
            lambda: _actuator(channels=(_corrupt(_channel(), hold_scope="other"),)),
            "invalid_value",
            "/channels/0/hold_scope",
        ),
        (
            lambda: _actuator(channels=(_channel(), _corrupt(_channel(), channel_kind=""))),
            "required",
            "/channels/1/channel_kind",
        ),
        (
            lambda: _actuator(hold_duration=_corrupt(Window(90), seconds=0)),
            "invalid_value",
            "/hold_duration",
        ),
        (
            lambda: _actuator(power_recovery_policy="other"),
            "invalid_value",
            "/power_recovery_policy",
        ),
        (lambda: _binding(channel_kind=""), "required", None),
        (lambda: _binding(ha_domains=frozenset()), "required", None),
        (lambda: _binding(ha_domains=frozenset({"bad.domain"})), "invalid_value", None),
    ],
)
def test_definition_codes_paths_and_params(action, code, path):
    _failure(action, code, path, {"max": 64} if code == "out_of_range" else {})


@pytest.mark.parametrize(
    ("action", "code", "path", "params", "identity"),
    [
        (lambda: _stage(mismatch="zones"), "conflict", None, {}, None),
        (lambda: _stage(mismatch="topology"), "conflict", None, {}, None),
        (lambda: _stage(names=[]), "invalid_type", None, {}, None),
        (
            lambda: _stage(bindings=(_binding(), _binding())),
            "duplicate",
            None,
            {},
            None,
        ),
        (lambda: _stage(_actuator(), _actuator()), "duplicate", "/actuator_id", {}, "lamp"),
        (
            lambda: _stage(_actuator(), _actuator(actuator_id="plug")),
            "duplicate",
            "/entity_id",
            {},
            "plug",
        ),
        (
            lambda: _stage(_actuator(entity_id="light.missing")),
            "unknown_reference",
            "/entity_id",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(where=Location("room", room_id="missing"))),
            "unknown_reference",
            "/where/room_id",
            {"reference_kind": "room"},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(where=Location("zone", zone_id="missing"))),
            "unknown_reference",
            "/where/zone_id",
            {"reference_kind": "zone"},
            "lamp",
        ),
        (
            lambda: _stage(
                _actuator(where=Location("rooms", room_ids=frozenset({"living", "missing"})))
            ),
            "unknown_reference",
            "/where/room_ids",
            {"reference_kind": "room"},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(opening_id="missing")),
            "unknown_reference",
            "/opening_id",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(opening_id="passage")),
            "unknown_reference",
            "/opening_id",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(opening_id="window", where=Location("room", room_id="bed"))),
            "conflict",
            "/opening_id",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(is_external=True)),
            "invalid_value",
            "/is_external",
            {},
            "lamp",
        ),
        (
            lambda: _stage(
                _actuator(display_name="Lamp"),
                _actuator(
                    actuator_id="plug",
                    entity_id="switch.plug",
                    channels=(),
                    display_name=" lamp ",
                ),
            ),
            "duplicate",
            "/display_name",
            {},
            "plug",
        ),
        (
            lambda: _stage(_actuator(channels=(_channel(), _channel()))),
            "duplicate",
            "/channels/1/controlled_channel",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(), bindings=()),
            "unknown_reference",
            "/channels/0",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(entity_id="switch.plug", channels=(_channel(),))),
            "unknown_reference",
            "/channels/0",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_actuator(channels=(_channel(hold_scope="changed_facets"),))),
            "invalid_value",
            "/channels/0/hold_scope",
            {},
            "lamp",
        ),
        (
            lambda: _stage(
                _actuator(channels=(_channel(channel_kind="custom", hold_scope="changed_facets"),)),
                bindings=(_binding(channel_kind="custom", complete_changed_facets=False),),
            ),
            "invalid_value",
            "/channels/0/hold_scope",
            {},
            "lamp",
        ),
        (
            lambda: _stage(_corrupt(_actuator(), is_external=1)),
            "invalid_type",
            "/is_external",
            {},
            "lamp",
        ),
        (
            lambda: _stage(
                _corrupt(
                    _actuator(),
                    channels=(_channel(), _corrupt(_channel(), hold_scope="other")),
                )
            ),
            "invalid_value",
            "/channels/1/hold_scope",
            {},
            "lamp",
        ),
    ],
)
def test_staged_codes_paths_params_and_edit_identity(action, code, path, params, identity):
    expected = None if identity is None else ("layer2", "actuator", identity)
    _failure(action, code, path, params, expected)


def test_decode_binds_nested_channel_failure_to_edit():
    edit = {
        "owner_layer": "layer2",
        "object_kind": "actuator",
        "object_id": "lamp",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "actuator_id": "lamp",
            "entity_id": "light.lamp",
            "where": {
                "scope": "room",
                "room_id": "living",
                "zone_id": None,
                "room_ids": None,
            },
            "opening_id": None,
            "is_external": None,
            "display_name": None,
            "actuator_role": None,
            "channels": [
                {
                    "controlled_channel": "on_off",
                    "channel_kind": "light",
                    "observable_state_contract_id": "light_state_v1",
                    "actuation_adapter_id": "ha_light_v1",
                    "hold_scope": "other",
                }
            ],
            "device_id": None,
            "hold_duration": None,
            "power_recovery_policy": "never",
        },
    }
    _failure(
        lambda: decode_change_set({"base_composed_generation_id": None, "edits": [edit]}),
        "invalid_value",
        "/channels/0/hold_scope",
        identity=("layer2", "actuator", "lamp"),
    )


def test_inventory_requires_staging():
    with pytest.raises(TypeError):
        StagedActuatorInventory()


def test_exterior_room_admits_explicit_exterior_and_sets_weather_exposure():
    exterior = _actuator(where=Location("room", room_id="yard"), is_external=True)
    staged = _stage(exterior)
    assert staged.weather_exposed == {"lamp": True}


def test_exterior_room_is_weather_exposed_without_explicit_flag():
    staged = _stage(_actuator(where=Location("room", room_id="yard")))
    assert staged.weather_exposed == {"lamp": True}


def test_distinct_explicit_names_in_one_room_are_accepted():
    staged = _stage(
        _actuator(display_name="Lamp"),
        _actuator(
            actuator_id="plug",
            entity_id="switch.plug",
            channels=(),
            display_name="Plug",
        ),
    )
    assert set(staged.by_id) == {"lamp", "plug"}


def test_stage_checks_explicit_name_at_definition_and_name_key(monkeypatch):
    actuator = _actuator(display_name="Lamp")
    calls = []
    original = staging_module.presentation_name_key

    def checked(value, *, explicit, path="/display_name"):
        calls.append(explicit)
        return original(value, explicit=explicit, path=path)

    monkeypatch.setattr(staging_module, "presentation_name_key", checked)
    _stage(actuator)
    assert calls == [True, True]


def test_fingerprint_for_fixed_actuator_is_stable():
    assert _stage(_actuator()).semantic_fingerprints["lamp"] == (
        "0a00ab5ee4e966ab320f0179ebba86a6f0bfe29876d191d15dd2992f50708b18"
    )


def test_recovery_channels_are_sorted_by_actuator_then_channel():
    staged = _stage(
        _actuator(
            channels=(
                _channel(controlled_channel="z"),
                _channel(controlled_channel="a"),
            )
        ),
        _actuator(
            actuator_id="plug",
            entity_id="switch.plug",
            channels=(),
        ),
    )
    assert [(row.actuator_id, row.controlled_channel) for row in staged.recovery_channels] == [
        ("lamp", "a"),
        ("lamp", "z"),
    ]
    assert staged.actuators[0].actuator_id == "lamp"
