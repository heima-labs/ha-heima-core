"""Compose the currently staged Layer-4 static claims atomically."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from custom_components.heima.v3.runtime.semantic_signal_route_staging import (
    RegisteredIndirectRoute,
)
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from tests.v3.runtime.test_registry_candidate import _definitions, _sensor, _stage

ROOM = Location("room", room_id="living")
CASA = Location("casa")
VERSIONS = {
    "casa_occupancy": 1,
    "presence": 1,
    "occupied_without_residents": 1,
    "room_occupancy": 1,
    "activity": 1,
}


def definition(kind, resolver_id, where, bindings, params=()):
    return SemanticResolverDefinition(resolver_id, kind, where, params, bindings, (), True)


def room():
    return definition(
        "room_occupancy",
        "room",
        ROOM,
        (SemanticInputBinding("physical", "layer2", "occupancy.physical", ROOM),),
    )


def sleep():
    return definition(
        "activity",
        "sleep",
        ROOM,
        (SemanticInputBinding("occupancy", "semantic", "occupancy", ROOM),),
        (("activity_id", "sleeping"),),
    )


def candidate():
    return _stage(_definitions(sensors=(_sensor("occupancy.physical"),)))


def signal():
    return RegisteredIndirectRoute(
        "activity.sleeping.indirect.v1",
        "indirect.semantic_assist.v1",
        "activity",
        (("activity_id", "sleeping"),),
        frozenset(("room",)),
        "active",
        "routine_affinity",
    )


def test_signal_contract_version_changes_only_routed_resolver_execution():
    lower = candidate()
    first = stage_semantic_static_candidate(
        lower, (room(), sleep()), core_versions=VERSIONS, indirect_contracts=(signal(),)
    )
    second = stage_semantic_static_candidate(
        lower,
        (room(), sleep()),
        core_versions=VERSIONS,
        indirect_contracts=(replace(signal(), contract_version=2),),
    )

    def fingerprints(staged):
        return {
            item.definition.resolver_id: item.execution_fingerprint
            for item in staged.resolved_definitions
        }

    assert fingerprints(first)["room"] == fingerprints(second)["room"]
    assert fingerprints(first)["sleep"] != fingerprints(second)["sleep"]
    assert first.generation_fingerprint != second.generation_fingerprint


def test_enabled_toggle_with_registered_signal_preserves_execution_fingerprint():
    lower = candidate()
    enabled = stage_semantic_static_candidate(
        lower, (room(), sleep()), core_versions=VERSIONS, indirect_contracts=(signal(),)
    )
    disabled = stage_semantic_static_candidate(
        lower,
        (room(), replace(sleep(), enabled=False)),
        core_versions=VERSIONS,
        indirect_contracts=(signal(),),
    )
    enabled_sleep = next(
        item for item in enabled.resolved_definitions if item.definition.resolver_id == "sleep"
    )
    disabled_sleep = next(
        item for item in disabled.resolved_definitions if item.definition.resolver_id == "sleep"
    )
    assert enabled_sleep.execution_fingerprint == disabled_sleep.execution_fingerprint
    assert enabled_sleep.definition_fingerprint != disabled_sleep.definition_fingerprint


def test_room_precedes_sleep_and_optional_signal_routes_exactly():
    staged = stage_semantic_static_candidate(
        candidate(),
        (room(), sleep()),
        core_versions=VERSIONS,
        indirect_contracts=(signal(),),
    )
    assert tuple(node.resolver_id for node in staged.dag.ordered_nodes) == (
        "room",
        "sleep",
    )
    assert tuple(
        (item.resolver_id, item.binding.fact_type, item.required_contract)
        for item in staged.layer2_inputs
    ) == (("room", "occupancy.physical", FactValueContract("boolean")),)
    assert staged.value_contracts == {
        ("occupancy", ROOM): FactValueContract("categorical", ("absent", "present")),
        ("activity.sleeping", ROOM): FactValueContract("categorical", ("active",)),
    }
    assert (
        staged.signal_routes.by_target[
            ("activity", (("activity_id", "sleeping"),), ROOM)
        ].resolver_id
        == "sleep"
    )


def test_optional_signal_absence_keeps_directly_staged_sleep_definition():
    staged = stage_semantic_static_candidate(
        candidate(), (room(), sleep()), core_versions=VERSIONS, indirect_contracts=()
    )
    assert staged.signal_routes.by_target == {}
    assert len(staged.state_claims) == 2


def test_casa_presence_uses_exact_layer2_contract_and_attaches_transition():
    presence = definition(
        "presence",
        "presence",
        CASA,
        (SemanticInputBinding("household", "layer2", "presence.household", CASA),),
    )
    staged = stage_semantic_static_candidate(
        candidate(), (presence,), core_versions=VERSIONS, indirect_contracts=()
    )
    assert staged.state_claims[0].fact_type == "presence"
    assert len(staged.transition_adapters) == 1


def test_ca4160_cooking_source_composes_from_exact_sensor_producer():
    fact_type = "appliance.cooking_heat_source_active.status"
    kitchen = definition(
        "activity",
        "cook",
        ROOM,
        (SemanticInputBinding("heat_source", "layer2", fact_type, ROOM),),
        (("activity_id", "cooking"),),
    )
    layer2 = _stage(_definitions(sensors=(_sensor(fact_type),)))
    staged = stage_semantic_static_candidate(
        layer2, (kitchen,), core_versions=VERSIONS, indirect_contracts=()
    )
    assert staged.state_claims[0].fact_type == "activity.cooking"
    assert staged.value_contracts[("activity.cooking", ROOM)] == FactValueContract(
        "categorical", ("active",)
    )


def test_unresolved_activity_upstream_and_duplicate_resolver_reject():
    with pytest.raises(ValueError, match="no staged state claim"):
        stage_semantic_static_candidate(
            candidate(), (sleep(),), core_versions=VERSIONS, indirect_contracts=()
        )
    duplicate = definition(
        "activity", "room", ROOM, sleep().input_bindings, (("activity_id", "sleeping"),)
    )
    with pytest.raises(ValueError, match="Duplicate resolver"):
        stage_semantic_static_candidate(
            candidate(),
            (room(), duplicate),
            core_versions=VERSIONS,
            indirect_contracts=(),
        )


def test_unknown_kind_and_non_candidate_reject():
    with pytest.raises(ValueError, match="Unknown semantic resolver kind"):
        stage_semantic_static_candidate(
            candidate(),
            (definition("other", "x", ROOM, ()),),
            core_versions=VERSIONS,
            indirect_contracts=(),
        )
    with pytest.raises(TypeError, match="registry candidate"):
        stage_semantic_static_candidate(object(), (), core_versions=VERSIONS, indirect_contracts=())


def test_duplicate_disabled_id_and_unapproved_unrouted_contract_reject():
    disabled = SemanticResolverDefinition(
        "room",
        "activity",
        ROOM,
        (("activity_id", "sleeping"),),
        sleep().input_bindings,
        (),
        False,
    )
    with pytest.raises(ValueError, match="Duplicate resolver"):
        stage_semantic_static_candidate(
            candidate(),
            (room(), disabled),
            core_versions=VERSIONS,
            indirect_contracts=(),
        )
    with pytest.raises(ValueError, match="unapproved"):
        stage_semantic_static_candidate(
            candidate(),
            (room(),),
            core_versions=VERSIONS,
            indirect_contracts=(
                RegisteredIndirectRoute(
                    "unknown",
                    "indirect.semantic_assist.v1",
                    "activity",
                    (),
                    frozenset(("room",)),
                    "active",
                    "routine_affinity",
                ),
            ),
        )


@settings(max_examples=12)
@given(st.permutations(("room", "sleep")))
def test_property_definition_order_does_not_change_dag_or_routes(order):
    items = {"room": room(), "sleep": sleep()}
    staged = stage_semantic_static_candidate(
        candidate(),
        tuple(items[key] for key in order),
        core_versions=VERSIONS,
        indirect_contracts=(signal(),),
    )
    assert tuple(node.resolver_id for node in staged.dag.ordered_nodes) == (
        "room",
        "sleep",
    )
    assert len(staged.signal_routes.by_target) == 1
