"""One cycle admits both Sun facts, fencing changed HA observer location."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from math import pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.adapters.ha.solar_observer_location import (
    capture_ha_solar_observer_location,
)
from custom_components.heima.v3.adapters.ha.solar_pair_admission import (
    HASolarPairAdmission,
    bind_ha_solar_pair_admission,
)
from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_formula_bootstrap import build_core_formula_registry
from custom_components.heima.v3.runtime.core_solar_sensors import (
    core_solar_sensor_definitions,
    solar_angle_conversion,
)
from custom_components.heima.v3.runtime.layer2_fusion_registrations import (
    layer2_fusion_registrations,
)
from custom_components.heima.v3.runtime.layer2_sensor_registrations import (
    layer2_sensor_registrations,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    build_core_unit_conversion_registry,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.registry_candidate import stage_registry_candidate
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    InactiveProducerGeneration,
    prepare_state_producer_generation,
)
from tests.v3.support.registry_solar_candidate import definitions as _definitions
from tests.v3.support.registry_solar_candidate import snapshot as _snapshot

WHEN = EvidenceInstant("2026-10-28T12:00:00.000000+00:00")
REPORTED = datetime(2026, 10, 28, 12, tzinfo=UTC)


@dataclass
class Config:
    latitude: float = 45.0
    longitude: float = 9.0
    elevation: float = 100.0


@dataclass
class Home:
    config: Config


@dataclass
class SunState:
    state: str = "above_horizon"
    attributes: dict[str, object] | None = None
    last_reported: datetime = REPORTED

    def __post_init__(self):
        if self.attributes is None:
            self.attributes = {"elevation": "45", "azimuth": "180"}


class States:
    def __init__(self):
        self.current = SunState()
        self.reads = 0

    def get(self, entity_id):
        assert entity_id == "sun.sun"
        self.reads += 1
        return self.current


def _setup(*, forward=None):
    units = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),)
    )
    sensors = core_solar_sensor_definitions(units)
    claims = tuple(
        StaticStateClaim(sensor.fact_type, Location("casa"), "layer2.registry")
        for sensor in sensors
    )
    composed = compose_fact_producers(
        type_claims=tuple(
            FactTypeClaim(claim.fact_type, claim.owner_id, "state") for claim in claims
        ),
        state_claims=claims,
        room_ids=frozenset(),
        zone_ids=frozenset(),
    )
    manifest = ComposedGenerationManifest(
        "generation",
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
    generation = prepare_state_producer_generation(
        manifest,
        composed,
        tuple(
            FixedStateProducerRegistration(
                claim,
                FactSourceFingerprint("sensor", sensor.sensor_id, "sun", "heima", "fp", None),
            )
            for sensor, claim in zip(sensors, claims, strict=True)
        ),
    )
    active = {"generation": generation}
    coordinator = StateAcceptanceCoordinator(lambda: active["generation"], lambda _: None)
    cycle = coordinator.begin_cycle(WHEN, "solar-cycle")
    states = States()
    home = Home(Config())
    forwarded = []
    diagnostics = []
    admission = HASolarPairAdmission(
        sensors,
        tuple(generation.bind(claim, lambda: active["generation"]) for claim in claims),
        coordinator,
        HASensorReader(states),
        home,
        capture_ha_solar_observer_location(home),
        report_diagnostics=diagnostics.extend,
        forward_state=forward or forwarded.append,
    )
    return admission, coordinator, cycle, states, home, active, forwarded, diagnostics


def test_pair_reads_once_and_forwards_both_canonical_facts_in_order():
    admission, coordinator, cycle, states, _, _, forwarded, diagnostics = _setup()
    elevation, azimuth = admission.accept(cycle)
    assert states.reads == 1
    assert (elevation, azimuth) == tuple(forwarded)
    assert elevation.fact.value == pytest.approx(pi / 4)
    assert azimuth.fact.value == pytest.approx(pi)
    assert [item.order.ordinal for item in forwarded] == [1, 2]
    assert diagnostics == []
    coordinator.end_cycle(cycle)


def test_changed_location_makes_both_unavailable_without_sun_read():
    admission, coordinator, cycle, states, home, _, forwarded, _ = _setup()
    home.config.latitude = 46.0
    elevation, azimuth = admission.accept(cycle)
    assert states.reads == 0
    assert elevation is forwarded[0] and azimuth is forwarded[1]
    assert not elevation.fact.how.available and not azimuth.fact.how.available
    coordinator.end_cycle(cycle)


def test_missing_attribute_affects_only_one_fact():
    admission, coordinator, cycle, states, _, _, forwarded, _ = _setup()
    states.current = SunState(attributes={"elevation": "45"})
    admission.accept(cycle)
    assert forwarded[0].fact.how.available
    assert not forwarded[1].fact.how.available
    coordinator.end_cycle(cycle)


@pytest.mark.parametrize("age, available", [(1800, True), (1801, False)])
def test_pair_admission_respects_inclusive_source_age_boundary(age, available):
    admission, coordinator, cycle, states, _, _, forwarded, _ = _setup()
    states.current = SunState(last_reported=REPORTED - timedelta(seconds=age))
    admission.accept(cycle)
    assert all(item.fact.how.available is available for item in forwarded)
    coordinator.end_cycle(cycle)


def test_location_drift_after_available_pair_emits_unavailable_transitions():
    admission, coordinator, cycle, states, home, _, forwarded, _ = _setup()
    admission.accept(cycle)
    home.config.longitude = 10.0
    admission.accept(cycle)
    assert states.reads == 1
    assert [item.fact.how.available for item in forwarded] == [True, True, False, False]
    assert [item.order.ordinal for item in forwarded] == [1, 2, 3, 4]
    coordinator.end_cycle(cycle)


def test_generation_swap_rejects_before_ha_read():
    admission, coordinator, cycle, states, _, active, _, _ = _setup()
    active["generation"] = None
    with pytest.raises(InactiveProducerGeneration):
        admission.accept(cycle)
    assert states.reads == 0 and admission.blocked
    coordinator.end_cycle(cycle)


def test_failed_forward_blocks_reentry():
    def broken(_):
        raise RuntimeError("queue unavailable")

    admission, coordinator, cycle, states, _, _, _, _ = _setup(forward=broken)
    with pytest.raises(RuntimeError, match="queue unavailable"):
        admission.accept(cycle)
    assert admission.blocked and states.reads == 1
    with pytest.raises(RuntimeError, match="blocked"):
        admission.accept(cycle)
    coordinator.end_cycle(cycle)


@settings(max_examples=12, derandomize=True)
@given(st.floats(min_value=-90, max_value=90, allow_nan=False, allow_infinity=False))
def test_property_location_drift_suppresses_available_pair(latitude):
    admission, coordinator, cycle, states, home, _, forwarded, _ = _setup()
    home.config.latitude = latitude
    admission.accept(cycle)
    if latitude == 45.0:
        assert states.reads == 1 and all(item.fact.how.available for item in forwarded)
    else:
        assert states.reads == 0 and all(not item.fact.how.available for item in forwarded)
    coordinator.end_cycle(cycle)


def _binding_setup(latitude=45.0):
    home = Home(Config(latitude=latitude))
    snapshot = _snapshot(capture_ha_solar_observer_location(home))
    units = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),)
    )
    candidate = stage_registry_candidate(
        "g1",
        _definitions(),
        snapshot,
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_unit_registry=units,
    )
    manifest = ComposedGenerationManifest(
        "generation",
        None,
        tuple(
            LayerGenerationRef(
                layer,
                candidate.generation_id if layer == "layer2" else layer + "-id",
                candidate.definition_fingerprint if layer == "layer2" else layer + "-fp",
            )
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )
    generation = prepare_state_producer_generation(
        manifest,
        candidate.producers,
        layer2_sensor_registrations(candidate),
        variable_registrations=layer2_fusion_registrations(candidate),
    )
    active = {"generation": generation}
    coordinator = StateAcceptanceCoordinator(lambda: active["generation"], lambda _: None)
    states = States()
    forwarded = []
    return candidate, snapshot, generation, active, coordinator, states, home, forwarded


def _bind(candidate, snapshot, generation, active, coordinator, states, home, forwarded):
    return bind_ha_solar_pair_admission(
        candidate,
        snapshot,
        generation,
        lambda: active["generation"],
        coordinator,
        HASensorReader(states),
        home,
        report_diagnostics=lambda _: None,
        forward_state=forwarded.append,
    )


def test_candidate_binding_uses_exact_pair_and_active_generation():
    data = _binding_setup()
    admission = _bind(*data)
    fusion_claim = StaticStateClaim(
        "environment.solar_incidence_proxy.shade",
        Location("room", room_id="living"),
        "layer2.registry",
    )
    assert (
        data[2].bind_variable(fusion_claim, lambda: data[2]).registration.source.source_id
        == "solar"
    )
    cycle = data[4].begin_cycle(WHEN, "solar-cycle")
    admission.accept(cycle)
    assert data[5].reads == 1 and len(data[7]) == 2
    data[4].end_cycle(cycle)


def test_candidate_binding_rejects_snapshot_manifest_and_source_drift():
    data = _binding_setup()
    candidate, snapshot, generation, active, coordinator, states, home, forwarded = data
    with pytest.raises(ValueError, match="observer location"):
        _bind(
            candidate, _snapshot("b" * 64), generation, active, coordinator, states, home, forwarded
        )
    wrong_manifest = replace(
        generation.manifest,
        layers=(
            replace(generation.manifest.layers[0], definition_fingerprint="wrong"),
            *generation.manifest.layers[1:],
        ),
    )
    wrong_generation = prepare_state_producer_generation(
        wrong_manifest,
        candidate.producers,
        tuple(
            generation.bind(claim, lambda: generation).registration
            for claim in (
                StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry")
                for sensor in candidate.sensors.sensors
            )
        ),
    )
    with pytest.raises(ValueError, match="candidate generation"):
        _bind(candidate, snapshot, wrong_generation, active, coordinator, states, home, forwarded)
    wrong = replace(
        generation.bind(
            StaticStateClaim("external.solar_elevation", Location("casa"), "layer2.registry"),
            lambda: generation,
        ).registration,
        source=FactSourceFingerprint("sensor", "solar_elevation", "sun", "heima", "wrong", None),
    )
    other = generation.bind(
        StaticStateClaim("external.solar_azimuth", Location("casa"), "layer2.registry"),
        lambda: generation,
    ).registration
    drifted = prepare_state_producer_generation(
        generation.manifest, candidate.producers, (wrong, other)
    )
    with pytest.raises(ValueError, match="staged execution"):
        _bind(candidate, snapshot, drifted, active, coordinator, states, home, forwarded)


@settings(max_examples=8, derandomize=True)
@given(st.floats(min_value=-90, max_value=90, allow_nan=False, allow_infinity=False))
def test_property_matching_candidate_observer_binds_across_locations(latitude):
    data = _binding_setup(latitude)
    admission = _bind(*data)
    cycle = data[4].begin_cycle(WHEN, "solar-cycle")
    admission.accept(cycle)
    assert data[5].reads == 1 and all(item.fact.how.available for item in data[7])
    data[4].end_cycle(cycle)
