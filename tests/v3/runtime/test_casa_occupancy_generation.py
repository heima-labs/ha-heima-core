"""CA4-194: the casa physical producer is derived from staged inputs."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.physical_evidence_formula import (
    compute_physical_evidence,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from tests.v3.support.registry_candidate import definitions, snapshot, stage

CASA = Location("casa")
LIVING = Location("room", room_id="living")


def _sensor(
    sensor_id: str,
    where: Location,
    admission: str = "immediate",
    group: str | None = None,
) -> SensorDefinition:
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(f"binary_sensor.{sensor_id}")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        where,
        f"occupancy.evidence.motion.{sensor_id}",
        physical_evidence_admission=admission,
        correlation_group=group or sensor_id,
    )


def _room_rule() -> FusionRule:
    return FusionRule(
        "living_physical",
        (FactRef("occupancy.evidence.motion.living_pir", LIVING),),
        DirectStrategy(),
        "occupancy.physical",
        LIVING,
    )


@pytest.mark.spec("CA4-194/S11")
def test_empty_candidate_has_one_casa_claim_and_no_input_signature():
    candidate = stage()
    assert candidate.fusions.initial_casa_unavailable_claim is not None
    assert "casa_occupancy" not in candidate.fusions.by_id
    assert candidate.fusions.casa_diagnostics == (
        "room_without_occupancy_producer:living",
        "no_input",
    )
    assert any(
        record.core_producer_id == "layer2.casa_occupancy.no_input"
        for record in candidate.core_household_records
    )


@pytest.mark.spec("CA4-194/S18")
def test_one_corroborating_sensor_and_two_people_do_not_generate_a_rule():
    candidate = stage(
        definitions(
            sensors=(_sensor("door", CASA, "corroborating"),),
            persons=(Person("p1", "resident", None), Person("p2", "resident", None)),
        ),
        snapshot(
            person_sources=(
                HAPersonSource("p1", "person.one", 1),
                HAPersonSource("p2", "person.two", 1),
            )
        ),
    )
    assert "casa_occupancy" not in candidate.fusions.by_id
    assert candidate.fusions.initial_casa_unavailable_claim is not None
    assert "insufficient_inputs:" in candidate.fusions.casa_diagnostics[-1]


@pytest.mark.spec("CA4-194/S7")
def test_two_independent_corroborating_sensors_generate_casa_rule():
    candidate = stage(
        definitions(
            sensors=(
                _sensor("door_a", CASA, "corroborating"),
                _sensor("door_b", CASA, "corroborating"),
            )
        )
    )
    assert candidate.fusions.initial_casa_unavailable_claim is None
    assert candidate.fusions.by_id["casa_occupancy"].produces == "occupancy.physical"


@pytest.mark.spec("CA4-194/S10")
def test_room_and_casa_inputs_are_ordered_and_bound():
    candidate = stage(
        definitions(
            rooms=(
                Room("living", None, "Living", 0),
                Room("garden", None, "Garden", 0, "exterior"),
            ),
            sensors=(
                _sensor("living_pir", LIVING),
                _sensor("door_b", CASA, "corroborating"),
                _sensor("door_a", CASA),
            ),
            fusions=(_room_rule(),),
            persons=(Person("p2", "resident", None), Person("p1", "resident", None)),
        ),
        snapshot(
            person_sources=(
                HAPersonSource("p2", "person.two", 1),
                HAPersonSource("p1", "person.one", 1),
            )
        ),
    )
    rule = candidate.fusions.by_id["casa_occupancy"]
    assert tuple(ref.fact_type for ref in rule.inputs) == (
        "occupancy.physical",
        "occupancy.evidence.motion.door_a",
        "occupancy.evidence.motion.door_b",
        "occupancy.evidence.person.p1",
        "occupancy.evidence.person.p2",
    )
    bindings = rule.strategy.configuration["bindings"]
    assert tuple(item["true_weight"] for item in bindings) == (1.0, 1.0, 0.5, 0.2, 0.2)
    resolved = candidate.fusions.formula_plans["casa_occupancy"].binding.configuration.bindings
    assert tuple(item.correlation_group for item in resolved) == (
        "room:living",
        "door_a",
        "door_b",
        "person.p1",
        "person.p2",
    )
    assert candidate.fusions.casa_diagnostics == ("room_without_occupancy_producer:garden",)


@pytest.mark.spec("CA4-194/S12")
@pytest.mark.parametrize(
    "rule,field",
    [
        (
            FusionRule(
                "admin",
                (FactRef("occupancy.evidence.motion.door", CASA),),
                DirectStrategy(),
                "occupancy.physical",
                CASA,
            ),
            "/where",
        ),
        (
            FusionRule(
                "casa_occupancy",
                (FactRef("occupancy.evidence.motion.door", CASA),),
                DirectStrategy(),
                "other.fact",
                CASA,
            ),
            "/fusion_id",
        ),
    ],
)
def test_admin_casa_rule_and_reserved_id_reject(rule, field):
    with pytest.raises(StagingFailure) as caught:
        stage(definitions(sensors=(_sensor("door", CASA),), fusions=(rule,)))
    assert (caught.value.code, caught.value.field_path) == ("conflict", field)


def test_casa_sensor_cannot_override_core_group_profile():
    sensor = replace(_sensor("door", CASA, "corroborating"), correlation_group="room:living")
    with pytest.raises(StagingFailure) as caught:
        stage(definitions(sensors=(_sensor("living_pir", LIVING), sensor), fusions=(_room_rule(),)))
    assert (caught.value.code, caught.value.field_path, caught.value.object_id) == (
        "conflict",
        "/correlation_group",
        "door",
    )


GARDEN = Location("room", room_id="garden")


def _garden_rule() -> FusionRule:
    return FusionRule(
        "garden_physical",
        (FactRef("occupancy.evidence.motion.garden_cam", GARDEN),),
        DirectStrategy(),
        "occupancy.physical",
        GARDEN,
    )


def _house():
    """Living and exterior garden Rooms, two corroborating casa doors, two residents."""
    candidate = stage(
        definitions(
            rooms=(
                Room("living", None, "Living", 0),
                Room("garden", None, "Garden", 0, "exterior"),
            ),
            sensors=(
                _sensor("living_pir", LIVING),
                _sensor("garden_cam", GARDEN),
                _sensor("door_a", CASA, "corroborating"),
                _sensor("door_b", CASA, "corroborating"),
            ),
            fusions=(_room_rule(), _garden_rule()),
            persons=(Person("p1", "resident", None), Person("p2", "resident", None)),
        ),
        snapshot(
            person_sources=(
                HAPersonSource("p1", "person.one", 1),
                HAPersonSource("p2", "person.two", 1),
            )
        ),
    )
    rule = candidate.fusions.by_id["casa_occupancy"]
    plan = candidate.fusions.formula_plans["casa_occupancy"].binding.configuration
    order = tuple(ref.fact_type.rsplit(".", 1)[-1] for ref in rule.inputs)
    assert order == ("physical", "physical", "door_a", "door_b", "p1", "p2")
    return rule, plan


def _fact(value):
    available = value is not None
    return build_house_fact(
        fact_type="occupancy.evidence.motion.any",
        value=value,
        where=CASA,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=1.0 if available else None,
        available=available,
    ).fact


def _compute(plan, garden, living, door_a, door_b, p1, p2):
    # Inputs follow the generated order: garden, living, door_a, door_b, p1, p2.
    facts = tuple(_fact(value) for value in (garden, living, door_a, door_b, p1, p2))
    return compute_physical_evidence(facts, plan)


@pytest.mark.spec("CA4-194/S1")
def test_one_occupied_room_makes_the_house_occupied_at_once():
    rule, plan = _house()
    assert _compute(plan, False, True, False, False, False, False).value is True
    assert rule.stability.to_true is None


@pytest.mark.spec("CA4-194/S2")
def test_exterior_room_alone_makes_the_house_occupied():
    _, plan = _house()
    assert _compute(plan, True, False, False, False, False, False).value is True


@pytest.mark.spec("CA4-194/S3")
def test_every_input_false_makes_the_house_empty():
    _, plan = _house()
    assert _compute(plan, False, False, False, False, False, False).value is False


@pytest.mark.spec("CA4-194/S4")
def test_one_phone_home_without_motion_is_neither_occupied_nor_empty():
    rule, plan = _house()
    assert _compute(plan, False, False, False, False, True, False) is None
    assert rule.stability.unavailable_grace == Window(300)


@pytest.mark.spec("CA4-194/S5")
def test_every_phone_home_never_makes_the_house_occupied():
    _, plan = _house()
    assert _compute(plan, False, False, False, False, True, True) is None


@pytest.mark.spec("CA4-194/S6")
def test_one_corroborating_door_never_makes_the_house_occupied():
    _, plan = _house()
    assert _compute(plan, False, False, True, False, False, False) is None
    assert _compute(plan, False, False, True, False, True, True) is None


@pytest.mark.spec("CA4-194/S8")
def test_occupied_room_wins_over_an_unavailable_room():
    _, plan = _house()
    assert _compute(plan, None, True, False, False, False, False).value is True


@pytest.mark.spec("CA4-194/S9")
def test_unavailable_room_prevents_an_empty_house():
    _, plan = _house()
    assert _compute(plan, None, False, False, False, False, False) is None


@pytest.mark.spec("CA4-194/S15")
def test_house_reads_empty_with_no_second_dwell():
    rule, plan = _house()
    assert rule.stability.to_false is None
    assert _compute(plan, False, False, False, False, False, False).value is False


@pytest.mark.spec("CA4-194/S17")
def test_only_people_do_not_generate_a_rule():
    candidate = stage(
        definitions(persons=(Person("p1", "resident", None),)),
        snapshot(person_sources=(HAPersonSource("p1", "person.one", 1),)),
    )
    assert "casa_occupancy" not in candidate.fusions.by_id
    assert candidate.fusions.initial_casa_unavailable_claim is not None
    assert "insufficient_inputs:" in candidate.fusions.casa_diagnostics[-1]
    assert "p1" in candidate.fusions.casa_diagnostics[-1]
