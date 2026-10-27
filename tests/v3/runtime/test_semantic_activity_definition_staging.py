"""Four initial room-scoped activity claim definitions."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_activity_definition_staging import (
    stage_activity_definitions,
)
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)

ROOM = Location("room", room_id="office")
OTHER = Location("room", room_id="kitchen")
BOOL = FactValueContract("boolean")
OCC = FactValueContract("categorical", ("absent", "present"))
ACTIVE = FactValueContract("categorical", ("active",))


def definition(profile, *, where=ROOM, resolver_id=None, bindings=None, version=2, enabled=True):
    if bindings is None:
        if profile == "cooking":
            bindings = (
                SemanticInputBinding(
                    "heat_source", "layer2", "appliance.cooking_heat_source_active", where
                ),
            )
        else:
            bindings = (SemanticInputBinding("occupancy", "semantic", "occupancy", where),)
    return SemanticResolverDefinition(
        resolver_id or profile,
        "activity",
        version,
        where,
        (("activity_id", profile),),
        bindings,
        (),
        enabled,
    )


def stage(*items, lower=None, semantic=None, rooms=frozenset(("office", "kitchen"))):
    if lower is None:
        lower = {("appliance.cooking_heat_source_active", ROOM): BOOL}
    if semantic is None:
        semantic = {("occupancy", ROOM): OCC, ("occupancy", OTHER): OCC}
    return stage_activity_definitions(
        tuple(items),
        core_versions={"activity": 2},
        layer2_value_contracts=lower,
        semantic_value_contracts=semantic,
        registered_room_ids=rooms,
    )


def test_four_profiles_stage_independent_exact_claims_and_signal_consumers():
    result = stage(
        *(definition(profile) for profile in ("working", "relax", "cooking", "sleeping"))
    )
    assert tuple(claim.fact_type for claim in result.state_claims) == (
        "activity.cooking",
        "activity.relax",
        "activity.sleeping",
        "activity.working",
    )
    assert all(
        claim.where == ROOM and claim.owner_id == "layer4.semantic_resolver"
        for claim in result.state_claims
    )
    assert result.value_contracts == {
        (claim.fact_type, ROOM): ACTIVE for claim in result.state_claims
    }
    assert tuple((item.resolver_id, item.claim_parameters) for item in result.signal_consumers) == (
        ("relax", (("activity_id", "relax"),)),
        ("sleeping", (("activity_id", "sleeping"),)),
        ("working", (("activity_id", "working"),)),
    )


def test_sleeping_optional_direct_anchor_is_exact_boolean_layer2_binding():
    with_anchor = definition(
        "sleeping",
        bindings=(
            SemanticInputBinding("occupancy", "semantic", "occupancy", ROOM),
            SemanticInputBinding("sleep_session", "layer2", "sleep.session_active", ROOM),
        ),
    )
    assert (
        stage(with_anchor, lower={("sleep.session_active", ROOM): BOOL}).state_claims[0].fact_type
        == "activity.sleeping"
    )
    with pytest.raises(ValueError, match="contract"):
        stage(with_anchor, lower={("sleep.session_active", ROOM): OCC})


@pytest.mark.parametrize(
    "item,error",
    [
        (definition("unknown"), "profile"),
        (definition("sleeping", version=3), "version"),
        (definition("relax", where=Location("casa")), "room scope"),
        (definition("working", where=Location("room", room_id="missing")), "registered"),
        (definition("relax", bindings=()), "occupancy"),
        (definition("cooking", bindings=()), "heat source"),
        (
            definition(
                "working",
                bindings=(SemanticInputBinding("occupancy", "semantic", "occupancy", OTHER),),
            ),
            "same room",
        ),
    ],
)
def test_invalid_profile_version_scope_or_required_input_rejects(item, error):
    with pytest.raises(ValueError, match=error):
        stage(item)


def test_unresolved_or_wrong_typed_inputs_reject_and_disabled_has_no_claim():
    with pytest.raises(ValueError, match="no staged"):
        stage(definition("cooking"), lower={})
    with pytest.raises(ValueError, match="contract"):
        stage(definition("cooking"), lower={("appliance.cooking_heat_source_active", ROOM): OCC})
    with pytest.raises(ValueError, match="no staged"):
        stage(definition("relax"), semantic={})
    assert stage(definition("relax", enabled=False), semantic={}).state_claims == ()


def test_duplicate_id_output_unknown_parameters_and_extra_binding_reject():
    with pytest.raises(ValueError, match="Duplicate resolver"):
        stage(definition("relax"), definition("working", resolver_id="relax"))
    with pytest.raises(ValueError, match="Duplicate semantic output"):
        stage(definition("relax"), definition("relax", resolver_id="other"))
    valid = definition("relax")
    with pytest.raises(ValueError, match="claim parameters"):
        stage(
            SemanticResolverDefinition(
                "x",
                "activity",
                2,
                ROOM,
                (("activity_id", "relax"), ("x", "y")),
                valid.input_bindings,
                (),
                True,
            )
        )
    with pytest.raises(ValueError, match="claim parameters"):
        stage(
            SemanticResolverDefinition(
                "x", "activity", 2, ROOM, (("wrong", "relax"),), valid.input_bindings, (), True
            )
        )
    with pytest.raises(ValueError, match="parameters"):
        stage(
            SemanticResolverDefinition(
                "x", "activity", 2, ROOM, valid.claim_parameters, valid.input_bindings, (1,), True
            )
        )
    with pytest.raises(ValueError, match="binding"):
        stage(definition("relax", bindings=valid.input_bindings + valid.input_bindings))


@settings(max_examples=16, deadline=None)
@given(st.permutations(("cooking", "sleeping", "relax", "working")))
def test_property_definition_order_does_not_change_claim_or_signal_order(profiles):
    result = stage(*(definition(profile) for profile in profiles))
    assert tuple(claim.fact_type for claim in result.state_claims) == (
        "activity.cooking",
        "activity.relax",
        "activity.sleeping",
        "activity.working",
    )
    assert tuple(item.resolver_id for item in result.signal_consumers) == (
        "relax",
        "sleeping",
        "working",
    )
