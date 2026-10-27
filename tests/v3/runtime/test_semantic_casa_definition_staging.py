"""Stage the three fixed casa semantic definitions against typed claims."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
    stage_casa_semantic_definitions,
)

CASA = Location("casa")
ROOM = Location("room", room_id="living")
BOOL = FactValueContract("boolean")
OCC = FactValueContract("categorical", ("absent", "present"))
PRES = FactValueContract("categorical", ("away", "home"))
VERSIONS = {"casa_occupancy": 2, "presence": 3, "occupied_without_residents": 4}
LOWER = {("occupancy.physical", CASA): BOOL, ("presence.household", CASA): BOOL}


def _definition(kind, resolver_id=None, *, bindings=None, scope=CASA, enabled=True):
    expected = {
        "casa_occupancy": (SemanticInputBinding("physical", "layer2", "occupancy.physical", CASA),),
        "presence": (SemanticInputBinding("household", "layer2", "presence.household", CASA),),
        "occupied_without_residents": (
            SemanticInputBinding("occupancy", "semantic", "occupancy", CASA),
            SemanticInputBinding("presence", "semantic", "presence", CASA),
        ),
    }
    return SemanticResolverDefinition(
        resolver_id or kind,
        kind,
        scope,
        (),
        expected[kind] if bindings is None else bindings,
        (),
        enabled,
    )


def _stage(*definitions, lower=LOWER):
    return stage_casa_semantic_definitions(
        tuple(definitions), core_versions=VERSIONS, layer2_value_contracts=lower
    )


def test_three_casa_definitions_bind_exact_types_and_stage_dag():
    staged = _stage(
        _definition("occupied_without_residents"),
        _definition("presence"),
        _definition("casa_occupancy"),
    )
    assert tuple(node.resolver_id for node in staged.dag.ordered_nodes) == (
        "casa_occupancy",
        "presence",
        "occupied_without_residents",
    )
    assert staged.value_contracts == {
        ("occupancy", CASA): OCC,
        ("presence", CASA): PRES,
        ("occupied_without_residents", CASA): BOOL,
    }
    assert tuple(adapter.resolver_kind_id for adapter in staged.transition_adapters) == (
        "casa_occupancy",
        "presence",
    )


@pytest.mark.parametrize(
    "definition,lower,error",
    [
        (_definition("presence", scope=ROOM), LOWER, "scope"),
        (_definition("presence", bindings=()), LOWER, "binding"),
        (
            _definition(
                "presence",
                bindings=(SemanticInputBinding("household", "layer2", "presence.household", ROOM),),
            ),
            LOWER,
            "binding",
        ),
        (_definition("presence"), {("presence.household", CASA): OCC}, "value contract"),
        (_definition("presence"), {}, "no staged Layer-2"),
        (_definition("occupied_without_residents"), LOWER, "no staged semantic"),
    ],
)
def test_invalid_version_scope_binding_or_type_rejects(definition, lower, error):
    with pytest.raises(ValueError, match=error):
        _stage(definition, lower=lower)


def test_duplicate_definition_or_output_rejects_and_disabled_is_excluded():
    with pytest.raises(ValueError, match="Duplicate resolver"):
        _stage(_definition("presence"), _definition("presence"))
    with pytest.raises(ValueError, match="Duplicate semantic output"):
        _stage(_definition("presence", "one"), _definition("presence", "two"))
    staged = _stage(_definition("presence", enabled=False))
    assert staged.dag.ordered_nodes == ()
    assert staged.value_contracts == {}


def test_claim_parameters_and_runtime_parameters_are_closed_for_casa():
    valid = _definition("presence")
    with pytest.raises(ValueError, match="previous-cycle"):
        _stage(
            SemanticResolverDefinition(
                valid.resolver_id,
                valid.resolver_kind_id,
                CASA,
                (),
                (SemanticInputBinding("household", "layer2", "presence.household", CASA, True),),
                (),
                True,
            )
        )
    with pytest.raises(ValueError, match="claim parameters"):
        _stage(
            SemanticResolverDefinition(
                valid.resolver_id,
                valid.resolver_kind_id,
                CASA,
                (("activity_id", "sleeping"),),
                valid.input_bindings,
                (),
                True,
            )
        )
    with pytest.raises(ValueError, match="parameters"):
        _stage(
            SemanticResolverDefinition(
                valid.resolver_id,
                valid.resolver_kind_id,
                CASA,
                (),
                valid.input_bindings,
                (("threshold", 1),),
                True,
            )
        )


@pytest.mark.parametrize("resolver_id", [None, ""])
def test_resolver_id_mcdc_rejects_wrong_type_or_empty_text(resolver_id):
    valid = _definition("presence")
    with pytest.raises(ValueError, match="resolver id"):
        SemanticResolverDefinition(
            resolver_id,
            valid.resolver_kind_id,
            CASA,
            (),
            valid.input_bindings,
            (),
            True,
        )


@pytest.mark.parametrize("version", [0, "3", None])
def test_core_version_mcdc_rejects_nonpositive_noninteger_or_missing(version):
    with pytest.raises(ValueError, match="kind/version"):
        stage_casa_semantic_definitions(
            (_definition("presence"),),
            core_versions={"presence": version},
            layer2_value_contracts=LOWER,
        )


def test_unknown_kind_and_binding_origin_reject():
    valid = _definition("presence")
    with pytest.raises(ValueError, match="Unknown casa"):
        _stage(
            SemanticResolverDefinition("other", "unknown", CASA, (), valid.input_bindings, (), True)
        )
    with pytest.raises(ValueError, match="binding"):
        _stage(
            _definition(
                "presence",
                bindings=(
                    SemanticInputBinding("household", "semantic", "presence.household", CASA),
                ),
            )
        )


@settings(max_examples=20)
@given(st.permutations(("casa_occupancy", "presence", "occupied_without_residents")))
def test_property_definition_order_does_not_change_claims_or_dag(kinds):
    staged = _stage(*(_definition(kind) for kind in kinds))
    assert tuple(node.resolver_id for node in staged.dag.ordered_nodes) == (
        "casa_occupancy",
        "presence",
        "occupied_without_residents",
    )
    assert len(staged.value_contracts) == 3
