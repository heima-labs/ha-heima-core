"""Layer-2 candidate staging shares one spatial and HA snapshot across owners."""

from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
)
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.formula_registry import (
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaPlan,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    WeightedQuorumStrategy,
)
from custom_components.heima.v3.runtime.learning_fact_slot import (
    FactSlot,
    resolve_event_fact_slot,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.registry_definition_fingerprint import (
    canonical_registry_definition,
)
from custom_components.heima.v3.runtime.registry_impact import (
    compare_layer2_candidates,
    plan_layer2_cutover,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition


def _definitions(**changes):
    baseline = RegistryDefinitions(
        rooms=(Room("living", None, "Living", 0),),
        zones=(),
        zone_roles=(),
        openings=(),
        persons=(),
        sensors=(),
        fusions=(),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )
    return replace(baseline, **changes)


def _snapshot(**changes):
    baseline = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    return replace(baseline, **changes)


def _stage(definitions=None, snapshot=None, bindings=(), formulas=None):
    return stage_registry_candidate(
        "g1",
        _definitions() if definitions is None else definitions,
        _snapshot() if snapshot is None else snapshot,
        core_channel_bindings=bindings,
        formulas=formulas,
    )


def _sensor(fact_type="lab.status", *, observation="none"):
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("binary_sensor.status")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        Location("room", room_id="living"),
        fact_type,
        recovery_observation=observation,
    )


def test_empty_candidate_reserves_three_household_claims_without_activation():
    candidate = _stage()
    claims = {(claim.fact_type, claim.where) for claim in candidate.producers.state_claims}
    assert claims == {
        ("presence.household", Location("casa")),
        ("household.guest_stay", Location("casa")),
        ("household.planned_absence", Location("casa")),
    }
    assert candidate.fusions.rules == ()
    assert candidate.recovery.observation_set.generation_id == "g1"
    assert candidate.recovery.observation_set.members == ()
    assert candidate.person_producers.initial_unavailable_claim is not None
    assert {
        (claim.fact_type, claim.where, claim.owner_id) for claim in candidate.producers.event_claims
    } == {("system.health", Location("casa"), "layer6.system_health")}
    assert sha256(candidate.definition_bytes).hexdigest() == candidate.definition_fingerprint


def test_system_health_event_has_one_exact_casa_source():
    candidate = _stage()
    assert (
        resolve_event_fact_slot(
            FactSlot("system.health", Location("casa")),
            candidate.producers,
            room_ids=candidate.rooms.room_ids,
            zone_ids=frozenset(),
        ).owner_id
        == "layer6.system_health"
    )
    with pytest.raises(ValueError, match="exact event"):
        resolve_event_fact_slot(
            FactSlot("system.health", Location("room", room_id="living")),
            candidate.producers,
            room_ids=candidate.rooms.room_ids,
            zone_ids=frozenset(),
        )


@settings(max_examples=20, derandomize=True)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
def test_system_health_declaration_is_independent_of_room_identity(room_id):
    definitions = _definitions(
        rooms=(Room(room_id, None, "Room", 0),),
        guest_stay_defaults=GuestStayDefaults((room_id,)),
    )
    candidate = _stage(definitions)
    assert (
        "system.health",
        Location("casa"),
        "layer6.system_health",
    ) in {
        (claim.fact_type, claim.where, claim.owner_id) for claim in candidate.producers.event_claims
    }


def test_person_sensor_actuator_and_recovery_share_one_staged_generation():
    channel = ActuatorChannel("on_off", "binary", "binary_state_v1", "ha_binary_v1")
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="living"),
        channels=(channel,),
        power_recovery_policy="reconcile",
    )
    core = CoreChannelBinding(
        "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
    )
    definitions = _definitions(
        persons=(Person("p1", "resident", None),),
        sensors=(_sensor(observation="observed"),),
        actuators=(actuator,),
    )
    snapshot = _snapshot(
        person_sources=(HAPersonSource("p1", "person.alex", 1),),
        actuator_entity_names={"light.lamp": "Lamp"},
    )
    candidate = _stage(definitions, snapshot, (core,))
    assert candidate.fusions.evaluation_order == ("presence.household",)
    assert len(candidate.sensors.sensors) == 2
    assert candidate.person_producers.initial_unavailable_claim is None
    assert {
        (member.kind, member.member_key) for member in candidate.recovery.observation_set.members
    } == {("sensor", "status"), ("actuator_channel", "lamp/on_off")}
    assert len(candidate.recovery.active_channels) == 1
    assert {
        (declaration.fact_type, declaration.where)
        for declaration in candidate.producers.event_claims
    } == {
        ("actuator.manual_control", Location("room", room_id="living")),
        ("manual_hold.lifecycle", Location("room", room_id="living")),
        ("system.health", Location("casa")),
    }
    assert (
        "actuator.channel_state.317be802d521e428c45cc93834d1ef801e855c7ca4edaf1e2404a262276d71de",
        Location("room", room_id="living"),
        "layer0.channel_observation",
    ) in {
        (claim.fact_type, claim.where, claim.owner_id) for claim in candidate.producers.state_claims
    }


def test_candidate_rejects_admin_household_claim_without_partial_result():
    with pytest.raises(ValueError, match="core-derived"):
        _stage(
            _definitions(
                sensors=(replace(_sensor("household.guest_stay"), where=Location("casa")),)
            )
        )


def test_candidate_rejects_admin_fusion_household_claim():
    rule = FusionRule(
        "guest_override",
        (FactRef("household.planned_absence", Location("casa")),),
        DirectStrategy(),
        "household.guest_stay",
        Location("casa"),
    )
    with pytest.raises(ValueError, match="core-derived"):
        _stage(_definitions(fusions=(rule,)))


def test_candidate_rejects_missing_ha_person_source():
    with pytest.raises(ValueError, match="absent"):
        _stage(_definitions(persons=(Person("p1", "resident", None),)))


def test_fusion_cannot_relabel_structured_core_declared_context():
    rule = FusionRule(
        "context_copy",
        (FactRef("household.guest_stay", Location("casa")),),
        DirectStrategy(),
        "lab.guest_context",
        Location("casa"),
    )
    with pytest.raises(ValueError, match="structured input"):
        _stage(_definitions(fusions=(rule,)))


@given(st.integers(min_value=0, max_value=6))
def test_tracked_resident_count_controls_core_household_rule(count):
    ids = tuple(f"p{index}" for index in range(count))
    definitions = _definitions(
        persons=tuple(Person(person_id, "resident", None) for person_id in ids)
    )
    snapshot = _snapshot(
        person_sources=tuple(
            HAPersonSource(person_id, f"person.member_{index}", 1)
            for index, person_id in enumerate(ids)
        )
    )
    candidate = _stage(definitions, snapshot)
    assert len(candidate.sensors.sensors) == count
    assert len(candidate.fusions.rules) == int(count > 0)
    assert (candidate.person_producers.initial_unavailable_claim is not None) is (count == 0)


def _chain(length):
    where = Location("room", room_id="living")
    previous = "lab.status"
    rules = []
    for index in range(length):
        output = f"lab.derived_{index}"
        rules.append(
            FusionRule(f"f{index}", (FactRef(previous, where),), DirectStrategy(), output, where)
        )
        previous = output
    return tuple(rules)


def test_layer2_impact_propagates_changed_sensor_through_fusion_dag():
    sensor = _sensor()
    rules = _chain(2)
    active = _stage(_definitions(sensors=(sensor,), fusions=rules))
    candidate = _stage(_definitions(sensors=(replace(sensor, reliability=0.5),), fusions=rules))
    impact = compare_layer2_candidates(active, candidate)
    where = Location("room", room_id="living")
    assert impact.directly_impacted == frozenset({("sensor", "status")})
    assert impact.impacted_fusions == frozenset({"f0", "f1"})
    assert impact.force_rewrite_keys == frozenset(
        state_identity_key(fact_type, where)
        for fact_type in ("lab.status", "lab.derived_0", "lab.derived_1")
    )
    assert impact.terminal_unavailable_keys == frozenset()


def test_layer2_impact_ignores_display_change_and_marks_removed_claims_terminal():
    sensor = _sensor()
    active = _stage(_definitions(sensors=(sensor,), fusions=_chain(1)))
    renamed = _stage(
        _definitions(sensors=(replace(sensor, display_name="Status"),), fusions=_chain(1))
    )
    unchanged = compare_layer2_candidates(active, renamed)
    assert unchanged.directly_impacted == frozenset()
    assert unchanged.impacted_fusions == frozenset()
    assert unchanged.force_rewrite_keys == frozenset()
    removed = compare_layer2_candidates(active, _stage())
    where = Location("room", room_id="living")
    assert removed.terminal_unavailable_keys == frozenset(
        {state_identity_key("lab.status", where), state_identity_key("lab.derived_0", where)}
    )
    assert removed.impacted_fusions == frozenset({"f0"})


def test_layer2_impact_marks_direct_fusion_change_without_sensor_change():
    sensor = _sensor()
    original = _chain(1)[0]
    active = _stage(_definitions(sensors=(sensor,), fusions=(original,)))
    changed = replace(original, strategy=PrecedenceStrategy())
    candidate = _stage(_definitions(sensors=(sensor,), fusions=(changed,)))
    impact = compare_layer2_candidates(active, candidate)
    assert impact.directly_impacted == frozenset({("fusion", "f0")})
    assert impact.impacted_fusions == frozenset({"f0"})
    assert impact.force_rewrite_keys == frozenset(
        {state_identity_key("lab.derived_0", Location("room", room_id="living"))}
    )


def test_layer2_impact_bootstrap_and_zero_tracked_presence_handoff():
    empty = _stage()
    bootstrap = compare_layer2_candidates(None, empty)
    assert bootstrap.emit_initial_unavailable_presence
    assert bootstrap.directly_impacted == frozenset(
        {
            ("core", "layer2.household.guest_stay"),
            ("core", "layer2.household.planned_absence"),
            ("core", "layer2.presence_household.untracked"),
        }
    )
    tracked = _stage(
        _definitions(persons=(Person("p1", "resident", None),)),
        _snapshot(person_sources=(HAPersonSource("p1", "person.alex", 1),)),
    )
    later = compare_layer2_candidates(empty, tracked)
    assert not later.emit_initial_unavailable_presence
    assert ("fusion", "presence.household") in later.directly_impacted
    assert (
        state_identity_key("presence.household", Location("casa"))
        not in later.terminal_unavailable_keys
    )
    reverse = compare_layer2_candidates(tracked, empty)
    assert reverse.emit_initial_unavailable_presence
    assert (
        state_identity_key("presence.household", Location("casa"))
        not in reverse.terminal_unavailable_keys
    )


def test_layer2_impact_replaced_claim_has_no_terminal_and_actuator_delta_is_separate():
    sensor = _sensor()
    channel = ActuatorChannel("on_off", "binary", "binary_state_v1", "ha_binary_v1")
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="living"),
        channels=(channel,),
        power_recovery_policy="reconcile",
    )
    core = CoreChannelBinding(
        "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
    )
    snapshot = _snapshot(actuator_entity_names={"light.lamp": "Lamp"})
    active = _stage(_definitions(sensors=(sensor,), actuators=(actuator,)), snapshot, (core,))
    replacement_input = stage_sensor_input(
        StagedSensorRead("replacement", StateReadBinding("binary_sensor.replacement")),
        stage_mapping_interpretation({"on": True}, default=False),
    )
    replacement = replace(sensor, sensor_input=replacement_input)
    candidate = _stage(
        _definitions(
            sensors=(replacement,),
            actuators=(replace(actuator, power_recovery_policy="never"),),
        ),
        snapshot,
        (core,),
    )
    impact = compare_layer2_candidates(active, candidate)
    assert impact.directly_impacted == frozenset({("sensor", "status"), ("sensor", "replacement")})
    assert impact.terminal_unavailable_keys == frozenset()
    assert impact.changed_actuators == frozenset({"lamp"})


@given(st.integers(min_value=0, max_value=5))
def test_property_layer2_impact_reaches_every_current_cycle_descendant(length):
    sensor = _sensor()
    rules = _chain(length)
    active = _stage(_definitions(sensors=(sensor,), fusions=rules))
    candidate = _stage(_definitions(sensors=(replace(sensor, reliability=0.7),), fusions=rules))
    impact = compare_layer2_candidates(active, candidate)
    assert impact.impacted_fusions == frozenset(rule.fusion_id for rule in rules)
    assert len(impact.force_rewrite_keys) == length + 1
    plan = plan_layer2_cutover(active, candidate)
    assert plan.previous_cycle_declarations == ()
    assert plan.reset_fusion_ids == impact.impacted_fusions
    assert plan.retain_fusion_ids == frozenset()
    assert len(plan.force_rewrite_keys) == length + 1


def test_layer2_cutover_declares_self_memory_and_invalidates_only_impacted_key():
    where = Location("room", room_id="living")
    rule = FusionRule(
        "memory",
        (FactRef("lab.status", where), FactRef("lab.memory", where, True)),
        FormulaStrategy("test.memory"),
        "lab.memory",
        where,
    )
    formulas = CoreFormulaRegistry()
    formulas.register(
        RegisteredFormula(
            "test.memory",
            "1",
            1,
            "inherit_input",
            lambda configuration: configuration,
            lambda _compiled, _partial: FactValueContract("boolean"),
            lambda _rule, _strategy, compiled, _inputs, _topology: ResolvedFormulaPlan(
                compiled, FactValueContract("boolean"), frozenset({1}), "first_input"
            ),
            lambda _facts, _compiled: None,
        )
    )
    formulas.freeze()
    sensor = _sensor()
    definitions = _definitions(sensors=(sensor,), fusions=(rule,))
    active = _stage(definitions, formulas=formulas)
    unchanged = _stage(definitions, formulas=formulas)
    retained = plan_layer2_cutover(active, unchanged)
    memory_key = state_identity_key("lab.memory", where)
    assert retained.previous_cycle_declarations == (memory_key,)
    assert retained.invalidated_previous_keys == frozenset()
    assert retained.retain_fusion_ids == frozenset({"memory"})
    assert retained.cancel_old_fusion_ids == frozenset()
    changed = _stage(
        _definitions(sensors=(replace(sensor, reliability=0.5),), fusions=(rule,)),
        formulas=formulas,
    )
    reset = plan_layer2_cutover(active, changed)
    assert reset.invalidated_previous_keys == frozenset({memory_key})
    assert reset.reset_fusion_ids == frozenset({"memory"})
    assert reset.cancel_old_fusion_ids == frozenset({"memory"})
    removed = plan_layer2_cutover(active, _stage(_definitions(sensors=(sensor,))))
    assert removed.previous_cycle_declarations == ()
    assert removed.invalidated_previous_keys == frozenset({memory_key})
    assert removed.cancel_old_fusion_ids == frozenset({"memory"})


def test_definition_fingerprint_records_display_edit_without_semantic_reset():
    sensor = _sensor()
    baseline = _stage(_definitions(sensors=(sensor,)))
    changed = _stage(_definitions(sensors=(replace(sensor, display_name="Status"),)))
    assert baseline.definition_fingerprint != changed.definition_fingerprint
    assert baseline.sensors.semantic_fingerprints == changed.sensors.semantic_fingerprints
    assert baseline.fusions.semantic_fingerprints == changed.fusions.semantic_fingerprints
    first_area = _stage(_definitions(), _snapshot(area_names={"unused": "North"}))
    second_area = _stage(_definitions(), _snapshot(area_names={"unused": "South"}))
    assert first_area.definition_fingerprint == second_area.definition_fingerprint


def test_definition_fingerprint_requires_both_validated_inputs():
    definitions = _definitions()
    candidate = _stage(definitions)
    with pytest.raises(TypeError, match="validated definitions"):
        canonical_registry_definition(object(), candidate)
    with pytest.raises(TypeError, match="validated definitions"):
        canonical_registry_definition(definitions, object())


def test_definition_fingerprint_includes_resolved_core_person_membership():
    definitions = _definitions(persons=(Person("p1", "resident", None),))
    untracked = _stage(
        definitions, _snapshot(person_sources=(HAPersonSource("p1", "person.alex", 0),))
    )
    tracked = _stage(
        definitions, _snapshot(person_sources=(HAPersonSource("p1", "person.alex", 1),))
    )
    assert untracked.definition_fingerprint != tracked.definition_fingerprint
    assert untracked.fusions.semantic_fingerprints != tracked.fusions.semantic_fingerprints


def test_definition_fingerprint_canonicalizes_quorum_weight_mapping_order():
    first_sensor = _sensor()
    second_read = stage_sensor_input(
        StagedSensorRead("other", StateReadBinding("binary_sensor.other")),
        stage_mapping_interpretation({"on": True}, default=False),
    )
    second_sensor = replace(first_sensor, sensor_input=second_read, fact_type="lab.other")
    where = Location("room", room_id="living")
    left = FactRef("lab.status", where)
    right = FactRef("lab.other", where)

    def rule(weights):
        return FusionRule(
            "vote",
            (left, right),
            WeightedQuorumStrategy(weights),
            "lab.vote",
            Location("casa"),
        )

    definitions = _definitions(sensors=(first_sensor, second_sensor))
    forward = _stage(replace(definitions, fusions=(rule({left: 1.0, right: 2.0}),)))
    backward = _stage(replace(definitions, fusions=(rule({right: 2.0, left: 1.0}),)))
    assert forward.definition_fingerprint == backward.definition_fingerprint


@given(st.integers(min_value=0, max_value=5))
def test_property_ha_person_snapshot_order_does_not_change_definition_fingerprint(count):
    persons = tuple(Person(f"p{index}", "resident", None) for index in range(count))
    sources = tuple(
        HAPersonSource(f"p{index}", f"person.member_{index}", 1) for index in range(count)
    )
    definitions = _definitions(persons=persons)
    forward = _stage(definitions, _snapshot(person_sources=sources))
    backward = _stage(definitions, _snapshot(person_sources=tuple(reversed(sources))))
    assert forward.definition_fingerprint == backward.definition_fingerprint
