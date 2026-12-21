"""Active-cycle admission of exact bounded Actuator channel projections."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_channel_state_admission import (
    ChannelStateAdmission,
)
from custom_components.heima.v3.runtime.actuator_channel_state_claims import (
    actuator_channel_state_claims,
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
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.cycle_runner import Layer01CycleRunner
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.producer_staging import compose_fact_producers
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    prepare_state_producer_generation,
)
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

FLOOR = EvidenceInstant("2026-10-27T12:00:00.000000+00:00")
EDGE_WHEN = EvidenceInstant("2026-10-27T12:00:00.500000+00:00")
BARRIER = EvidenceInstant("2026-10-27T12:00:01.000000+00:00")


class _Source:
    def __init__(self):
        self.used = False

    def sample(self):
        if self.used:
            raise AssertionError("one cycle expected")
        self.used = True
        return ClockSample(BARRIER, 1_000_000_000)


class _Timer:
    def call_later(self, seconds, callback):
        raise AssertionError("no job expected")


def _inventory():
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    return stage_actuators(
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
        topology=stage_topology((), rooms=rooms),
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


def _setup(*, register=True):
    inventory = _inventory()
    (claim,) = actuator_channel_state_claims(inventory)
    manifest = ComposedGenerationManifest(
        "g",
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        FLOOR,
    )
    composition = compose_fact_producers(
        type_claims=(
            FactTypeClaim("actuator.channel_state.*", "layer0.channel_observation", "state"),
        ),
        state_claims=(claim,),
        room_ids=frozenset({"living"}),
        zone_ids=frozenset(),
    )
    source = FactSourceFingerprint("system", "lamp", "channel_observation", "heima", None, None)
    generation = prepare_state_producer_generation(
        manifest,
        composition,
        (FixedStateProducerRegistration(claim, source),) if register else (),
    )

    def reader():
        return generation

    states = StateAcceptanceCoordinator(reader, lambda _: None, last_cycle_when=FLOOR)
    clock = TimingClock(
        CycleClock(FLOOR), _Source(), AtJobScheduler(_Timer()), lambda _: None, lambda _: None
    )
    runner = Layer01CycleRunner(clock, states, PreviousCycleOwner(()), lambda _: None)
    admission = ChannelStateAdmission(inventory, generation, reader, states)
    return runner, admission, claim


def _observation(value="false"):
    return CanonicalChannelObservation("lamp", "on_off", (("power", value),), FLOOR)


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


def test_active_lease_admits_initial_edge_unavailable_with_exact_instants():
    runner, admission, claim = _setup()
    lease = runner.begin("cycle")
    initial = admission.initial(lease, _observation())
    assert initial is not None
    assert initial.fact.when == BARRIER
    assert initial.fact.fact_type == claim.fact_type
    assert initial.fact.how.source.source_id == "lamp"
    assert initial.fact.value["origin"] == "initial"
    # An ingress edge precedes the barrier; it must be admitted before the
    # barrier-time initial state in the same cycle.
    runner.abort(lease)


def test_physical_edge_preserves_earlier_instant_and_manual_join_id():
    runner, admission, claim = _setup()
    lease = runner.begin("cycle")
    physical = admission.changed(lease, _edge())
    assert physical is not None
    assert physical.fact.when == EDGE_WHEN
    assert physical.fact.value["control_edge_id"] == "edge-1"
    assert physical.fact.value["changed_facets"] == ("power",)
    assert physical.order.ordinal == 1
    initial = admission.initial(lease, _observation("true"))
    assert initial is not None and initial.fact.when == BARRIER
    assert initial.order.ordinal == 2
    assert admission.initial(lease, _observation("true")) is None
    unavailable = admission.unavailable(lease, "lamp", "on_off")
    assert unavailable is not None and unavailable.fact.how.available is False
    assert unavailable.fact.value is None
    assert unavailable.order.ordinal == 3
    runner.abort(lease)


def test_unregistered_edge_and_stale_lease_reject_before_order():
    runner, admission, _ = _setup()
    lease = runner.begin("cycle")
    with pytest.raises(ValueError, match="registered"):
        admission.changed(lease, replace(_edge(), actuator_id="other"))
    with pytest.raises(ValueError, match="instant"):
        admission.changed(lease, replace(_edge(), when=FLOOR))
    accepted = admission.changed(lease, _edge())
    assert accepted is not None and accepted.order.ordinal == 1
    runner.abort(lease)
    with pytest.raises(RuntimeError, match="No evaluation cycle"):
        admission.changed(lease, _edge())


def test_missing_fixed_registration_rejects_before_cycle():
    with pytest.raises(ValueError, match="not prepared"):
        _setup(register=False)


@settings(max_examples=20)
@given(st.sampled_from(("true", "false", "null", "0", "1")))
def test_property_facet_text_survives_bounded_round_trip(value):
    runner, admission, _ = _setup()
    lease = runner.begin("cycle")
    accepted = admission.initial(lease, _observation(value))
    assert accepted is not None
    assert accepted.fact.value["observed_facets"]["power"] == value
    assert accepted.fact.when == BARRIER
    runner.abort(lease)
