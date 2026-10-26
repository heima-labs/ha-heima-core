"""Exact same-cycle semantic claim dependencies form a stable DAG."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.producer_staging import StaticStateClaim
from custom_components.heima.v3.runtime.semantic_dag_staging import (
    SemanticDAGNode,
    stage_semantic_dag,
)

CASA = Location("casa")
ROOM = Location("room", room_id="living")


def _node(resolver_id: str, fact_type: str, where: Location = CASA, *inputs):
    return SemanticDAGNode(
        resolver_id,
        StaticStateClaim(fact_type, where, "layer4.semantic_resolver"),
        inputs,
    )


def test_exact_dependency_order_uses_claim_key_and_stable_resolver_id():
    occupancy = _node("z_occupancy", "occupancy")
    presence = _node("a_presence", "presence")
    derived = _node(
        "m_derived",
        "occupied_without_residents",
        CASA,
        ("occupancy", CASA),
        ("presence", CASA),
    )
    room = _node("b_room", "occupancy", ROOM)
    staged = stage_semantic_dag((derived, occupancy, room, presence))
    assert tuple(node.resolver_id for node in staged.ordered_nodes) == (
        "a_presence",
        "b_room",
        "z_occupancy",
        "m_derived",
    )
    assert staged.producer_by_claim[("occupancy", CASA)] == "z_occupancy"
    assert staged.producer_by_claim[("occupancy", ROOM)] == "b_room"


@pytest.mark.parametrize(
    "nodes,error",
    [
        ((_node("a", "occupancy", CASA, ("presence", CASA)),), "no staged semantic"),
        ((_node("a", "occupancy"), _node("a", "presence")), "Duplicate resolver id"),
        ((_node("a", "occupancy"), _node("b", "occupancy")), "Duplicate semantic output"),
        ((_node("a", "occupancy", CASA, ("occupancy", CASA)),), "cycle"),
        (
            (
                _node("a", "occupancy", CASA, ("presence", CASA)),
                _node("b", "presence", CASA, ("occupancy", CASA)),
            ),
            "cycle",
        ),
        (
            (_node("a", "occupancy", CASA, ("presence", ROOM)), _node("b", "presence", CASA)),
            "no staged semantic",
        ),
    ],
)
def test_invalid_candidate_rejects_atomically(nodes, error):
    with pytest.raises(ValueError, match=error):
        stage_semantic_dag(nodes)


def test_empty_and_single_node_boundaries():
    assert stage_semantic_dag(()).ordered_nodes == ()
    assert (
        stage_semantic_dag((_node("single", "presence"),)).ordered_nodes[0].resolver_id == "single"
    )


@pytest.mark.parametrize("identifier", [None, ""])
def test_resolver_id_requires_primitive_nonempty_text(identifier):
    with pytest.raises(ValueError, match="resolver id"):
        _node(identifier, "presence")


def test_candidate_shape_and_immutability():
    node = _node("a", "presence")
    with pytest.raises(TypeError, match="immutable tuple"):
        stage_semantic_dag([node])
    with pytest.raises(TypeError, match="non-node"):
        stage_semantic_dag((object(),))
    staged = stage_semantic_dag((node,))
    with pytest.raises(TypeError):
        staged.producer_by_claim[("occupancy", CASA)] = "someone"


def test_mcdc_missing_claim_and_duplicate_binding_are_independent():
    presence = _node("presence", "presence")
    assert stage_semantic_dag(
        (presence, _node("occupancy", "occupancy", CASA, ("presence", CASA)))
    ).ordered_nodes
    with pytest.raises(ValueError, match="no staged semantic"):
        stage_semantic_dag((presence, _node("occupancy", "occupancy", CASA, ("missing", CASA))))
    with pytest.raises(ValueError, match="Duplicate upstream"):
        stage_semantic_dag(
            (
                presence,
                _node("occupancy", "occupancy", CASA, ("presence", CASA), ("presence", CASA)),
            )
        )


@settings(max_examples=25)
@given(st.permutations(("a", "b", "c", "d")))
def test_property_input_permutation_preserves_topological_order(permutation):
    nodes = {
        "a": _node("a", "presence"),
        "b": _node("b", "occupancy"),
        "c": _node("c", "derived", CASA, ("presence", CASA)),
        "d": _node("d", "further", CASA, ("derived", CASA), ("occupancy", CASA)),
    }
    staged = stage_semantic_dag(tuple(nodes[name] for name in permutation))
    assert tuple(node.resolver_id for node in staged.ordered_nodes) == ("a", "b", "c", "d")
