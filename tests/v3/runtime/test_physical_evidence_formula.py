"""Closed physical-evidence configuration compilation before Fusion binding."""

from dataclasses import FrozenInstanceError, replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.formula_registry import (
    CategoricalFormulaResult,
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaPlan,
    StagedFormulaInput,
    evaluate_formula_result,
)
from custom_components.heima.v3.runtime.formula_topology_view import (
    freeze_formula_topology,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    FactRef,
    FormulaStrategy,
    FusionRule,
    Stability,
)
from custom_components.heima.v3.runtime.physical_evidence_formula import (
    PhysicalEvidenceBinding,
    PhysicalEvidenceWeightedConfig,
    ResolvedPhysicalEvidenceBinding,
    ResolvedPhysicalEvidencePlan,
    compile_physical_evidence_configuration,
    compute_physical_evidence,
    declare_physical_evidence_output,
    register_physical_evidence_formula,
    validate_physical_evidence_binding,
)
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from tests.v3.support.room_builders import stage_test_rooms

_ROOM = Location("room", room_id="living")
_CASA = Location("casa")
_ROOMS = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
_TOPOLOGY = freeze_formula_topology(stage_topology((), rooms=_ROOMS))


def _payload():
    return {
        "bindings": [
            {
                "input_index": 0,
                "role": "primary",
                "true_weight": 2.0,
                "false_weight": 1.0,
                "required_for_false": True,
            },
            {
                "input_index": 1,
                "role": "supporting",
                "true_weight": 1.0,
                "false_weight": 0.0,
                "required_for_false": False,
            },
        ],
        "true_threshold": 2.5,
        "false_threshold": 1.0,
    }


def _binding_case(*, where=_ROOM, stability=None, count=2, threshold=1.5):
    payload = _payload()
    payload["bindings"] = payload["bindings"][:count]
    payload["true_threshold"] = threshold
    compiled = compile_physical_evidence_configuration(payload)
    rule = FusionRule(
        "room_occupancy.living" if where == _ROOM else "physical",
        (
            *(FactRef(f"occupancy.evidence.motion.s{index}", where) for index in range(count)),
            *((FactRef("occupancy.physical", where, True),) if where == _ROOM else ()),
        ),
        FormulaStrategy("physical_evidence.weighted_evidence", payload),
        "occupancy.physical",
        where,
        stability,
    )
    inputs = tuple(
        StagedFormulaInput(
            FactValueContract("boolean"),
            "sensor",
            f"s{index}",
            "immediate" if index == 0 else "corroborating",
            f"group{index}",
        )
        for index in range(count)
    )
    if where == _ROOM:
        inputs += (StagedFormulaInput(FactValueContract("boolean"), "fusion", rule.fusion_id),)
    return rule, compiled, inputs


def test_registered_physical_formula_resolves_exact_sensor_profiles():
    registry = CoreFormulaRegistry()
    register_physical_evidence_formula(registry)
    formula = registry.freeze()["physical_evidence.weighted_evidence"]
    assert formula.min_inputs == 1 and formula.confidence_mode == "categorical"
    rule, compiled, inputs = _binding_case()
    assert declare_physical_evidence_output(
        compiled, (inputs[0].contract, inputs[1].contract)
    ) == FactValueContract("boolean")
    plan = formula.validate_binding(rule, rule.strategy, compiled, inputs, _TOPOLOGY)
    assert isinstance(plan.configuration, ResolvedPhysicalEvidencePlan)
    assert tuple(item.admission for item in plan.configuration.bindings) == (
        "immediate",
        "corroborating",
    )
    assert tuple(item.correlation_group for item in plan.configuration.bindings) == (
        "group0",
        "group1",
    )
    assert plan.output_contract == FactValueContract("boolean")
    casa_rule, casa_compiled, casa_inputs = _binding_case(where=_CASA)
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(
            casa_rule, casa_rule.strategy, casa_compiled, casa_inputs, _TOPOLOGY
        )
    assert (caught.value.code, caught.value.field_path) == ("conflict", "/where")


def test_room_physical_formula_rejects_non_generated_id():
    rule, compiled, inputs = _binding_case()
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(
            replace(rule, fusion_id="admin"), rule.strategy, compiled, inputs, _TOPOLOGY
        )
    assert (caught.value.code, caught.value.field_path, caught.value.params) == (
        "conflict",
        "/where",
        {},
    )


_ZONE = Location("zone", zone_id="ground")


def _moved(rule, index, where):
    refs = list(rule.inputs)
    refs[index] = FactRef(refs[index].fact_type, where)
    return FusionRule(rule.fusion_id, tuple(refs), rule.strategy, rule.produces, rule.where)


def _renamed(rule, index, fact_type):
    refs = list(rule.inputs)
    refs[index] = FactRef(fact_type, refs[index].where)
    return FusionRule(rule.fusion_id, tuple(refs), rule.strategy, rule.produces, rule.where)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (
            lambda rule, inputs: (rule, inputs[:1]),
            ("conflict", "/configuration/bindings"),
        ),
        (
            lambda rule, inputs: (
                rule,
                (StagedFormulaInput(inputs[0].contract, "fusion", "s0"), inputs[1], inputs[2]),
            ),
            ("invalid_value", "/inputs/0"),
        ),
        (
            lambda rule, inputs: (
                rule,
                (StagedFormulaInput(inputs[0].contract, "sensor", "s0"), inputs[1], inputs[2]),
            ),
            ("invalid_value", "/inputs/0"),
        ),
        (
            lambda rule, inputs: (
                rule,
                (
                    StagedFormulaInput(
                        FactValueContract("numeric", canonical_unit="1"),
                        "sensor",
                        "s0",
                        "immediate",
                        "group0",
                    ),
                    inputs[1],
                    inputs[2],
                ),
            ),
            ("invalid_value", "/inputs/0"),
        ),
        (
            lambda rule, inputs: (
                FusionRule(
                    rule.fusion_id,
                    (
                        FactRef("occupancy.evidence.motion.wrong", _ROOM),
                        *rule.inputs[1:],
                    ),
                    rule.strategy,
                    rule.produces,
                    rule.where,
                ),
                inputs,
            ),
            ("invalid_value", "/inputs/0"),
        ),
        (
            lambda rule, inputs: (
                FusionRule(
                    rule.fusion_id,
                    (FactRef(rule.inputs[0].fact_type, _ROOM, True), *rule.inputs[1:]),
                    rule.strategy,
                    rule.produces,
                    rule.where,
                ),
                inputs,
            ),
            ("invalid_value", "/inputs/0"),
        ),
        (
            lambda rule, inputs: (
                FusionRule(
                    rule.fusion_id,
                    rule.inputs,
                    rule.strategy,
                    "occupancy.other",
                    rule.where,
                ),
                inputs,
            ),
            ("invalid_value", "/produces"),
        ),
        (
            lambda rule, inputs: (
                FusionRule(
                    rule.fusion_id,
                    rule.inputs,
                    rule.strategy,
                    rule.produces,
                    _ROOM,
                    rule.stability,
                ),
                inputs,
            ),
            None,
        ),
        (
            lambda rule, inputs: (_moved(rule, 1, _CASA), inputs),
            ("invalid_value", "/inputs/1"),
        ),
        (
            lambda rule, inputs: (
                _renamed(rule, 1, "occupancy.evidence.motion.s1.x"),
                inputs,
            ),
            ("invalid_value", "/inputs/1"),
        ),
        (
            lambda rule, inputs: (
                _renamed(rule, 1, "other.evidence.motion.s1"),
                inputs,
            ),
            ("invalid_value", "/inputs/1"),
        ),
        (
            lambda rule, inputs: (
                _renamed(rule, 1, "occupancy.other.motion.s1"),
                inputs,
            ),
            ("invalid_value", "/inputs/1"),
        ),
        (
            lambda rule, inputs: (
                FusionRule(rule.fusion_id, rule.inputs, rule.strategy, rule.produces, _ZONE),
                inputs,
            ),
            ("invalid_value", "/where"),
        ),
    ],
)
def test_binding_rejects_nonhomogeneous_or_unprofiled_sources(change, message):
    rule, compiled, inputs = _binding_case()
    altered_rule, altered_inputs = change(rule, inputs)
    if message is None:
        validate_physical_evidence_binding(
            altered_rule, altered_rule.strategy, compiled, altered_inputs, _TOPOLOGY
        )
        return
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(
            altered_rule, altered_rule.strategy, compiled, altered_inputs, _TOPOLOGY
        )
    assert (caught.value.code, caught.value.field_path) == message


def test_binding_indices_and_instant_corroborating_threshold():
    rule, compiled, inputs = _binding_case(count=1, threshold=1.0)
    corroborating = (
        StagedFormulaInput(FactValueContract("boolean"), "sensor", "s0", "corroborating", "g"),
        inputs[-1],
    )
    with pytest.raises(ValueError, match="One corroborating group"):
        validate_physical_evidence_binding(rule, rule.strategy, compiled, corroborating, _TOPOLOGY)
    delayed_rule, _, _ = _binding_case(
        count=1, threshold=1.0, stability=Stability(to_true=Window(5))
    )
    assert (
        validate_physical_evidence_binding(
            delayed_rule, delayed_rule.strategy, compiled, corroborating, _TOPOLOGY
        ).output_contract.kind
        == "boolean"
    )
    missing_index = PhysicalEvidenceWeightedConfig(
        (PhysicalEvidenceBinding(1, "primary", 2.0, 1.0, True),), 1.0, 1.0
    )
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(rule, rule.strategy, missing_index, inputs, _TOPOLOGY)
    assert (caught.value.code, caught.value.field_path, caught.value.params) == (
        "out_of_range",
        "/configuration/bindings/0/input_index",
        {"min": 0, "max": 0},
    )


@pytest.mark.spec("CA4-204/S19")
def test_room_requires_unbound_last_self_input():
    rule, compiled, inputs = _binding_case()
    without_self = replace(rule, inputs=rule.inputs[:-1])
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(
            without_self, without_self.strategy, compiled, inputs[:-1], _TOPOLOGY
        )
    assert caught.value.field_path == "/inputs"
    bound_self = replace(
        compiled,
        bindings=(compiled.bindings[0], replace(compiled.bindings[1], input_index=2)),
    )
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(rule, rule.strategy, bound_self, inputs, _TOPOLOGY)
    assert caught.value.field_path == "/configuration/bindings/1/input_index"


def test_sufficient_vacancy_needs_positive_false_weight():
    rule, compiled, inputs = _binding_case()
    sufficient = (
        *inputs[:1],
        replace(inputs[1], physical_evidence_vacancy="sufficient"),
        inputs[2],
    )
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(rule, rule.strategy, compiled, sufficient, _TOPOLOGY)
    assert (caught.value.code, caught.value.field_path) == (
        "out_of_range",
        "/configuration/bindings/1/false_weight",
    )


def test_one_group_cannot_mix_vacancy_profiles():
    rule, _, inputs = _binding_case()
    compiled = PhysicalEvidenceWeightedConfig(
        (
            PhysicalEvidenceBinding(0, "primary", 1.0, 1.0, True),
            PhysicalEvidenceBinding(1, "primary", 1.0, 1.0, True),
        ),
        1.0,
        1.0,
    )
    grouped = (
        replace(inputs[0], correlation_group="same"),
        replace(
            inputs[1],
            physical_evidence_admission="immediate",
            correlation_group="same",
            physical_evidence_vacancy="sufficient",
        ),
        inputs[2],
    )
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(rule, rule.strategy, compiled, grouped, _TOPOLOGY)
    assert (caught.value.code, caught.value.field_path) == ("conflict", "/configuration/bindings/1")


@given(
    st.sampled_from(("immediate", "corroborating")),
    st.text(alphabet="abcxyz", min_size=1, max_size=8),
)
@settings(max_examples=12)
def test_property_resolved_profile_matches_staged_input(admission, group):
    rule, compiled, inputs = _binding_case(count=1, threshold=1.0)
    source = StagedFormulaInput(FactValueContract("boolean"), "sensor", "s0", admission, group)
    if admission == "corroborating":
        with pytest.raises(ValueError, match="corroborating group"):
            validate_physical_evidence_binding(
                rule, rule.strategy, compiled, (source, inputs[-1]), _TOPOLOGY
            )
    else:
        plan = validate_physical_evidence_binding(
            rule, rule.strategy, compiled, (source, inputs[-1]), _TOPOLOGY
        )
        assert plan.configuration.bindings[0].admission == admission
        assert plan.configuration.bindings[0].correlation_group == group


def test_compiles_detached_exact_configuration():
    payload = _payload()
    compiled = compile_physical_evidence_configuration(payload)
    assert type(compiled) is PhysicalEvidenceWeightedConfig
    assert compiled == PhysicalEvidenceWeightedConfig(
        (
            PhysicalEvidenceBinding(0, "primary", 2.0, 1.0, True),
            PhysicalEvidenceBinding(1, "supporting", 1.0, 0.0, False),
        ),
        2.5,
        1.0,
    )
    payload["bindings"][0]["true_weight"] = 99
    assert compiled.bindings[0].true_weight == 2.0
    with pytest.raises(FrozenInstanceError):
        compiled.true_threshold = 1.0


def _bindings_update(position, **changes):
    return lambda item: item["bindings"][position].update(**changes)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda item: item.update(extra=1), ("required", "/configuration", {})),
        (
            lambda item: item.update(bindings=[]),
            ("required", "/configuration/bindings", {}),
        ),
        (
            lambda item: item.update(bindings=[1]),
            ("required", "/configuration/bindings/0", {}),
        ),
        (_bindings_update(1, extra=1), ("required", "/configuration/bindings/1", {})),
        (
            _bindings_update(1, input_index=0),
            ("duplicate", "/configuration/bindings/1/input_index", {}),
        ),
        (
            _bindings_update(0, input_index=True),
            ("invalid_type", "/configuration/bindings/0/input_index", {}),
        ),
        (
            _bindings_update(1, input_index=-1),
            ("out_of_range", "/configuration/bindings/1/input_index", {"min": 0}),
        ),
        (
            _bindings_update(0, role="observer"),
            ("invalid_value", "/configuration/bindings/0/role", {}),
        ),
        (
            _bindings_update(1, role=7),
            ("invalid_value", "/configuration/bindings/1/role", {}),
        ),
        (
            _bindings_update(0, required_for_false=1),
            ("invalid_type", "/configuration/bindings/0/required_for_false", {}),
        ),
        (
            _bindings_update(0, true_weight=0),
            ("out_of_range", "/configuration/bindings/0/true_weight", {"min": 0}),
        ),
        (
            _bindings_update(1, true_weight="x"),
            ("invalid_type", "/configuration/bindings/1/true_weight", {}),
        ),
        (
            _bindings_update(0, false_weight=-1),
            ("out_of_range", "/configuration/bindings/0/false_weight", {"min": 0}),
        ),
        (
            _bindings_update(0, false_weight=0),
            ("out_of_range", "/configuration/bindings/0/false_weight", {"min": 0}),
        ),
        (
            _bindings_update(1, false_weight=10**400),
            ("out_of_range", "/configuration/bindings/1/false_weight", {}),
        ),
        (
            lambda item: item.update(true_threshold=True),
            ("invalid_type", "/configuration/true_threshold", {}),
        ),
        (
            lambda item: item.update(true_threshold=0),
            ("out_of_range", "/configuration/true_threshold", {"min": 0}),
        ),
        (
            lambda item: item.update(true_threshold=3.1),
            ("out_of_range", "/configuration/true_threshold", {"max": 3.0}),
        ),
        (
            lambda item: item.update(false_threshold=0),
            ("out_of_range", "/configuration/false_threshold", {"min": 0}),
        ),
        (
            lambda item: item.update(false_threshold=1.1),
            ("out_of_range", "/configuration/false_threshold", {"max": 1.0}),
        ),
        (
            lambda item: (
                item["bindings"][0].update(true_weight=1e308),
                item["bindings"][1].update(true_weight=1e308),
                item.update(true_threshold=1e308),
            ),
            ("out_of_range", "/configuration/bindings", {}),
        ),
    ],
)
def test_rejects_invalid_shape_and_bounds(change, expected):
    payload = _payload()
    change(payload)
    with pytest.raises(StagingFailure) as caught:
        compile_physical_evidence_configuration(payload)
    assert (caught.value.code, caught.value.field_path, caught.value.params) == expected


@settings(max_examples=20)
@given(st.floats(min_value=0.01, max_value=100, allow_nan=False, allow_infinity=False))
def test_property_positive_single_weight_accepts_equal_threshold(weight):
    payload = _payload()
    payload["bindings"] = [payload["bindings"][0]]
    payload["bindings"][0]["true_weight"] = weight
    payload["true_threshold"] = weight
    compiled = compile_physical_evidence_configuration(payload)
    assert compiled.true_threshold == compiled.bindings[0].true_weight


def _fact(value, confidence=1.0, evidence=None):
    return build_house_fact(
        fact_type="occupancy.evidence.motion.s",
        value=value if confidence is not None else None,
        where=Location("room", room_id="living"),
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=confidence,
        available=confidence is not None,
        evidence=evidence or {},
    ).fact


def _plan(*groups, true_threshold=1.5, false_threshold=1.0, required=()):
    return ResolvedPhysicalEvidencePlan(
        tuple(
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(
                    index,
                    "primary" if index == 0 else "supporting",
                    1.0,
                    1.0,
                    group in required,
                ),
                "immediate" if index == 0 else "corroborating",
                group,
            )
            for index, group in enumerate(groups)
        ),
        true_threshold,
        false_threshold,
    )


def _continuing_plan(*, sufficient=True, grouped=False):
    groups = ("a", "a") if grouped else ("a", "b")
    return ResolvedPhysicalEvidencePlan(
        (
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(0, "primary", 1.0, 1.0, True),
                "immediate",
                groups[0],
                "sufficient" if sufficient else "required",
            ),
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(1, "supporting", 0.5, 1.0, True),
                "corroborating",
                groups[1],
                "required",
            ),
        ),
        1.0,
        1.0,
        2,
    )


@pytest.mark.spec("CA4-204/S1")
def test_sufficient_false_concludes_without_required_camera():
    result = compute_physical_evidence(
        (_fact(False), _fact(None, None), _fact(False)), _continuing_plan()
    )
    assert result == CategoricalFormulaResult(False, 1.0, 1.0)


@pytest.mark.spec("CA4-204/S2")
def test_immediate_true_after_vacancy_is_available_presence():
    plan = _continuing_plan()
    vacancy = compute_physical_evidence((_fact(False), _fact(None, None), _fact(False)), plan)
    entry = compute_physical_evidence((_fact(True), _fact(None, None), _fact(False)), plan)
    assert vacancy.value is False and entry.value is True
    assert not vacancy.continued and not entry.continued


@pytest.mark.spec("CA4-204/S3")
def test_opposing_votes_continue_true_with_agreeing_support():
    result = compute_physical_evidence((_fact(False), _fact(True), _fact(True)), _continuing_plan())
    assert result == CategoricalFormulaResult(True, 0.5, 1.5, True)
    assert result.support / result.total == pytest.approx(1 / 3)


@pytest.mark.spec("CA4-204/S4")
def test_opposing_votes_continue_false():
    result = compute_physical_evidence(
        (_fact(False), _fact(True), _fact(False)), _continuing_plan()
    )
    assert result == CategoricalFormulaResult(False, 1.0, 1.5, True)


@pytest.mark.spec("CA4-204/S5")
def test_sufficient_false_can_start_exit_dwell_from_true():
    result = compute_physical_evidence(
        (_fact(False), _fact(None, None), _fact(True)), _continuing_plan()
    )
    assert result.value is False and not result.continued


@pytest.mark.spec("CA4-204/S6")
def test_both_false_conclude_vacancy():
    result = compute_physical_evidence(
        (_fact(False), _fact(False), _fact(True)), _continuing_plan()
    )
    assert result == CategoricalFormulaResult(False, 2.0, 2.0)


@pytest.mark.spec("CA4-204/S7")
def test_no_retained_vote_cannot_continue():
    assert (
        compute_physical_evidence(
            (_fact(None, None), _fact(None, None), _fact(True)), _continuing_plan()
        )
        is None
    )


@pytest.mark.spec("CA4-204/S8")
def test_required_only_false_continues_true_with_zero_support():
    result = compute_physical_evidence(
        (_fact(False), _fact(None, None), _fact(True)), _continuing_plan(sufficient=False)
    )
    assert result == CategoricalFormulaResult(True, 0.0, 1.0, True)


@pytest.mark.spec("CA4-204/S9")
def test_required_only_false_continues_false():
    result = compute_physical_evidence(
        (_fact(False), _fact(None, None), _fact(False)), _continuing_plan(sufficient=False)
    )
    assert result == CategoricalFormulaResult(False, 1.0, 1.0, True)


@pytest.mark.spec("CA4-204/S10")
def test_first_cycle_shortcut_and_required_only_abstention():
    facts = (_fact(False), _fact(None, None), _fact(None, None))
    assert compute_physical_evidence(facts, _continuing_plan()).value is False
    assert compute_physical_evidence(facts, _continuing_plan(sufficient=False)) is None


@pytest.mark.spec("CA4-204/S11")
def test_preserved_previous_room_value_continues_until_impact_resets_it():
    physical = build_house_fact(
        fact_type="occupancy.physical",
        value=True,
        where=_ROOM,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("analyzer", "room_occupancy.living", correlation_id="cycle"),
        confidence=1.0,
    ).fact
    key = fact_identity_key(physical)
    owner = PreviousCycleOwner((key,))
    owner.seal(1, "2026-01-01T00:00:00.000000+00:00", ((key, physical),))
    owner.activate((key,), frozenset())
    previous = owner.snapshot().read(key)
    assert previous is physical
    result = compute_physical_evidence(
        (_fact(False), _fact(None, None), previous), _continuing_plan(sufficient=False)
    )
    assert result.value is True and result.continued
    owner.activate((key,), frozenset({key}))
    assert owner.snapshot().read(key) is None


@pytest.mark.spec("CA4-204/S13")
def test_conflicted_group_prevents_continuation():
    assert (
        compute_physical_evidence(
            (_fact(False), _fact(True), _fact(True)), _continuing_plan(grouped=True)
        )
        is None
    )


def test_conflict_blocks_continuation_with_another_retained_vote():
    plan = replace(
        _plan("shared", "shared", "other", true_threshold=2.0, required=("shared",)),
        self_input_index=3,
    )
    assert (
        compute_physical_evidence((_fact(False), _fact(True), _fact(False), _fact(True)), plan)
        is None
    )


def test_conflict_does_not_hide_later_immediate_true():
    plan = ResolvedPhysicalEvidencePlan(
        (
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(0, "supporting", 0.5, 1.0, True),
                "corroborating",
                "shared",
            ),
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(1, "supporting", 0.5, 1.0, True),
                "corroborating",
                "shared",
            ),
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(2, "primary", 1.0, 1.0, True),
                "immediate",
                "later",
            ),
        ),
        1.0,
        1.0,
    )
    assert compute_physical_evidence((_fact(False), _fact(True), _fact(True)), plan).value is True


def test_later_available_group_votes_after_first_unavailable():
    plan = _plan("first", "later", true_threshold=1.0)
    assert compute_physical_evidence((_fact(None, None), _fact(True)), plan).value is True


def test_required_false_path_accepts_exact_quorum_and_threshold():
    plan = _plan("a", "b", true_threshold=2.0, false_threshold=2.0, required=("a", "b"))
    assert compute_physical_evidence((_fact(False), _fact(False)), plan).value is False


@pytest.mark.spec("CA4-204/S20")
def test_immediate_true_wins_before_continuation():
    result = compute_physical_evidence(
        (_fact(True), _fact(None, None), _fact(False)), _continuing_plan()
    )
    assert result.value is True and not result.continued


@pytest.mark.spec("CA4-204/S14")
def test_casa_sufficient_false_is_blocked_by_room_or_person_true():
    plan = ResolvedPhysicalEvidencePlan(
        (
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(0, "primary", 1.0, 1.0, True),
                "immediate",
                "room:kitchen",
                "required",
            ),
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(1, "primary", 1.0, 1.0, True),
                "immediate",
                "casa:radar",
                "sufficient",
            ),
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(2, "supporting", 0.2, 1.0, True),
                "corroborating",
                "person:phone",
                "required",
            ),
        ),
        1.0,
        1.0,
    )
    assert (
        compute_physical_evidence((_fact(False), _fact(False), _fact(None, None)), plan).value
        is False
    )
    assert (
        compute_physical_evidence((_fact(True), _fact(False), _fact(None, None)), plan).value
        is True
    )
    assert compute_physical_evidence((_fact(False), _fact(False), _fact(True)), plan) is None


@pytest.mark.spec("CA4-204/S15")
def test_casa_treats_continued_room_as_available_true_vote():
    plan = _plan("room", "casa", true_threshold=1.0)
    result = compute_physical_evidence(
        (_fact(True, evidence={"continued": True}), _fact(False)), plan
    )
    assert result.value is True and not result.continued


def test_immediate_primary_with_zero_confidence_still_returns_true():
    result = compute_physical_evidence((_fact(True, 0.0),), _plan("g", true_threshold=1.0))
    assert result.value is True
    assert (result.support, result.total) == (0.0, 1.0)


def test_correlated_siblings_count_once_and_conflict_discards_group():
    plan = _plan("same", "same", "other", true_threshold=1.5)
    same = compute_physical_evidence((_fact(True, 0.4), _fact(True, 0.8), _fact(True, 0.9)), plan)
    assert same.value is True and same.support == pytest.approx(1.7) and same.total == 2.0
    conflict = compute_physical_evidence((_fact(True), _fact(False), _fact(True, 0.9)), plan)
    assert conflict is None


def test_false_requires_each_group_and_total_counts_all_retained_votes():
    plan = _plan("required", "other", true_threshold=2.0, required=("required",))
    assert compute_physical_evidence((_fact(None, None), _fact(False)), plan) is None
    result = compute_physical_evidence((_fact(False), _fact(False, 0.5)), plan)
    assert (result.value, result.support, result.total) == (False, 1.5, 2.0)


def test_immediate_true_total_includes_opposing_retained_vote():
    plan = _plan("primary", "opponent", true_threshold=2.0)
    result = compute_physical_evidence((_fact(True, 0.2), _fact(False)), plan)
    assert (result.value, result.support, result.total) == (True, 0.2, 2.0)


def test_available_non_boolean_is_formula_contract_violation():
    contract = FactValueContract("boolean")
    formula = RegisteredFormula(
        "physical_evidence.weighted_evidence",
        "1",
        1,
        "categorical",
        compile_physical_evidence_configuration,
        lambda _compiled, _partial: contract,
        lambda _rule, _strategy, plan, _inputs, _topology: ResolvedFormulaPlan(plan, contract),
        compute_physical_evidence,
    )
    result = evaluate_formula_result(
        formula,
        (_fact("yes"),),
        ResolvedFormulaPlan(_plan("g", true_threshold=1.0), contract),
    )
    assert not result.available and result.contract_violation


def _corroborating(weights, threshold, groups=None, stability=None):
    payload = {
        "bindings": [
            {
                "input_index": index,
                "role": "supporting",
                "true_weight": weight,
                "false_weight": 1.0,
                "required_for_false": False,
            }
            for index, weight in enumerate(weights)
        ],
        "true_threshold": threshold,
        "false_threshold": 1.0,
    }
    compiled = compile_physical_evidence_configuration(payload)
    rule = FusionRule(
        "room_occupancy.living",
        (
            *(
                FactRef(f"occupancy.evidence.motion.s{index}", _ROOM)
                for index in range(len(weights))
            ),
            FactRef("occupancy.physical", _ROOM, True),
        ),
        FormulaStrategy("physical_evidence.weighted_evidence", payload),
        "occupancy.physical",
        _ROOM,
        stability,
    )
    inputs = tuple(
        StagedFormulaInput(
            FactValueContract("boolean"),
            "sensor",
            f"s{index}",
            "corroborating",
            "g" if groups is None else groups[index],
        )
        for index in range(len(weights))
    )
    inputs += (StagedFormulaInput(FactValueContract("boolean"), "fusion", rule.fusion_id),)
    return lambda: validate_physical_evidence_binding(
        rule, rule.strategy, compiled, inputs, _TOPOLOGY
    )


@pytest.mark.parametrize(
    ("weights", "threshold", "groups", "stability", "rejected"),
    [
        ((1.0,), 1.0, None, None, True),
        ((0.6, 0.5), 0.55, None, None, True),
        ((0.5, 0.5), 0.9, ("g0", "g1"), None, False),
        ((1.0,), 1.0, None, Stability(to_false=Window(5)), True),
        ((1.0,), 1.0, None, Window(5), False),
        ((1.0,), 1.0, None, Stability(to_true=Window(5)), False),
    ],
)
def test_corroborating_group_weight_against_instant_threshold(
    weights, threshold, groups, stability, rejected
):
    validate = _corroborating(weights, threshold, groups, stability)
    if not rejected:
        validate()
        return
    with pytest.raises(StagingFailure) as caught:
        validate()
    assert caught.value.code == "conflict"
    assert caught.value.field_path == (
        "/configuration/bindings/1" if weights == (0.6, 0.5) else "/configuration/true_threshold"
    )


def test_staged_inputs_must_be_staged_formula_inputs():
    rule, compiled, inputs = _binding_case()
    with pytest.raises(StagingFailure) as caught:
        validate_physical_evidence_binding(
            rule, rule.strategy, compiled, (inputs[0], "x"), _TOPOLOGY
        )
    assert (caught.value.code, caught.value.field_path) == (
        "conflict",
        "/configuration/bindings",
    )


@pytest.mark.parametrize(
    ("second", "expected"),
    [
        (None, ("unsupported", "/inputs/1")),
        (
            FactValueContract("numeric", canonical_unit="1"),
            ("invalid_value", "/inputs/1/fact_type"),
        ),
    ],
)
def test_declare_names_the_offending_input(second, expected):
    _rule, compiled, _inputs = _binding_case()
    with pytest.raises(StagingFailure) as caught:
        declare_physical_evidence_output(compiled, (FactValueContract("boolean"), second))
    assert (caught.value.code, caught.value.field_path) == expected
