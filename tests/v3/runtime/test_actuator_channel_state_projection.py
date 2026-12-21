"""Bounded channel-state candidates preserve normalized edge times."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.payloads import PayloadErrorCode, PayloadValidationError
from custom_components.heima.v3.runtime.actuator_channel_state_projection import (
    ChannelStateProjector,
)
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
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
from tests.v3.support.room_builders import stage_test_rooms

NOW = EvidenceInstant("2026-10-27T12:00:00.000000+00:00")
EDGE_WHEN = EvidenceInstant("2026-10-27T12:00:00.500000+00:00")
BARRIER = EvidenceInstant("2026-10-27T12:00:01.000000+00:00")
EXPECTED_TYPE = (
    "actuator.channel_state.317be802d521e428c45cc93834d1ef801e855c7ca4edaf1e2404a262276d71de"
)


def _projector():
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    inventory = stage_actuators(
        (
            ActuatorDefinition(
                "lamp",
                "light.lamp",
                Location("room", room_id="living"),
                channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
            ),
        ),
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={"light.lamp": "Lamp"},
        core_bindings=(
            CoreChannelBinding(
                "light",
                "light_state_v1",
                "ha_light_v1",
                frozenset({"light"}),
                True,
            ),
        ),
    )
    return ChannelStateProjector(inventory)


def _observation(value: str):
    return CanonicalChannelObservation("lamp", "on_off", (("power", value),), NOW)


def _edge(origin="manual", proof="direct_authenticated_command"):
    return NormalizedActuatorObservationEdge(
        "lamp",
        "on_off",
        "edge-1",
        "epoch",
        1,
        (("power", "true"),),
        ("power",),
        EDGE_WHEN,
        origin,
        proof,
    )


def test_initial_edge_and_unavailable_candidates_have_exact_contract_and_times():
    projector = _projector()
    initial = projector.initial(_observation("false"), barrier_when=BARRIER)
    assert initial.claim.fact_type == EXPECTED_TYPE
    assert initial.claim.where == Location("room", room_id="living")
    assert initial.claim.owner_id == "layer0.channel_observation"
    assert initial.when == BARRIER
    assert initial.available is True
    assert initial.value is not None
    assert initial.value.value == {
        "actuator_id": "lamp",
        "controlled_channel": "on_off",
        "observable_state_contract_id": "light_state_v1",
        "observed_facets": {"power": "false"},
        "changed_facets": (),
        "control_edge_id": None,
        "origin": "initial",
    }
    changed = projector.changed(_edge())
    assert changed.claim == initial.claim
    assert changed.when == EDGE_WHEN
    assert changed.value is not None
    assert changed.value.value["changed_facets"] == ("power",)
    assert changed.value.value["control_edge_id"] == "edge-1"
    assert changed.value.value["origin"] == "manual"
    unavailable = projector.unavailable("lamp", "on_off", when=BARRIER)
    assert unavailable.claim == initial.claim
    assert unavailable.when == BARRIER
    assert unavailable.value is None and unavailable.available is False


@pytest.mark.parametrize(
    "origin,proof",
    [
        ("heima", "none"),
        ("external_automation", "automation_execution"),
        ("external_integration", "integration_link"),
        ("unknown", "none"),
    ],
)
def test_nonmanual_edges_are_visible_without_manual_join(origin, proof):
    candidate = _projector().changed(_edge(origin, proof))
    assert candidate.value is not None
    assert candidate.value.value["origin"] == origin
    assert candidate.value.value["control_edge_id"] is None


@pytest.mark.parametrize(
    "bad",
    [
        _edge(origin="manual", proof="none"),
        replace(_edge(), changed_facets=()),
        replace(_edge(), changed_facets=("power", "power")),
        replace(_edge(), changed_facets=("z", "a")),
        replace(_edge(), changed_facets=(1,)),
        replace(_edge(), edge_id=""),
        replace(_edge(), observed_facets=(("power", "not-json"),)),
        replace(_edge(), actuator_id="other"),
    ],
)
def test_invalid_or_unregistered_edge_is_rejected(bad):
    with pytest.raises((ValueError, TypeError)):
        _projector().changed(bad)


def test_oversize_projection_fails_at_layer1_bound():
    with pytest.raises(PayloadValidationError) as error:
        _projector().initial(_observation('"' + "a" * 8192 + '"'), barrier_when=BARRIER)
    assert error.value.code is PayloadErrorCode.SIZE


@settings(max_examples=20)
@given(st.lists(st.sampled_from(("false", "true", "null", "0", "1")), min_size=1, max_size=12))
def test_property_canonical_values_are_stable_and_retain_barrier_instant(values):
    projector = _projector()
    results = [projector.initial(_observation(value), barrier_when=BARRIER) for value in values]
    assert all(
        result.when == BARRIER and result.claim.fact_type == EXPECTED_TYPE for result in results
    )
    assert all(result.value is not None for result in results)
    assert all(
        left.value == right.value if a == b else left.value != right.value
        for a, b, left, right in zip(values, values[1:], results, results[1:], strict=False)
    )
