"""Registered HA Actuator reads remain unknown-origin channel observations."""

from dataclasses import dataclass

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.actuator_reader import (
    CoreObservedFacet,
    HAActuatorChannelReader,
    extract_light_state_v1,
)
from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    VerifiedObservationOrigin,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.actuator_observation_cycle import (
    BARRIER,
    EDGE_WHEN,
    EVENT_STREAM,
    ROOM,
)
from tests.v3.support.actuator_observation_cycle import (
    setup as _setup,
)
from tests.v3.support.room_builders import stage_test_rooms

_UNKNOWN = VerifiedObservationOrigin("unknown", "none")


@dataclass
class _State:
    state: str
    attributes: dict[str, object]


class _States:
    def __init__(self) -> None:
        self.current: _State | None = _State("off", {})
        self.reads: list[str] = []

    def get(self, entity_id: str) -> _State | None:
        self.reads.append(entity_id)
        return self.current


def _inventory():
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    return stage_actuators(
        (
            ActuatorDefinition(
                "lamp",
                "light.lamp",
                ROOM,
                channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
            ),
        ),
        rooms=rooms,
        zones=zones,
        topology=stage_topology((), rooms=rooms),
        ha_entity_names={"light.lamp": "Lamp"},
        core_bindings=(
            CoreChannelBinding(
                "light", "light_state_v1", "ha_light_v1", frozenset({"light"}), True
            ),
        ),
    )


def _reader(tmp_path, *, facets=(CoreObservedFacet("power", 5),), extract=None, **changes):
    owner, _, queue, host, runner, lease, states, events, claim, _ = _setup(
        tmp_path / "actuator.sqlite3"
    )
    ha = _States()
    ingress = ActuatorObservationCycleIngress(
        ActuatorObservationEdgeNormalizer(), owner, owner._coordinator, lease
    )
    reader = HAActuatorChannelReader(
        changes.get("inventory", _inventory()),
        changes.get("actuator_id", "lamp"),
        changes.get("controlled_channel", "on_off"),
        contract_id=changes.get("contract_id", "light_state_v1"),
        adapter_id=changes.get("adapter_id", "ha_light_v1"),
        facets=facets,
        extract=extract or (lambda state: {"power": state.state == "on"}),
        states=ha,
        ingress=ingress,
        classify_origin=changes.get(
            "classify_origin", lambda _state, _observation: (_UNKNOWN, None)
        ),
    )
    return reader, ha, host, runner, lease, states, events, claim, queue


def _stage_invalid_reader(*, facets=(CoreObservedFacet("power", 5),), **changes):
    return HAActuatorChannelReader(
        _inventory(),
        changes.get("actuator_id", "lamp"),
        changes.get("controlled_channel", "on_off"),
        contract_id=changes.get("contract_id", "light_state_v1"),
        adapter_id=changes.get("adapter_id", "ha_light_v1"),
        facets=facets,
        extract=lambda state: {"power": state.state == "on"},
        states=_States(),
        ingress=None,  # type: ignore[arg-type]  # earlier staging rejection is under test
        classify_origin=lambda _state, _observation: (_UNKNOWN, None),
    )


@pytest.mark.asyncio
async def test_registered_ha_read_forwards_baseline_change_and_unavailability(tmp_path):
    reader, ha, host, runner, lease, states, events, claim, queue = _reader(tmp_path)
    try:
        baseline = reader.read(EDGE_WHEN)
        assert baseline is not None and baseline.fact.when == BARRIER
        assert ha.reads == ["light.lamp"]
        assert reader.read(EDGE_WHEN) is None
        ha.current = _State("on", {"irrelevant": object()})
        changed = reader.read(EDGE_WHEN)
        assert changed is not None and changed.fact.when == BARRIER
        assert changed.fact.value["origin"] == "unknown"
        assert changed.fact.value["changed_facets"] == ("power",)
        assert changed.fact.value["control_edge_id"] is None
        assert events.records(EVENT_STREAM) == ()
        ha.current = _State("unavailable", {})
        unavailable = reader.read(EDGE_WHEN)
        assert unavailable is not None and not unavailable.fact.how.available
        ha.current = _State("on", {})
        recovered = reader.read(EDGE_WHEN)
        assert recovered is not None and recovered.fact.value["origin"] == "initial"
        assert len(states.records(state_identity_key(claim.fact_type, ROOM))) == 4
        assert len(queue.pending_orders) == 4
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("proof", "actor_type", "user_actor"),
    [
        ("approved_physical_control", "physical", None),
        ("direct_authenticated_command", "user", UserActor("resident", False)),
    ],
)
async def test_ha_reader_forwards_verified_manual_edge_to_ordered_event(
    tmp_path, proof, actor_type, user_actor
):
    reader, ha, host, runner, lease, _, events, _, queue = _reader(
        tmp_path,
        classify_origin=lambda _state, _observation: (
            VerifiedObservationOrigin("manual", proof),
            user_actor,
        ),
    )
    try:
        assert reader.read(EDGE_WHEN) is not None  # first observation is only a baseline
        assert events.records(EVENT_STREAM) == ()
        ha.current = _State("on", {})
        changed = reader.read(EDGE_WHEN)
        assert changed is not None
        (manual,) = events.records(EVENT_STREAM)
        assert manual.fact.value["control_edge_id"] == changed.fact.value["control_edge_id"]
        assert manual.fact.how.source.actor_type == actor_type
        assert len(queue.pending_orders) == 3
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
async def test_core_light_unknown_breaks_observation_and_other_state_rejects(tmp_path):
    reader, ha, host, runner, lease, _, _, _, _ = _reader(tmp_path, extract=extract_light_state_v1)
    try:
        assert reader.read(EDGE_WHEN) is not None
        ha.current = _State("unknown", {})
        broken = reader.read(EDGE_WHEN)
        assert broken is not None and not broken.fact.how.available
        ha.current = _State("on", {})
        resumed = reader.read(EDGE_WHEN)
        assert resumed is not None and resumed.fact.value["origin"] == "initial"
        ha.current = _State("standby", {})
        with pytest.raises(ValueError, match="outside light_state_v1"):
            reader.read(EDGE_WHEN)
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.spec("CA4-197/S13")
@pytest.mark.asyncio
async def test_switch_unavailable_breaks_observation_in_shared_light_state_reader(tmp_path):
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    inventory = stage_actuators(
        (
            ActuatorDefinition(
                "lamp",
                "switch.lamp",
                ROOM,
                channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_switch_v1"),),
            ),
        ),
        rooms=rooms,
        zones=stage_zones((), (), rooms=rooms),
        topology=stage_topology((), rooms=rooms),
        ha_entity_names={"switch.lamp": "Lamp"},
        core_bindings=(
            CoreChannelBinding(
                "light", "light_state_v1", "ha_switch_v1", frozenset({"switch"}), True
            ),
        ),
    )
    reader, ha, host, runner, lease, _, _, _, _ = _reader(
        tmp_path,
        extract=extract_light_state_v1,
        inventory=inventory,
        adapter_id="ha_switch_v1",
    )
    try:
        assert reader.read(EDGE_WHEN) is not None
        ha.current = _State("unavailable", {})
        broken = reader.read(EDGE_WHEN)
        assert broken is not None and not broken.fact.how.available
        assert broken.fact.value is None
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw", "extract"),
    [
        (_State("on", {}), lambda _: {}),
        (_State("on", {}), lambda _: {"power": "too long"}),
        (_State("on", {}), lambda _: {"power": [1]}),
        (_State("on", {}), lambda _: {"power": True, "extra": False}),
        (_State(1, {}), lambda _: {"power": True}),
    ],
)
async def test_bad_ha_or_core_result_blocks_reader(tmp_path, raw, extract):
    reader, ha, host, runner, lease, _, _, _, _ = _reader(tmp_path, extract=extract)
    ha.current = raw
    try:
        with pytest.raises((TypeError, ValueError)):
            reader.read(EDGE_WHEN)
        with pytest.raises(RuntimeError, match="blocked"):
            reader.read(EDGE_WHEN)
        assert ha.reads == ["light.lamp"]
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.parametrize(
    "changes",
    [
        {"actuator_id": "unknown"},
        {"controlled_channel": "unknown"},
        {"contract_id": "unknown"},
        {"adapter_id": "unknown"},
    ],
)
def test_wrong_staged_channel_binding_rejects_before_ha_read(changes):
    with pytest.raises(ValueError):
        _stage_invalid_reader(**changes)


@pytest.mark.parametrize(
    "facets",
    [
        (),
        (CoreObservedFacet("power", 5), CoreObservedFacet("power", 5)),
        (CoreObservedFacet("power", 8192),),
    ],
)
def test_unbounded_or_duplicate_facet_contract_rejected(facets):
    with pytest.raises(ValueError):
        _stage_invalid_reader(facets=facets)


@pytest.mark.parametrize("key", ["Power", "bad-key", "", "a" * 65])
def test_invalid_facet_key_rejected(key):
    with pytest.raises(ValueError):
        CoreObservedFacet(key, 5)


@pytest.mark.asyncio
async def test_maximal_channel_projection_boundary(tmp_path):
    # For this staged identity and one facet, 3974 canonical bytes make an
    # 8192-byte maximal projection; 3975 exceed the payload limit.
    reader, _, host, runner, lease, _, _, _, _ = _reader(
        tmp_path, facets=(CoreObservedFacet("power", 3974),)
    )
    try:
        assert reader.read(EDGE_WHEN) is not None
    finally:
        runner.abort(lease)
        await host.aclose()
    with pytest.raises(ValueError, match="8 KiB"):
        _stage_invalid_reader(facets=(CoreObservedFacet("power", 3975),))


@pytest.mark.asyncio
@settings(max_examples=10, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.lists(st.booleans(), min_size=1, max_size=7))
async def test_unknown_ha_reports_emit_only_physical_changes(tmp_path, reports):
    reader, ha, host, runner, lease, states, events, claim, _ = _reader(tmp_path)
    try:
        for value in reports:
            ha.current = _State("on" if value else "off", {})
            reader.read(EDGE_WHEN)
        changes = sum(left != right for left, right in zip(reports, reports[1:]))
        assert len(states.records(state_identity_key(claim.fact_type, ROOM))) == 1 + changes
        assert events.records(EVENT_STREAM) == ()
    finally:
        runner.abort(lease)
        await host.aclose()
