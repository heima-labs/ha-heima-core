"""B1 staged Sensor reads enter the pinned Layer-0 state coordinator."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.sensor_admission import HASensorAdmission
from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    InactiveProducerGeneration,
    prepare_state_producer_generation,
)
from tests.v3.support.sensor_staging import mapped as _mapped

WHEN = EvidenceInstant("2026-10-23T12:00:00.000000+00:00")
REPORTED = datetime(2026, 10, 23, 12, 0, tzinfo=UTC)
CLAIM = StaticStateClaim("lab.window", Location("casa"), "layer2.registry")


@dataclass(frozen=True)
class State:
    state: str
    attributes: dict[str, object]
    last_reported: datetime


class States:
    def __init__(self):
        self.current = State("on", {}, REPORTED)
        self.reads = 0

    def get(self, entity_id):
        assert entity_id == "binary_sensor.window"
        self.reads += 1
        return self.current


def prepared(identifier="generation", source_id="window", source_kind="sensor", claim=CLAIM):
    manifest = ComposedGenerationManifest(
        identifier,
        None,
        tuple(
            LayerGenerationRef(layer, layer + "-id", layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )
    composed = compose_fact_producers(
        type_claims=(FactTypeClaim(claim.fact_type, claim.owner_id, "state"),),
        state_claims=(claim,),
        room_ids=frozenset(("r",)),
        zone_ids=frozenset(),
    )
    source = FactSourceFingerprint(source_kind, source_id, "window", "heima", "sensor-fp", None)
    return prepare_state_producer_generation(
        manifest, composed, (FixedStateProducerRegistration(claim, source),)
    )


def setup(*, source_id="window", source_kind="sensor", claim=CLAIM, forward=None, sensor=None):
    generation = prepared(source_id=source_id, source_kind=source_kind, claim=claim)
    active = {"generation": generation}
    payload_diagnostics = []
    coordinator = StateAcceptanceCoordinator(
        lambda: active["generation"], payload_diagnostics.extend
    )
    cycle = coordinator.begin_cycle(WHEN, "cycle-a")
    states = States()
    if sensor is None:
        sensor = SensorDefinition(
            _mapped("window", "binary_sensor.window"), Location("casa"), "lab.window"
        )
    forwarded = []
    diagnostics = []
    admission = HASensorAdmission(
        sensor,
        generation.bind(claim, lambda: active["generation"]),
        coordinator,
        HASensorReader(states),
        report_diagnostics=diagnostics.extend,
        forward_state=forward or forwarded.append,
    )
    return admission, coordinator, cycle, states, active, forwarded, diagnostics


def test_read_builds_pinned_fact_and_forwards_each_changed_transition():
    admission, coordinator, cycle, states, _, forwarded, diagnostics = setup()
    first = admission.accept(cycle)
    assert first is forwarded[0]
    assert first.fact.value is True and first.fact.how.available
    assert first.fact.how.confidence == 1.0
    assert first.fact.how.source.source_id == "window"
    assert first.fact.how.source.configuration_fingerprint == "sensor-fp"
    assert (first.order.cycle_id, first.order.ordinal) == (1, 1)
    assert admission.accept(cycle) is None
    states.current = State("off", {}, REPORTED)
    second = admission.accept(cycle)
    assert second is forwarded[1] and second.fact.value is False
    assert second.order.ordinal == 2 and states.reads == 3
    assert diagnostics == []
    coordinator.end_cycle(cycle)


def test_unavailable_read_creates_unavailable_fact_and_no_confidence():
    admission, coordinator, cycle, states, _, forwarded, _ = setup()
    states.current = State("unavailable", {}, REPORTED)
    result = admission.accept(cycle)
    assert result is forwarded[0]
    assert not result.fact.how.available and result.fact.how.confidence is None
    coordinator.end_cycle(cycle)


def test_source_shape_diagnostic_does_not_block_valid_fact():
    sensor = replace(
        SensorDefinition(_mapped("window", "binary_sensor.window"), Location("casa"), "lab.window"),
        expected_device_class="opening",
    )
    admission, coordinator, cycle, states, _, forwarded, diagnostics = setup(sensor=sensor)
    states.current = State("on", {"device_class": "motion"}, REPORTED)
    assert admission.accept(cycle) is forwarded[0]
    assert diagnostics == ["device_class_drift"]
    coordinator.end_cycle(cycle)


@pytest.mark.parametrize(
    "changes",
    (
        {"source_id": "other"},
        {"source_kind": "analyzer"},
        {"claim": StaticStateClaim("lab.other", Location("casa"), "layer2.registry")},
        {"claim": StaticStateClaim("lab.window", Location("room", room_id="r"), "layer2.registry")},
        {"claim": StaticStateClaim("lab.window", Location("casa"), "layer2.other")},
    ),
)
def test_wrong_sensor_source_rejects_binding_before_ha_read(changes):
    with pytest.raises(ValueError, match="Sensor source"):
        setup(**changes)


def test_generation_swap_rejects_before_reading_ha():
    admission, coordinator, cycle, states, active, _, _ = setup()
    active["generation"] = prepared("new")
    with pytest.raises(InactiveProducerGeneration):
        admission.accept(cycle)
    assert states.reads == 0
    coordinator.end_cycle(cycle)


def test_failed_forwarding_blocks_later_admission_and_does_not_claim_success():
    def broken(_):
        raise RuntimeError("queue unavailable")

    admission, coordinator, cycle, states, _, _, _ = setup(forward=broken)
    with pytest.raises(RuntimeError, match="queue unavailable"):
        admission.accept(cycle)
    assert admission.blocked
    with pytest.raises(RuntimeError, match="blocked"):
        admission.accept(cycle)
    assert states.reads == 1
    coordinator.end_cycle(cycle)


@settings(max_examples=12)
@given(st.lists(st.sampled_from(["on", "off"]), min_size=1, max_size=12))
def test_property_only_changes_are_forwarded_in_original_order(values):
    admission, coordinator, cycle, states, _, forwarded, _ = setup()
    for value in values:
        states.current = State(value, {}, REPORTED)
        admission.accept(cycle)
    assert len(forwarded) == len(
        [i for i, value in enumerate(values) if i == 0 or value != values[i - 1]]
    )
    assert [item.order.ordinal for item in forwarded] == list(range(1, len(forwarded) + 1))
    coordinator.end_cycle(cycle)
