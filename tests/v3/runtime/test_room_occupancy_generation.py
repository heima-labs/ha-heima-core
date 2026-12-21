"""CA4-196: physical Room rules derive from the staged evidence inventory."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.fusion_stability import (
    FusionStabilityState,
    advance_fusion_stability,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
    Stability,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.physical_evidence_formula import compute_physical_evidence
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_impact import plan_layer2_cutover
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from tests.v3.support.registry_candidate import definitions, stage

ROOM = Location("room", room_id="living")
RULE_ID = "room_occupancy.living"


def _sensor(
    sensor_id, admission="immediate", group=None, reliability=1.0, kind="motion", vacancy=None
):
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(f"binary_sensor.{sensor_id}")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        ROOM,
        f"occupancy.evidence.{kind}.{sensor_id}",
        reliability=reliability,
        physical_evidence_admission=admission,
        physical_evidence_vacancy=vacancy,
        correlation_group=group or sensor_id,
    )


def _candidate(*sensors):
    return stage(definitions(sensors=sensors))


def _fact(value, confidence=1.0):
    return build_house_fact(
        fact_type="occupancy.evidence.motion.test",
        value=value,
        where=ROOM,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "test", correlation_id="cycle"),
        confidence=confidence if value is not None else None,
        available=value is not None,
    ).fact


def _output(value):
    return build_house_fact(
        fact_type="occupancy.physical",
        value=value,
        where=ROOM,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("analyzer", RULE_ID, correlation_id="cycle"),
        confidence=1.0,
    ).fact


def _evaluate(candidate, *values):
    plan = candidate.fusions.formula_plans[RULE_ID].binding.configuration
    return compute_physical_evidence((*(_fact(value) for value in values), _output(False)), plan)


@pytest.mark.spec("CA4-204/S18")
def test_vacancy_change_impacts_generated_room_rule():
    required = _candidate(_sensor("pir"))
    sufficient = _candidate(_sensor("pir", vacancy="sufficient"))
    first = required.fusions.formula_plans[RULE_ID]
    second = sufficient.fusions.formula_plans[RULE_ID]
    assert first.binding.configuration.bindings[0].vacancy == "required"
    assert second.binding.configuration.bindings[0].vacancy == "sufficient"
    assert (
        required.fusions.semantic_fingerprints[RULE_ID]
        != sufficient.fusions.semantic_fingerprints[RULE_ID]
    )


@pytest.mark.spec("CA4-196/S1")
def test_immediate_sensor_generates_room_and_casa_input_in_same_cycle():
    candidate = _candidate(_sensor("pir"))
    rule = candidate.fusions.by_id[RULE_ID]
    assert rule.inputs == (
        FactRef("occupancy.evidence.motion.pir", ROOM),
        FactRef("occupancy.physical", ROOM, previous_cycle=True),
    )
    assert rule.stability == Stability(to_false=Window(120))
    assert rule.strategy.configuration["bindings"] == (
        {
            "input_index": 0,
            "role": "primary",
            "true_weight": 1.0,
            "false_weight": 1.0,
            "required_for_false": True,
        },
    )
    assert _evaluate(candidate, True).value is True
    assert FactRef("occupancy.physical", ROOM) in candidate.fusions.by_id["casa_occupancy"].inputs


@pytest.mark.spec("CA4-196/S2")
def test_false_single_group_commits_after_120_seconds():
    candidate = _candidate(_sensor("pir"))
    rule = candidate.fusions.by_id[RULE_ID]
    assert _evaluate(candidate, False).value is False
    last = _output(True)
    raw = _output(False)
    pending = advance_fusion_stability(
        rule, raw, last, FusionStabilityState("g1"), now_seconds=10, generation_id="g1"
    )
    assert pending.commit is None and pending.arm.due_seconds == 130
    due = advance_fusion_stability(
        rule,
        raw,
        last,
        pending.state,
        now_seconds=130,
        generation_id="g1",
        callback_token=pending.arm.token,
    )
    assert due.commit is not None and due.commit.value is False


@pytest.mark.spec("CA4-196/S3")
def test_immediate_shortcut_wins_with_corroborating_false():
    candidate = _candidate(_sensor("a"), _sensor("b", "corroborating"))
    bindings = candidate.fusions.by_id[RULE_ID].strategy.configuration["bindings"]
    assert tuple(binding["role"] for binding in bindings) == ("primary", "supporting")
    assert tuple(binding["true_weight"] for binding in bindings) == (1.0, 0.5)
    assert tuple(binding["false_weight"] for binding in bindings) == (1.0, 1.0)
    assert _evaluate(candidate, True, False).value is True


@pytest.mark.spec("CA4-196/S4")
def test_every_required_group_false_reads_false():
    candidate = _candidate(_sensor("a"), _sensor("b", "corroborating"))
    assert _evaluate(candidate, False, False).value is False


@pytest.mark.spec("CA4-196/S5")
def test_unavailable_required_group_prevents_false():
    candidate = _candidate(_sensor("a"), _sensor("b", "corroborating"))
    result = _evaluate(candidate, False, None)
    assert result.value is False and result.continued


@pytest.mark.spec("CA4-196/S6")
def test_low_reliability_sets_reachable_false_threshold():
    candidate = _candidate(_sensor("pir", reliability=0.8))
    plan = candidate.fusions.formula_plans[RULE_ID].binding.configuration
    assert plan.false_threshold == 0.8
    assert compute_physical_evidence((_fact(False, 0.8), _output(False)), plan).value is False


def test_false_threshold_uses_lowest_reliability_once_per_group():
    candidate = _candidate(
        _sensor("b", group="shared", reliability=0.8),
        _sensor("a", group="shared", reliability=0.3),
        _sensor("contact", "corroborating", reliability=0.4, kind="contact"),
    )
    rule = candidate.fusions.by_id[RULE_ID]
    assert tuple(ref.fact_type.rsplit(".", 1)[-1] for ref in rule.inputs[:-1]) == (
        "a",
        "b",
        "contact",
    )
    plan = candidate.fusions.formula_plans[RULE_ID].binding.configuration
    assert plan.false_threshold == pytest.approx(0.7)


def test_false_threshold_is_capped_at_one():
    candidate = _candidate(_sensor("a", reliability=0.8), _sensor("b", reliability=0.8))
    plan = candidate.fusions.formula_plans[RULE_ID].binding.configuration
    assert plan.false_threshold == 1.0


def test_zero_reliability_cannot_confirm_a_room():
    candidate = _candidate(_sensor("pir", reliability=0))
    assert RULE_ID not in candidate.fusions.by_id
    assert candidate.fusions.room_occupancy_diagnostics == ("insufficient_inputs:living:pir",)


@pytest.mark.spec("CA4-196/S7")
def test_one_corroborating_sensor_has_diagnostic_and_no_producer():
    candidate = _candidate(_sensor("door", "corroborating"))
    assert RULE_ID not in candidate.fusions.by_id
    assert ("occupancy.physical", ROOM) not in {
        (claim.fact_type, claim.where) for claim in candidate.producers.state_claims
    }
    assert candidate.fusions.room_occupancy_diagnostics == ("insufficient_inputs:living:door",)
    assert "casa_occupancy" not in candidate.fusions.by_id
    assert "room_without_occupancy_producer:living" in candidate.fusions.casa_diagnostics


def test_insufficient_room_does_not_stop_later_room_derivation():
    garden = Location("room", room_id="garden")
    candidate = stage(
        definitions(
            rooms=(Room("garden", "garden", "Garden", 0), Room("living", "living", "Living", 0)),
            sensors=(
                replace(_sensor("garden_door", "corroborating"), where=garden),
                _sensor("pir"),
            ),
        )
    )
    assert RULE_ID in candidate.fusions.by_id
    assert "room_occupancy.garden" not in candidate.fusions.by_id
    assert candidate.fusions.room_occupancy_diagnostics == (
        "insufficient_inputs:garden:garden_door",
    )


@pytest.mark.spec("CA4-196/S8")
def test_distinct_corroborating_groups_confirm():
    candidate = _candidate(_sensor("a", "corroborating"), _sensor("b", "corroborating"))
    assert RULE_ID in candidate.fusions.by_id
    assert _evaluate(candidate, True, True).value is True


@pytest.mark.spec("CA4-196/S9")
def test_correlated_corroborating_sensors_count_once():
    candidate = _candidate(
        _sensor("a", "corroborating", "shared"), _sensor("b", "corroborating", "shared")
    )
    assert RULE_ID not in candidate.fusions.by_id
    assert candidate.fusions.room_occupancy_diagnostics == ("insufficient_inputs:living:a,b",)


@pytest.mark.spec("CA4-196/S10")
def test_contact_evidence_votes_like_motion():
    candidate = _candidate(_sensor("contact", kind="contact"))
    assert (
        candidate.fusions.by_id[RULE_ID].inputs[0].fact_type == "occupancy.evidence.contact.contact"
    )
    assert _evaluate(candidate, True).value is True


@pytest.mark.spec("CA4-196/S11")
@pytest.mark.parametrize(
    ("rule", "path"),
    [
        (
            FusionRule(
                "admin",
                (FactRef("occupancy.evidence.motion.pir", ROOM),),
                DirectStrategy(),
                "occupancy.physical",
                ROOM,
            ),
            "/where",
        ),
        (
            FusionRule(
                "room_occupancy.x",
                (FactRef("occupancy.evidence.motion.pir", ROOM),),
                DirectStrategy(),
                "other.fact",
                ROOM,
            ),
            "/fusion_id",
        ),
    ],
)
def test_admin_room_rule_and_reserved_prefix_reject_with_edit_identity(rule, path):
    with pytest.raises(StagingFailure) as caught:
        stage(definitions(sensors=(_sensor("pir"),), fusions=(rule,)))
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == ("conflict", path, {})
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer2",
        "fusion_rule",
        rule.fusion_id,
    )


@pytest.mark.spec("CA4-196/S13")
def test_removing_last_sensor_removes_producer_with_terminal_key():
    active = _candidate(_sensor("pir"))
    removed = _candidate()
    assert RULE_ID not in removed.fusions.by_id
    assert (
        state_identity_key("occupancy.physical", ROOM)
        in plan_layer2_cutover(
            active,
            removed,
            previous_state_claims=active.producers.state_claims,
            candidate_state_claims=removed.producers.state_claims,
        ).terminal_unavailable_keys
    )


@pytest.mark.spec("CA4-196/S21")
def test_same_registry_has_same_generated_fingerprint():
    sensors = (_sensor("pir"), _sensor("contact", "corroborating", kind="contact"))
    first = _candidate(*sensors)
    again = _candidate(*sensors)
    assert (
        first.fusions.semantic_fingerprints[RULE_ID] == again.fusions.semantic_fingerprints[RULE_ID]
    )
    changed = _candidate(*sensors[:-1], replace(sensors[-1], correlation_group="other"))
    assert (
        first.fusions.semantic_fingerprints[RULE_ID]
        != changed.fusions.semantic_fingerprints[RULE_ID]
    )
