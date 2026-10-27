"""Exact room occupancy definition staging."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from custom_components.heima.v3.runtime.semantic_room_definition_staging import (
    stage_room_occupancy_definitions,
)

LIVING = Location("room", room_id="living")
OFFICE = Location("room", room_id="office")
BOOL = FactValueContract("boolean")
OCC = FactValueContract("categorical", ("absent", "present"))


def _definition(where=LIVING, *, resolver_id="living", enabled=True, bindings=None):
    return SemanticResolverDefinition(
        resolver_id,
        "room_occupancy",
        where,
        (),
        (SemanticInputBinding("physical", "layer2", "occupancy.physical", where),)
        if bindings is None
        else bindings,
        (),
        enabled,
    )


def _stage(*definitions, lower=None, rooms=frozenset(("living", "office"))):
    if lower is None:
        lower = {("occupancy.physical", LIVING): BOOL, ("occupancy.physical", OFFICE): BOOL}
    return stage_room_occupancy_definitions(
        tuple(definitions),
        core_versions={"room_occupancy": 2},
        layer2_value_contracts=lower,
        registered_room_ids=rooms,
    )


@pytest.mark.parametrize("version", (None, 0, "2"))
def test_core_registry_version_must_be_positive_integer(version):
    with pytest.raises(ValueError, match="kind/version"):
        stage_room_occupancy_definitions(
            (_definition(),),
            core_versions={"room_occupancy": version},
            layer2_value_contracts={("occupancy.physical", LIVING): BOOL},
            registered_room_ids=frozenset(("living",)),
        )


def test_room_kind_rejects_undeclared_previous_cycle_slot():
    current = _definition()
    previous = SemanticInputBinding("physical", "layer2", "occupancy.physical", LIVING, True)
    with pytest.raises(ValueError, match="previous-cycle"):
        _stage(
            SemanticResolverDefinition(
                current.resolver_id,
                current.resolver_kind_id,
                current.scope,
                (),
                (previous,),
                (),
                True,
            )
        )


def test_two_rooms_stage_exact_claims_and_contracts():
    staged = _stage(_definition(OFFICE, resolver_id="office"), _definition())
    assert tuple(node.resolver_id for node in staged.dag.ordered_nodes) == ("living", "office")
    assert {(claim.fact_type, claim.where, claim.owner_id) for claim in staged.state_claims} == {
        ("occupancy", LIVING, "layer4.semantic_resolver"),
        ("occupancy", OFFICE, "layer4.semantic_resolver"),
    }
    assert staged.value_contracts == {("occupancy", LIVING): OCC, ("occupancy", OFFICE): OCC}


@pytest.mark.parametrize(
    "definition,lower,rooms,error",
    [
        (_definition(Location("casa")), None, None, "room"),
        (_definition(), None, frozenset(("office",)), "registered"),
        (_definition(bindings=()), None, None, "binding"),
        (
            _definition(
                bindings=(SemanticInputBinding("physical", "layer2", "occupancy.physical", OFFICE),)
            ),
            None,
            None,
            "binding",
        ),
        (_definition(), {}, None, "no staged"),
        (_definition(), {("occupancy.physical", LIVING): OCC}, None, "contract"),
    ],
)
def test_invalid_version_scope_binding_or_source_rejects(definition, lower, rooms, error):
    kwargs = {}
    if lower is not None:
        kwargs["lower"] = lower
    if rooms is not None:
        kwargs["rooms"] = rooms
    with pytest.raises(ValueError, match=error):
        _stage(definition, **kwargs)


def test_duplicate_output_and_resolver_id_reject_and_disabled_claim_is_absent():
    with pytest.raises(ValueError, match="Duplicate resolver"):
        _stage(_definition(), _definition())
    with pytest.raises(ValueError, match="Duplicate semantic output"):
        _stage(_definition(), _definition(resolver_id="other"))
    assert _stage(_definition(enabled=False)).state_claims == ()


def test_parameters_and_unknown_kind_are_rejected():
    valid = _definition()
    with pytest.raises(ValueError, match="claim parameters"):
        _stage(
            SemanticResolverDefinition(
                "x", "room_occupancy", LIVING, (("x", "y"),), valid.input_bindings, (), True
            )
        )
    with pytest.raises(ValueError, match="parameters"):
        _stage(
            SemanticResolverDefinition(
                "x", "room_occupancy", LIVING, (), valid.input_bindings, (1,), True
            )
        )
    with pytest.raises(ValueError, match="kind"):
        _stage(
            SemanticResolverDefinition("x", "unknown", LIVING, (), valid.input_bindings, (), True)
        )


@settings(max_examples=20)
@given(st.permutations(("living", "office")))
def test_property_room_input_order_does_not_change_claim_order(rooms):
    definitions = tuple(
        _definition(Location("room", room_id=room), resolver_id=room) for room in rooms
    )
    staged = _stage(*definitions)
    assert tuple(claim.where.room_id for claim in staged.state_claims) == ("living", "office")
