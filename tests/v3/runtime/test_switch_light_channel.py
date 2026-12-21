"""CA4-197a: a declared switch light follows the core light path."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.light_apply_service import HALightApplyService
from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_staging import (
    INITIAL_CORE_CHANNEL_BINDINGS,
    ActuatorChannel,
    ActuatorDefinition,
    stage_actuators,
)
from custom_components.heima.v3.runtime.light_state_translation import (
    light_delay_permission,
    light_safe_direction,
    translate_light_state,
)
from custom_components.heima.v3.runtime.manual_origin_classifier import (
    CallFact,
    EdgeContext,
    classify_manual_origin,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms


@given(st.sampled_from(("ha_light_v1", "ha_switch_v1")), st.booleans())
def test_registered_light_state_entries_preserve_power_and_service(adapter, power):
    translated = translate_light_state("light_state", "light", adapter, power)
    domain = {"ha_light_v1": "light", "ha_switch_v1": "switch"}[adapter]
    assert translated.values == translated.expected_channel_state == {"power": power}
    assert translated.service == f"{domain}.turn_{'on' if power else 'off'}"
    assert light_safe_direction(translated) is (not power)


@pytest.mark.parametrize(
    ("intent", "kind", "adapter"),
    [
        ("other", "light", "ha_switch_v1"),
        ("light_state", "other", "ha_switch_v1"),
        ("light_state", "light", "other"),
        ("other", "other", "ha_switch_v1"),
    ],
)
def test_only_registered_switch_translation_triple_is_accepted(intent, kind, adapter):
    with pytest.raises(StagingFailure, match="No core translation"):
        translate_light_state(intent, kind, adapter, False)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("target_contract_id", "other"),
        ("targeted_facets", ("power", "brightness")),
        ("values", {"power": True}),
        ("expected_channel_state", {"power": True}),
        ("service", "light.turn_off"),
        ("actuation_adapter_id", "other"),
    ],
)
def test_switch_delay_rejects_each_target_contract_mismatch(field, value):
    valid = translate_light_state("light_state", "light", "ha_switch_v1", False)
    changed = replace(valid, **{field: value})
    with pytest.raises(StagingFailure) as caught:
        light_delay_permission(
            changed, timing_path_id="room_vacancy_return_delay", maximum_seconds=60
        )
    assert caught.value.code == "unsupported"


@pytest.mark.parametrize(
    ("seconds", "accepted"),
    [(0, False), (0.5, True), (3600, True), (3600.001, False)],
)
def test_switch_delay_respects_shared_positive_sixty_minute_bound(seconds, accepted):
    target = translate_light_state("light_state", "light", "ha_switch_v1", False)
    if accepted:
        assert (
            light_delay_permission(
                target, timing_path_id="room_vacancy_return_delay", maximum_seconds=seconds
            )
            == "light_state.power_off.room_vacancy_return_delay.switch.v1"
        )
    else:
        with pytest.raises(StagingFailure) as caught:
            light_delay_permission(
                target, timing_path_id="room_vacancy_return_delay", maximum_seconds=seconds
            )
        assert caught.value.code == "out_of_range"


@pytest.mark.parametrize(
    ("entity_id", "adapter_id"),
    [("light.lamp", "ha_switch_v1"), ("switch.lamp", "ha_light_v1")],
)
def test_crossed_domain_and_adapter_rejects_at_channel_path(entity_id, adapter_id):
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    actuator = ActuatorDefinition(
        "lamp",
        entity_id,
        Location("room", room_id="living"),
        channels=(ActuatorChannel("on_off", "light", "light_state_v1", adapter_id),),
    )
    with pytest.raises(StagingFailure) as caught:
        stage_actuators(
            (actuator,),
            rooms=rooms,
            zones=stage_zones((), (), rooms=rooms),
            topology=stage_topology((), rooms=rooms),
            ha_entity_names={entity_id: "Lamp"},
            core_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
        )
    assert (caught.value.code, caught.value.field_path) == ("unknown_reference", "/channels/0")


def test_switch_without_light_channel_stages_as_inventory_only():
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    actuator = ActuatorDefinition("plug", "switch.plug", Location("room", room_id="living"))
    candidate = stage_actuators(
        (actuator,),
        rooms=rooms,
        zones=stage_zones((), (), rooms=rooms),
        topology=stage_topology((), rooms=rooms),
        ha_entity_names={"switch.plug": "Plug"},
        core_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
    )
    assert candidate.by_id["plug"].channels == ()
    assert candidate.recovery_channels == ()


def test_user_switch_turn_off_is_manual():
    call = CallFact(
        1,
        "user",
        100.0,
        "switch",
        "turn_off",
        frozenset({"switch.lamp"}),
        False,
        True,
        "user",
        UserActor("resident", False),
        {"switch.lamp": "off"},
    )
    result = classify_manual_origin(
        heima=False,
        ingress_enabled=True,
        entity_id="switch.lamp",
        new_power="off",
        edge_at=101.0,
        context=EdgeContext(False, "no_user", None),
        pending=(call,),
    )
    assert result.origin.origin == "manual"


@pytest.mark.asyncio
@pytest.mark.parametrize(("power", "service"), [(True, "turn_on"), (False, "turn_off")])
async def test_apply_uses_translated_switch_service(power, service):
    class Services:
        def __init__(self):
            self.calls = []

        async def async_call(self, domain, action, data, **kwargs):
            self.calls.append((domain, action, data, kwargs))

    services = Services()
    step = SimpleNamespace(
        entity_id="switch.lamp",
        service=translate_light_state("light_state", "light", "ha_switch_v1", power).service,
    )
    assert await HALightApplyService(services, None).apply(step) == "unchecked"
    assert services.calls[0][:3] == ("switch", service, {"entity_id": "switch.lamp"})
