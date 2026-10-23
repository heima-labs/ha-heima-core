"""Person producer generation follows committed roles and frozen HA tracker data."""

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource, FactSourceFingerprint
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_evaluation import evaluate_generic_fusion
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.person_producers import (
    HAPersonSource,
    build_initial_unavailable_presence,
    derive_person_producers,
)
from custom_components.heima.v3.runtime.person_staging import Person, stage_persons
from custom_components.heima.v3.runtime.person_state_interpretation import (
    PersonStateInterpretation,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    InactiveProducerGeneration,
    prepare_state_producer_generation,
)
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones


def _stage(roles, sources):
    people = tuple(Person(person_id, role, None) for person_id, role in roles)
    inventory = stage_persons(
        people,
        ha_person_ids=frozenset(person_id for person_id, _ in roles),
        ha_user_ids=frozenset(),
    )
    return derive_person_producers(inventory, tuple(sources))


def _spatial():
    rooms = stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    return rooms, zones, topology


def test_person_sources_generate_one_sensor_each_and_only_tracked_residents_feed_presence():
    plan = _stage(
        (("p1", "resident"), ("p2", "guest"), ("p3", "resident")),
        (
            HAPersonSource("p1", "person.alex", 1),
            HAPersonSource("p2", "person.sam", 2),
            HAPersonSource("p3", "person.jo", 0),
        ),
    )
    assert tuple(sensor.fact_type for sensor in plan.sensors) == (
        "occupancy.evidence.person.p1",
        "occupancy.evidence.person.p2",
        "occupancy.evidence.person.p3",
    )
    assert all(sensor.physical_evidence_admission == "corroborating" for sensor in plan.sensors)
    assert tuple(sensor.sensor_input.read.binding.entity_id for sensor in plan.sensors) == (
        "person.alex",
        "person.sam",
        "person.jo",
    )
    assert plan.untracked_resident_ids == ("p3",)
    assert plan.household_rule is not None
    assert tuple(ref.fact_type for ref in plan.household_rule.inputs) == (
        "occupancy.evidence.person.p1",
    )
    assert plan.household_rule.strategy.min_available_weight == 1.0
    rooms, zones, topology = _spatial()
    sensors = stage_sensor_candidates(
        (), rooms=rooms, zones=zones, topology=topology, person_plan=plan
    )
    fusions = stage_fusion_candidates(
        (), sensors=sensors, rooms=rooms, zones=zones, person_plan=plan
    )
    assert fusions.evaluation_order == ("presence.household",)


def test_no_tracked_residents_generates_no_invalid_empty_fusion():
    plan = _stage(
        (("p1", "resident"), ("p2", "guest")),
        (HAPersonSource("p1", "person.alex", 0), HAPersonSource("p2", "person.sam", 1)),
    )
    assert plan.household_rule is None
    assert plan.untracked_resident_ids == ("p1",)
    rooms, zones, topology = _spatial()
    sensors = stage_sensor_candidates(
        (), rooms=rooms, zones=zones, topology=topology, person_plan=plan
    )
    fusion = stage_fusion_candidates(
        (), sensors=sensors, rooms=rooms, zones=zones, person_plan=plan
    )
    assert fusion.rules == ()
    assert any(
        claim.fact_type == "presence.household" and claim.where == Location("casa")
        for claim in fusion.producers.state_claims
    )


def test_empty_person_registry_still_reserves_household_presence_claim():
    plan = _stage((), ())
    assert plan.sensors == () and plan.household_rule is None
    rooms, zones, topology = _spatial()
    sensors = stage_sensor_candidates(
        (), rooms=rooms, zones=zones, topology=topology, person_plan=plan
    )
    fusion = stage_fusion_candidates(
        (), sensors=sensors, rooms=rooms, zones=zones, person_plan=plan
    )
    assert (
        fusion.producers.resolve_type("presence.household", "layer2.registry").emission_kind
        == "state"
    )


def test_zero_tracked_activation_builds_one_unavailable_household_fact():
    plan = _stage((), ())
    rooms, zones, topology = _spatial()
    sensors = stage_sensor_candidates(
        (), rooms=rooms, zones=zones, topology=topology, person_plan=plan
    )
    fusion = stage_fusion_candidates(
        (), sensors=sensors, rooms=rooms, zones=zones, person_plan=plan
    )
    claim = plan.initial_unavailable_claim
    assert claim is not None
    instant = EvidenceInstant("2026-10-23T10:00:00.000000+00:00")
    manifest = ComposedGenerationManifest(
        "g1",
        None,
        tuple(
            LayerGenerationRef(layer, layer + "-id", layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        instant,
    )
    source = FactSourceFingerprint("system", "presence.household", None, "system", "semantic", None)
    prepared = prepare_state_producer_generation(
        manifest,
        fusion.producers,
        (FixedStateProducerRegistration(claim, source),),
    )
    active = {"generation": None}
    port = prepared.bind(claim, lambda: active["generation"])
    with pytest.raises(InactiveProducerGeneration):
        build_initial_unavailable_presence(
            plan, port, prepared, when=instant, correlation_id="activation"
        )
    active["generation"] = prepared
    result = build_initial_unavailable_presence(
        plan, port, prepared, when=instant, correlation_id="activation"
    )
    fact = result.built.fact
    assert (fact.fact_type, fact.where, fact.value, fact.how.available, fact.how.confidence) == (
        "presence.household",
        Location("casa"),
        None,
        False,
        None,
    )
    assert fact.how.source.kind == "system"
    assert result.diagnostic == "no_tracked_resident"
    assert result.built.diagnostics == ()
    with pytest.raises(ValueError, match="no tracked resident"):
        build_initial_unavailable_presence(
            _stage((("p1", "resident"),), (HAPersonSource("p1", "person.alex", 1),)),
            port,
            prepared,
            when=instant,
            correlation_id="activation",
        )
    for wrong_source in (
        replace(source, kind="analyzer"),
        replace(source, source_id="other"),
    ):
        wrong_prepared = prepare_state_producer_generation(
            manifest,
            fusion.producers,
            (FixedStateProducerRegistration(claim, wrong_source),),
        )
        wrong_port = wrong_prepared.bind(claim, lambda: wrong_prepared)
        with pytest.raises(ValueError, match="system source"):
            build_initial_unavailable_presence(
                plan, wrong_port, wrong_prepared, when=instant, correlation_id="activation"
            )


def test_household_quorum_waits_for_every_tracked_resident_before_resolving():
    plan = _stage(
        (("p1", "resident"), ("p2", "resident")),
        (HAPersonSource("p1", "person.alex", 1), HAPersonSource("p2", "person.sam", 1)),
    )
    assert plan.household_rule is not None

    def fact(index, value):
        ref = plan.household_rule.inputs[index]
        available = value is not None
        return build_house_fact(
            fact_type=ref.fact_type,
            value=value,
            where=ref.where,
            when="2026-01-01T00:00:00.000000+00:00",
            source=FactSource("sensor", f"p{index + 1}", correlation_id="cycle"),
            confidence=0.8 if available else None,
            available=available,
        ).fact

    for values, expected in (((True, False), True), ((False, False), False)):
        result = evaluate_generic_fusion(
            plan.household_rule, tuple(fact(i, v) for i, v in enumerate(values))
        )
        assert result.available and result.value is expected
    unresolved = evaluate_generic_fusion(plan.household_rule, (fact(0, False), fact(1, None)))
    assert unresolved.available is False


def test_admin_cannot_claim_core_person_namespace_or_state_interpretation():
    rooms, zones, topology = _spatial()
    person_input = stage_sensor_input(
        StagedSensorRead("p1", StateReadBinding("person.alex")),
        stage_mapping_interpretation({"home": True}, default=False),
    )
    claimed = SensorDefinition(
        person_input,
        Location("casa"),
        "occupancy.evidence.person.p1",
        physical_evidence_admission="corroborating",
        correlation_group="person.p1",
    )
    with pytest.raises(ValueError, match="core-derived"):
        stage_sensor_candidates((claimed,), rooms=rooms, zones=zones, topology=topology)
    tracked = SensorDefinition(
        person_input,
        Location("casa"),
        "occupancy.evidence.motion.p1",
        physical_evidence_admission="corroborating",
        correlation_group="person.p1",
    )
    with pytest.raises(ValueError, match="identity tracker"):
        stage_sensor_candidates((tracked,), rooms=rooms, zones=zones, topology=topology)
    unauthorized_input = stage_sensor_input(
        StagedSensorRead("other", StateReadBinding("sensor.motion")),
        PersonStateInterpretation(),
    )
    with pytest.raises(ValueError, match="core-derived"):
        stage_sensor_candidates(
            (SensorDefinition(unauthorized_input, Location("casa"), "lab.presence"),),
            rooms=rooms,
            zones=zones,
            topology=topology,
        )
    with pytest.raises(ValueError, match="core-derived"):
        stage_sensor_candidates(
            (SensorDefinition(person_input, Location("casa"), "presence.household"),),
            rooms=rooms,
            zones=zones,
            topology=topology,
        )


def test_admin_cannot_author_household_fusion():
    rooms, zones, topology = _spatial()
    state = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("other", StateReadBinding("sensor.other")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        Location("casa"),
        "lab.other",
    )
    sensors = stage_sensor_candidates((state,), rooms=rooms, zones=zones, topology=topology)
    unauthorized = FusionRule(
        "presence.household",
        (FactRef("lab.other", Location("casa")),),
        DirectStrategy(),
        "presence.household",
        Location("casa"),
    )
    with pytest.raises(ValueError, match="core-derived"):
        stage_fusion_candidates((unauthorized,), sensors=sensors, rooms=rooms, zones=zones)


def test_missing_or_repeated_ha_person_sources_reject_the_generation():
    with pytest.raises(ValueError, match="absent"):
        _stage((("p1", "resident"),), ())
    with pytest.raises(ValueError, match="duplicate"):
        _stage(
            (("p1", "resident"),),
            (HAPersonSource("p1", "person.alex", 1), HAPersonSource("p1", "person.alex", 1)),
        )
    with pytest.raises(ValueError, match="duplicate"):
        _stage(
            (("p1", "resident"),),
            (HAPersonSource("p1", "person.alex", 1), HAPersonSource("p2", "person.alex", 1)),
        )


@pytest.mark.parametrize("count", [-1, True, 1.0])
def test_tracker_count_requires_nonnegative_integer(count):
    with pytest.raises(ValueError, match="tracker count"):
        HAPersonSource("p1", "person.alex", count)


@pytest.mark.parametrize(
    ("person_id", "entity_id", "message"),
    [
        ("", "person.alex", "registry id"),
        ("p.one", "person.alex", "registry id"),
        (1, "person.alex", "registry id"),
        ("p1", "sensor.alex", "entity id"),
        ("p1", "person.", "entity id"),
        ("p1", 1, "entity id"),
    ],
)
def test_person_source_identity_boundaries(person_id, entity_id, message):
    with pytest.raises(ValueError, match=message):
        HAPersonSource(person_id, entity_id, 0)


@given(st.integers(min_value=1, max_value=20))
def test_available_weight_floor_equals_all_tracked_residents(count):
    ids = tuple(f"p{i}" for i in range(count))
    plan = _stage(
        tuple((person_id, "resident") for person_id in ids),
        tuple(
            HAPersonSource(person_id, f"person.member_{i}", 1) for i, person_id in enumerate(ids)
        ),
    )
    assert plan.household_rule is not None
    assert len(plan.household_rule.inputs) == count
    assert plan.household_rule.strategy.min_available_weight == float(count)
