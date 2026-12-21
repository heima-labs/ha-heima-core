"""R2a: every Fusion staging check raises a typed StagingFailure with its payload pointer."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.formula_registry import (
    ResolvedFormulaPlan,
    freeze_formula_configuration,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    Stability,
    UnanimityStrategy,
    WeightedQuorumStrategy,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.person_producers import PersonProducerPlan
from custom_components.heima.v3.runtime.physical_evidence_formula import (
    PhysicalEvidenceWeightedConfig,
    declare_physical_evidence_output,
    validate_physical_evidence_binding,
)
from custom_components.heima.v3.runtime.producer_staging import StaticStateClaim
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_staging import stage_sensor_candidates
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import Zone, stage_zones
from tests.v3.runtime.test_fusion_staging import BED, HOUSE, LIVING, _formulas, _rule, _sensor
from tests.v3.runtime.test_r1d_error_contract import _SNAPSHOT, _apply, _first_start, _pointers
from tests.v3.support.room_builders import room_inputs, stage_test_rooms

_MOTION = FactRef("motion.seen", LIVING)
_DOOR = FactRef("door.open", BED)
_NUMERIC = FactValueContract("numeric", canonical_unit="°C")


def _failure(action, code, path, object_id=None, params=None):
    with pytest.raises(StagingFailure) as caught:
        action()
    failure = caught.value
    assert (failure.code, failure.field_path) == (code, path)
    if object_id is None:
        assert failure.owner_layer is None
    else:
        assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
            "layer2",
            "fusion_rule",
            object_id,
        )
    if params is not None:
        assert failure.params == params


def _candidate(*rules, formulas=None, topology=True, person_plan=None, claims=(), shared=True):
    rooms = stage_test_rooms(
        (Room("living", "living", "Living", 0), Room("bed", "bed", "Bedroom", 0)),
        ha_area_names={},
    )
    zones = stage_zones((Zone("ground", "Ground", frozenset({"living", "bed"})),), (), rooms=rooms)
    staged_topology = stage_topology((), rooms=rooms)
    sensors = stage_sensor_candidates(
        (_sensor("motion", "motion.seen", LIVING), _sensor("door", "door.open", BED)),
        rooms=rooms,
        zones=zones,
        topology=staged_topology,
    )
    other_rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    return stage_fusion_candidates(
        tuple(rules),
        sensors=sensors,
        rooms=rooms if shared else other_rooms,
        zones=zones,
        topology=staged_topology if topology is True else topology,
        formulas=formulas,
        person_plan=person_plan,
        core_context_claims=claims,
    )


def _broken(value, name, item):
    object.__setattr__(value, name, item)
    return value


def _formula_rule(fusion_id="f", inputs=(_MOTION,), produces="house.formula", where=HOUSE, **kw):
    return _rule(fusion_id, inputs, produces, where, FormulaStrategy("test.formula"), **kw)


def _plan(contract=FactValueContract("boolean"), **kw):
    return lambda _rule, _strategy, compiled, _inputs, _topology: ResolvedFormulaPlan(
        compiled, contract, **kw
    )


@pytest.mark.parametrize(
    ("build", "code", "path"),
    [
        (lambda: _rule("", (_MOTION,), "x.y"), "required", "/fusion_id"),
        (lambda: _rule(7, (_MOTION,), "x.y"), "invalid_type", "/fusion_id"),
        (lambda: _rule("\ud800", (_MOTION,), "x.y"), "invalid_value", "/fusion_id"),
        (lambda: _rule("f", (), "x.y"), "required", "/inputs"),
        (lambda: _rule("f", (_MOTION, "x"), "x.y"), "invalid_type", "/inputs/1"),
        (
            lambda: _rule("f", (_DOOR, _broken(FactRef("a.b", LIVING), "fact_type", "*")), "x.y"),
            "invalid_value",
            "/inputs/1/fact_type",
        ),
        (
            lambda: _rule("f", (_broken(FactRef("a.b", LIVING), "where", "casa"),), "x.y"),
            "invalid_type",
            "/inputs/0/where",
        ),
        (
            lambda: _rule(
                "f", (_broken(FactRef("a.b", LIVING), "where", Location("casa")),), "x.y"
            ),
            None,
            None,
        ),
        (
            lambda: _rule(
                "f",
                (
                    _broken(
                        FactRef("a.b", LIVING), "where", _broken(Location("casa"), "scope", "x")
                    ),
                ),
                "x.y",
            ),
            "invalid_value",
            "/inputs/0/where",
        ),
        (lambda: _rule("f", (_MOTION, _DOOR, _MOTION), "x.y"), "duplicate", "/inputs/2"),
        (lambda: _rule("f", (_MOTION,), "x.y", strategy=object()), "invalid_type", "/strategy"),
        (lambda: _rule("f", (_MOTION,), "x.*"), "invalid_value", "/produces"),
        (lambda: _rule("f", (_MOTION,), "x.y", where="casa"), "invalid_type", "/where"),
        (
            lambda: _rule("f", (_MOTION,), "x.y", stability="x"),
            "invalid_type",
            "/stability",
        ),
        (
            lambda: _rule("f", (_MOTION,), "x.y", stability=_broken(Window(1), "seconds", -1)),
            "out_of_range",
            "/stability",
        ),
        (
            lambda: _rule(
                "f",
                (_MOTION,),
                "x.y",
                strategy=UnanimityStrategy(1),
                stability=_broken(Stability(), "to_false", "x"),
            ),
            "invalid_type",
            "/stability/to_false",
        ),
        (
            lambda: _rule(
                "f",
                (_MOTION,),
                "x.y",
                strategy=UnanimityStrategy(1),
                stability=_broken(
                    Stability(), "unavailable_grace", _broken(Window(1), "seconds", 0)
                ),
            ),
            "out_of_range",
            "/stability/unavailable_grace",
        ),
        (
            lambda: _rule("f", (_MOTION,), "x.y", stability=Stability(to_true=Window(1))),
            "invalid_value",
            "/stability",
        ),
        (lambda: Stability(to_true="x"), "invalid_type", "/to_true"),
        (lambda: FormulaStrategy(""), "required", "/formula_id"),
        (lambda: FormulaStrategy("f", [1]), "invalid_type", "/configuration"),
        (lambda: WeightedQuorumStrategy("x"), "invalid_type", "/weights"),
    ],
)
def test_fusion_rule_checks_carry_payload_pointers(build, code, path):
    if code is None:
        build()
        return
    _failure(build, code, path)


def _nested(depth):
    value: object = 1
    for _ in range(depth):
        value = {"x": value}
    return value


@pytest.mark.parametrize(
    ("configuration", "code", "path", "params"),
    [
        ({"x": "z" * 16384}, "out_of_range", "/configuration", {"max": 16384}),
        (_nested(9), "out_of_range", "/configuration/x/x/x/x/x/x/x/x", {"max": 8}),
        ({"x": [1, {2: 3}]}, "invalid_type", "/configuration/x/1", {}),
        ({"x": [1, object()]}, "invalid_type", "/configuration/x/1", {}),
        ({"x": float("nan")}, "invalid_value", "/configuration", {}),
    ],
)
def test_formula_configuration_failures(configuration, code, path, params):
    _failure(lambda: freeze_formula_configuration(configuration), code, path, params=params)
    assert freeze_formula_configuration(_nested(8)) is not None


@pytest.mark.parametrize(
    ("rules", "formulas", "code", "path", "params"),
    [
        (
            (_rule("d", (_MOTION, _DOOR), "x.y", HOUSE, DirectStrategy()),),
            None,
            "invalid_value",
            None,
            None,
        ),
        (
            (_rule("d", (_MOTION,), "x.y", HOUSE, DirectStrategy()),),
            None,
            "invalid_value",
            None,
            None,
        ),
        (
            (_rule("u", (_MOTION, _DOOR), "x.y", HOUSE, UnanimityStrategy(3)),),
            None,
            "out_of_range",
            "/min_available",
            {"min": 1, "max": 2},
        ),
        (
            (_rule("u", (_MOTION, _DOOR), "x.y", HOUSE, UnanimityStrategy(0)),),
            None,
            "out_of_range",
            "/min_available",
            {"min": 1, "max": 2},
        ),
        (
            (_rule("q", (_MOTION,), "x.y", HOUSE, WeightedQuorumStrategy({_DOOR: 1.0})),),
            None,
            "invalid_value",
            "/strategy/weights/0/key",
            None,
        ),
        (
            (_rule("q", (_MOTION,), "x.y", HOUSE, WeightedQuorumStrategy({_MOTION: 0})),),
            None,
            "invalid_value",
            "/strategy/weights/0/value",
            None,
        ),
        (
            (
                _rule(
                    "q",
                    (_MOTION, _DOOR),
                    "x.y",
                    HOUSE,
                    WeightedQuorumStrategy({_MOTION: 1e308, _DOOR: 1e308}),
                ),
            ),
            None,
            "invalid_value",
            "/weights",
            None,
        ),
        (
            (_rule("q", (_MOTION, _DOOR), "x.y", HOUSE, WeightedQuorumStrategy({}, 2.5)),),
            None,
            "out_of_range",
            "/threshold",
            {"max": 2.0},
        ),
        (
            (_rule("q", (_MOTION,), "x.y", HOUSE, WeightedQuorumStrategy({}, 1.0, 1.5)),),
            None,
            "out_of_range",
            "/min_available_weight",
            {"min": 0, "max": 1.0},
        ),
        (
            (_rule("u", (_MOTION, _DOOR), "x.y", LIVING, UnanimityStrategy(1)),),
            None,
            "invalid_value",
            "/inputs/1/where",
            None,
        ),
        (
            (_rule("h", (_MOTION,), "presence.household", HOUSE, UnanimityStrategy(1)),),
            None,
            "unsupported",
            "/produces",
            None,
        ),
        (
            (
                _rule("a", (_MOTION,), "x.a", HOUSE, UnanimityStrategy(1)),
                _rule("a", (_MOTION,), "x.b", HOUSE, UnanimityStrategy(1)),
            ),
            None,
            "duplicate",
            "/fusion_id",
            None,
        ),
        (
            (_rule("m", (_DOOR,), "motion.seen", LIVING, UnanimityStrategy(1)),),
            None,
            "duplicate",
            "/where",
            None,
        ),
        ((_formula_rule(),), None, "unknown_reference", None, None),
        (
            (_rule("p", (FactRef("x.y", HOUSE, True),), "x.y", HOUSE, UnanimityStrategy(1)),),
            None,
            "unsupported",
            "/inputs/0",
            None,
        ),
        (
            (_formula_rule(inputs=(_MOTION, FactRef("x.other", HOUSE, True))),),
            _formulas(validator=_plan(permitted_previous_positions=frozenset({1}))),
            "invalid_value",
            "/inputs/1",
            None,
        ),
        (
            (_formula_rule(inputs=(_MOTION, FactRef("house.formula", LIVING, True))),),
            _formulas(validator=_plan(permitted_previous_positions=frozenset({1}))),
            "invalid_value",
            "/inputs/1",
            None,
        ),
        (
            (
                _rule(
                    "n",
                    (_MOTION, FactRef("absent.fact", HOUSE)),
                    "x.y",
                    HOUSE,
                    UnanimityStrategy(1),
                ),
            ),
            None,
            "unknown_reference",
            "/inputs/1/fact_type",
            {"reference_kind": "state_producer"},
        ),
        (
            (
                _rule("c", (FactRef("x.b", HOUSE),), "x.c", HOUSE, UnanimityStrategy(1)),
                _rule("b", (FactRef("x.c", HOUSE),), "x.b", HOUSE, UnanimityStrategy(1)),
            ),
            None,
            "conflict",
            "/inputs",
            None,
        ),
        (
            (_rule("f", (_MOTION,), "x.y", HOUSE, FormulaStrategy("missing")),),
            _formulas(),
            "unknown_reference",
            "/formula_id",
            {"reference_kind": "formula"},
        ),
        (
            (_formula_rule(),),
            _formulas(min_inputs=2),
            "out_of_range",
            "/inputs",
            {"min": 2},
        ),
        (
            (_formula_rule(),),
            _formulas(declarer=lambda _compiled, _partial: None),
            "invalid_type",
            None,
            None,
        ),
        (
            (_formula_rule(),),
            _formulas(
                declarer=lambda _compiled, _partial: _broken(
                    FactValueContract("boolean"), "kind", "x"
                )
            ),
            "invalid_value",
            None,
            None,
        ),
        (
            (_formula_rule(),),
            _formulas(
                declarer=lambda _compiled, _partial: FactValueContract("structured", schema_id="s")
            ),
            "unsupported",
            None,
            None,
        ),
        (
            (_formula_rule(),),
            _formulas(validator=lambda *_args: None),
            "invalid_type",
            None,
            None,
        ),
        (
            (_formula_rule(),),
            _formulas(
                validator=lambda _r, _s, compiled, _i, _t: _broken(
                    ResolvedFormulaPlan(compiled, FactValueContract("boolean")),
                    "destination_rule",
                    "x",
                )
            ),
            "invalid_value",
            None,
            None,
        ),
        (
            (_formula_rule(),),
            _formulas(validator=_plan(_NUMERIC)),
            "conflict",
            None,
            None,
        ),
        (
            (_formula_rule(),),
            _formulas(validator=_plan(permitted_previous_positions=frozenset({0}))),
            "invalid_value",
            "/inputs",
            None,
        ),
        (
            (_formula_rule(inputs=(_MOTION, _DOOR), where=BED),),
            _formulas(validator=_plan(destination_rule="first_input")),
            "invalid_value",
            "/where",
            None,
        ),
        (
            (_formula_rule(stability=Stability(to_true=Window(1))),),
            _formulas(declarer=lambda _compiled, _partial: _NUMERIC, validator=_plan(_NUMERIC)),
            "invalid_value",
            "/stability",
            None,
        ),
        (
            (
                _rule("a", (_MOTION,), "x.a", HOUSE, UnanimityStrategy(1), Window(1e308)),
                _rule(
                    "b", (FactRef("x.a", HOUSE),), "x.b", HOUSE, UnanimityStrategy(1), Window(1e308)
                ),
            ),
            None,
            "out_of_range",
            "/stability",
            None,
        ),
        (
            (
                _rule(
                    "burners",
                    (_MOTION,),
                    "appliance.cooking_heat_source_active.x",
                    LIVING,
                    DirectStrategy(),
                ),
            ),
            None,
            "invalid_value",
            "/fusion_id",
            None,
        ),
        (
            (
                _rule(
                    "burners",
                    (_MOTION,),
                    "appliance.cooking_heat_source_active.burners",
                    HOUSE,
                    UnanimityStrategy(1),
                ),
            ),
            None,
            "invalid_value",
            "/where",
            None,
        ),
        (
            (
                _rule(
                    "burners",
                    (_MOTION,),
                    "appliance.cooking_heat_source_active.burners",
                    LIVING,
                    FormulaStrategy("test.formula"),
                ),
            ),
            _formulas(declarer=lambda _compiled, _partial: _NUMERIC, validator=_plan(_NUMERIC)),
            "invalid_value",
            "/configuration",
            None,
        ),
    ],
)
def test_staging_checks_are_bound_to_their_fusion(rules, formulas, code, path, params):
    # The last rule is the expected one: a cycle names its smallest unordered rule ("b"),
    # a delay overflow its downstream rule.
    object_id = rules[-1].fusion_id
    _failure(lambda: _candidate(*rules, formulas=formulas), code, path, object_id, params)


def test_formula_without_topology_is_bound():
    _failure(
        lambda: _candidate(_formula_rule(), formulas=_formulas(), topology=None),
        "unknown_reference",
        None,
        "f",
    )


def test_structured_core_input_is_bound():
    claim = StaticStateClaim("household.guest_stay", HOUSE, "layer2.registry")
    rule = _rule(
        "g", (_MOTION, FactRef("household.guest_stay", HOUSE)), "x.y", HOUSE, UnanimityStrategy(1)
    )
    _failure(lambda: _candidate(rule, claims=(claim,)), "unsupported", "/inputs/1/fact_type", "g")


def test_candidate_level_failures_have_no_object():
    claim = StaticStateClaim("household.guest_stay", HOUSE, "layer2.registry")
    plan = object.__new__(PersonProducerPlan)
    for name, value in (
        ("sensors", (_sensor("p", "occupancy.evidence.person.p", HOUSE),)),
        ("household_rule", None),
        ("initial_unavailable_claim", None),
        ("untracked_resident_ids", ()),
    ):
        object.__setattr__(plan, name, value)
    for action, code in (
        (lambda: _candidate(person_plan=object()), "invalid_type"),
        (lambda: _candidate(person_plan=plan), "conflict"),
        (lambda: _candidate(shared=False), "conflict"),
        (lambda: _candidate(topology=object()), "conflict"),
        (
            lambda: _candidate(claims=(StaticStateClaim("other.fact", HOUSE, "layer2.registry"),)),
            "invalid_value",
        ),
        (lambda: _candidate(claims=(claim, claim)), "duplicate"),
    ):
        _failure(action, code, None)


def test_physical_evidence_declare_and_binding_pointers():
    _failure(lambda: declare_physical_evidence_output(None, ()), "invalid_type", "/configuration")
    compiled = PhysicalEvidenceWeightedConfig((), 1.0, 1.0)
    _failure(
        lambda: declare_physical_evidence_output(compiled, (None,)),
        "conflict",
        "/configuration/bindings",
    )
    rule = FusionRule(
        "f",
        (_MOTION,),
        FormulaStrategy("physical_evidence.weighted_evidence"),
        "occupancy.physical",
        LIVING,
    )
    _failure(
        lambda: validate_physical_evidence_binding(rule, rule.strategy, None, (), None),
        "unknown_reference",
        "/configuration",
    )
    _failure(
        lambda: validate_physical_evidence_binding(
            rule, FormulaStrategy("other"), compiled, (), None
        ),
        "unknown_reference",
        "/configuration",
    )
    _failure(
        lambda: validate_physical_evidence_binding(rule, rule.strategy, compiled, (), None),
        "conflict",
        "/configuration/bindings",
    )


def _first_start_with_fusion():
    request = _first_start()
    room = Location("room", room_id="lab_room")
    rule = FusionRule(
        "lab_motion_copy",
        (FactRef("occupancy.evidence.motion.lab_motion", room),),
        UnanimityStrategy(1),
        "lab.motion_copy",
        room,
        Stability(to_false=Window(120)),
    )
    request["edits"].append(
        {
            "owner_layer": "layer2",
            "object_kind": "fusion_rule",
            "object_id": rule.fusion_id,
            "operation": "add",
            "expected_fingerprint": None,
            "payload": encode_layer2_definition("fusion_rule", rule),
        }
    )
    request["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return request


def _fusion_mutations():
    for index, edit in enumerate(_first_start_with_fusion()["edits"]):
        if edit["object_kind"] != "fusion_rule":
            continue
        for pointer in _pointers(edit["payload"]):
            for name, value in (
                ("delete", None),
                ("null", None),
                ("int", 7),
                ("negative", -1),
                ("empty", ""),
                ("list", []),
                ("dict", {}),
                ("bool", True),
                ("text", "x"),
            ):
                yield index, pointer, name, value


def test_every_fusion_payload_mutation_fails_typed_and_bound_to_its_edit():
    """Guard: from the Fusion validators only bound StagingFailures reach the adapters."""
    tried = 0
    for index, pointer, name, value in _fusion_mutations():
        request = _first_start_with_fusion()
        edit = request["edits"][index]
        _apply(edit["payload"], pointer, name, value)
        tried += 1
        try:
            decoded = decode_change_set(request)
            inventory, answers = room_inputs((Room("lab_room", "lab_room", "Lab Room", 0),))
            decoded = replace(
                decoded,
                definitions=replace(
                    decoded.definitions, inventory_snapshot=inventory, derivation_answers=answers
                ),
            )
            stage_change_set(decoded, _SNAPSHOT)
        except StagingFailure as failure:
            identity = (failure.owner_layer, failure.object_kind, failure.object_id)
            assert identity == ("layer2", "fusion_rule", edit["object_id"]), (pointer, name)
        except Exception as error:  # noqa: BLE001 - the guard reports any untyped failure
            pytest.fail(f"untyped {type(error).__name__} at {pointer} ({name}): {error}")
    assert tried > 100


_ZONE = Location("zone", zone_id="ground")


def test_revalidated_rule_and_quorum_failures_are_bound():
    rule = _rule("q", (_MOTION,), "x.y", HOUSE, WeightedQuorumStrategy({}))
    _broken(rule.strategy, "weights", "x")
    _failure(lambda: _candidate(rule), "invalid_type", "/weights", "q")
    changed = _broken(_rule("r", (_MOTION,), "x.y", HOUSE, UnanimityStrategy(1)), "produces", "*")
    _failure(lambda: _candidate(changed), "invalid_value", "/produces", "r")
    assert type(WeightedQuorumStrategy({_MOTION: 1.0}).weights).__name__ == "mappingproxy"


def test_formula_without_plan_is_bound():
    from custom_components.heima.v3.runtime.fusion_staging import _validate_strategy

    rule = _formula_rule()
    _failure(lambda: _validate_strategy(rule, None, None, None), "unknown_reference", None, "f")


def test_zone_sources_resolve_through_zones():
    zone_input = _rule("u", (FactRef("motion.seen", _ZONE),), "x.y", LIVING, UnanimityStrategy(1))
    _failure(lambda: _candidate(zone_input), "invalid_value", "/inputs/0/where", "u")
    zone_fusion = _rule("z", (_MOTION, _DOOR), "x.z", _ZONE, UnanimityStrategy(1))
    consumer = _formula_rule(inputs=(FactRef("x.z", _ZONE),))
    assert _candidate(zone_fusion, consumer, formulas=_formulas()).evaluation_order == ("z", "f")


def test_dependency_order_counts_every_upstream_rule_and_self_memory():
    y = _rule("y", (_MOTION,), "x.y", HOUSE, UnanimityStrategy(1))
    z = _rule("z", (_DOOR,), "x.z", HOUSE, UnanimityStrategy(1))
    a = _rule(
        "a", (FactRef("x.y", HOUSE), FactRef("x.z", HOUSE)), "x.a", HOUSE, UnanimityStrategy(1)
    )
    assert _candidate(y, z, a).evaluation_order == ("y", "z", "a")
    memory = _formula_rule(
        "m", inputs=(FactRef("house.formula", HOUSE, True), FactRef("x.z", HOUSE))
    )
    formulas = _formulas(validator=_plan(permitted_previous_positions=frozenset({0})))
    assert _candidate(z, memory, formulas=formulas).evaluation_order == ("z", "m")


def test_formula_inputs_name_their_producer_kind():
    seen = []

    def validator(_rule, _strategy, compiled, inputs, _topology):
        seen.append(tuple((item.producer_kind, item.producer_id) for item in inputs))
        return ResolvedFormulaPlan(compiled, FactValueContract("boolean"))

    upstream = _rule("u", (_MOTION,), "x.u", HOUSE, UnanimityStrategy(1))
    consumer = _formula_rule(inputs=(FactRef("x.u", HOUSE), _MOTION))
    _candidate(upstream, consumer, formulas=_formulas(validator=validator))
    assert seen == [(("fusion", "u"), ("sensor", "motion"))]
    plan = object.__new__(PersonProducerPlan)
    for name, value in (
        ("sensors", ()),
        ("household_rule", None),
        (
            "initial_unavailable_claim",
            StaticStateClaim("presence.household", HOUSE, "layer2.registry"),
        ),
        ("untracked_resident_ids", ()),
    ):
        object.__setattr__(plan, name, value)
    seen.clear()
    core = _formula_rule(inputs=(FactRef("presence.household", HOUSE),))
    _candidate(core, formulas=_formulas(validator=validator), person_plan=plan)
    assert seen == [(("core", "presence.household"),)]


def _nested_list(depth):
    value: object = 1
    for _ in range(depth):
        value = [value]
    return {"x": value}


def test_formula_configuration_depth_and_size_boundaries():
    assert freeze_formula_configuration(_nested_list(7)) is not None
    _failure(
        lambda: freeze_formula_configuration(_nested_list(8)),
        "out_of_range",
        "/configuration/x" + "/0" * 7,
        params={"max": 8},
    )
    assert freeze_formula_configuration({"x": "z" * 16376}) is not None
    _failure(
        lambda: freeze_formula_configuration({"x": "z" * 16377}),
        "out_of_range",
        "/configuration",
        params={"max": 16384},
    )


@pytest.mark.spec("CA4-180/S4")
@pytest.mark.parametrize(
    ("value", "code", "params"),
    [
        (0, "out_of_range", {"min": 0}),
        (-5, "out_of_range", {"min": 0}),
        (float("inf"), "out_of_range", {"min": 0}),
        ("x", "invalid_type", {}),
        (True, "invalid_type", {}),
    ],
)
def test_fusion_stability_duration_below_minimum_is_out_of_range(value, code, params):
    request = _first_start_with_fusion()
    index, edit = next(
        (i, e) for i, e in enumerate(request["edits"]) if e["object_kind"] == "fusion_rule"
    )
    request["edits"][index]["payload"]["stability"]["to_false"] = {"seconds": value}
    with pytest.raises(StagingFailure) as caught:
        decode_change_set(request)
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        code,
        "/stability/to_false/seconds",
        params,
    )
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer2",
        "fusion_rule",
        edit["object_id"],
    )
