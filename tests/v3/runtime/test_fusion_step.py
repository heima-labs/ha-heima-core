"""A Fusion step reads fresh state and returns an uncommitted stability intent."""

from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.fusion_stability import FusionStabilityState
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.fusion_step import prepare_fusion_step
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    VariableRouteStateProducerRegistration,
    prepare_state_producer_generation,
)
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

WHERE = Location("casa")
WHEN = "2026-10-23T12:00:00.000000+00:00"


def _setup(*, stability=None, sensor_value=True):
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("motion", StateReadBinding("binary_sensor.motion")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        WHERE,
        "sensor.value",
    )
    sensors = stage_sensor_candidates(
        (sensor,), rooms=rooms, zones=zones, topology=stage_topology((), rooms=rooms)
    )
    rule = FusionRule(
        "fusion",
        (FactRef(sensor.fact_type, WHERE),),
        DirectStrategy(),
        "fusion.value",
        WHERE,
        stability,
    )
    candidate = stage_fusion_candidates((rule,), sensors=sensors, rooms=rooms, zones=zones)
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
        WHEN,
    )
    sensor_claim = next(
        claim for claim in candidate.producers.state_claims if claim.fact_type == "sensor.value"
    )
    fusion_claim = next(
        claim for claim in candidate.producers.state_claims if claim.fact_type == "fusion.value"
    )
    prepared = prepare_state_producer_generation(
        manifest,
        candidate.producers,
        (
            FixedStateProducerRegistration(
                sensor_claim,
                FactSourceFingerprint("sensor", "motion", None, "heima", "semantic", None),
            ),
        ),
        variable_registrations=(
            VariableRouteStateProducerRegistration(
                fusion_claim,
                FactSourceFingerprint("analyzer", "fusion", None, "heima", "semantic", None),
            ),
        ),
    )

    def read_active():
        return prepared

    fixed = prepared.bind(sensor_claim, read_active)
    variable = prepared.bind_variable(fusion_claim, read_active)
    states = StateAcceptanceCoordinator(read_active, lambda _diagnostics: None)
    cycle = states.begin_cycle(WHEN, "cycle")
    if sensor_value is not None:
        states.accept(cycle, fixed, value=sensor_value, confidence=0.8)
    producers = {
        (sensor_claim.fact_type, sensor_claim.where): fixed,
        (fusion_claim.fact_type, fusion_claim.where): variable,
    }
    return candidate, cycle, states, fixed, variable, producers


def _step(setup, runtime_state, *, now=0.0, callback_token=None):
    candidate, cycle, states, fixed, variable, producers = setup
    return prepare_fusion_step(
        "fusion",
        candidate=candidate,
        cycle=cycle,
        states=states,
        previous=PreviousCycleOwner(()).snapshot(),
        input_producers=producers,
        output_producer=variable,
        formulas=None,
        runtime_state=runtime_state,
        now_seconds=now,
        callback_token=callback_token,
    )


def test_direct_step_prepares_analyzer_fact_without_publishing_it():
    setup = _setup()
    step = _step(setup, FusionStabilityState("g"))
    assert step is not None
    assert step.candidate.built.fact.value is True
    assert step.stability.commit is step.candidate.built.fact
    assert step.stability.arm is None
    candidate, cycle, states, fixed, variable, producers = setup
    assert states.current(state_identity_key("fusion.value", WHERE)) is None


def test_absent_sensor_is_resolved_as_unavailable_without_publication():
    setup = _setup(sensor_value=None)
    step = _step(setup, FusionStabilityState("g"))
    assert step is not None
    assert step.candidate.built.fact.how.available is False
    assert step.stability.commit is step.candidate.built.fact


def test_committed_same_fingerprint_does_not_emit_another_transition():
    setup = _setup()
    candidate, cycle, states, fixed, variable, producers = setup
    first = _step(setup, FusionStabilityState("g"))
    assert first is not None
    fact = first.candidate.built.fact
    accepted = states.accept_variable(
        cycle,
        variable,
        value=fact.value,
        confidence=fact.how.confidence,
        route_fingerprint=fact.how.source.route_fingerprint,
    )
    assert accepted is not None
    second = _step(setup, first.stability.state)
    assert second is not None
    assert second.stability.commit is None


def test_due_callback_recomputes_latest_input_instead_of_captured_true():
    setup = _setup(stability=Window(5))
    candidate, cycle, states, fixed, variable, producers = setup
    first = _step(setup, FusionStabilityState("g"), now=0)
    assert first is not None and first.stability.arm is not None
    assert first.stability.commit is None
    token = first.stability.arm.token
    states.accept(cycle, fixed, value=None, confidence=None, available=False)
    due = _step(setup, first.stability.state, now=5, callback_token=token)
    assert due is not None
    assert due.candidate.built.fact.how.available is False
    assert due.stability.commit is due.candidate.built.fact
    assert due.stability.state.pending is None


def test_stale_callback_exits_before_reading_missing_producer():
    setup = _setup(stability=Window(5))
    candidate, cycle, states, fixed, variable, producers = setup
    producers.clear()
    assert _step(setup, FusionStabilityState("g"), callback_token=1) is None


@settings(max_examples=12)
@given(st.booleans())
def test_property_direct_step_preserves_available_boolean_input(value):
    step = _step(_setup(sensor_value=value), FusionStabilityState("g"))
    assert step is not None
    assert step.candidate.built.fact.value is value
    assert step.candidate.built.fact.how.confidence == 0.8
