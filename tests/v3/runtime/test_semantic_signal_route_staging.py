"""Freeze the four approved indirect-signal routes to exact semantic scopes."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_signal_route_staging import (
    RegisteredIndirectRoute,
    StagedSignalConsumer,
    stage_semantic_signal_routes,
)

ROOM_A = Location("room", room_id="living")
ROOM_B = Location("room", room_id="bedroom")
CASA = Location("casa")
TYPE = "indirect.semantic_assist.v1"


def _contract(
    contract_id="occupancy.room_present.indirect.v1",
    *,
    kind="room_occupancy",
    params=(),
    assertion="present",
    confidence="calibrated_probability",
):
    return RegisteredIndirectRoute(
        contract_id, TYPE, kind, params, frozenset(("room",)), assertion, confidence
    )


def _consumer(resolver_id="living_occupancy", *, kind="room_occupancy", params=(), scope=ROOM_A):
    return StagedSignalConsumer(resolver_id, kind, params, scope)


def test_same_signal_type_routes_two_distinct_contracts_to_exact_claims():
    occupancy = _contract()
    sleep = _contract(
        "activity.sleeping.indirect.v1",
        kind="activity",
        params=(("activity_id", "sleeping"),),
        assertion="active",
        confidence="routine_affinity",
    )
    consumers = (
        _consumer(),
        _consumer(
            "sleep_bedroom", kind="activity", params=(("activity_id", "sleeping"),), scope=ROOM_B
        ),
    )
    staged = stage_semantic_signal_routes((sleep, occupancy), consumers)
    assert staged.by_target[("room_occupancy", (), ROOM_A)].contract_id == occupancy.contract_id
    assert staged.by_target[("room_occupancy", (), ROOM_A)].contract_version == 1
    assert (
        staged.by_target[("activity", (("activity_id", "sleeping"),), ROOM_B)].resolver_id
        == "sleep_bedroom"
    )
    assert ("room_occupancy", (), ROOM_B) not in staged.by_target


@pytest.mark.parametrize("version", (None, 0, True, "2"))
def test_signal_contract_version_must_be_positive_integer(version):
    with pytest.raises(ValueError, match="contract version"):
        replace(_contract(), contract_version=version)


@pytest.mark.parametrize("profile", ["sleeping", "relax", "working"])
def test_all_approved_activity_profiles_route_only_to_matching_parameter(profile):
    contract = _contract(
        f"activity.{profile}.indirect.v1",
        kind="activity",
        params=(("activity_id", profile),),
        assertion="active",
        confidence="routine_affinity",
    )
    matching = _consumer(profile, kind="activity", params=(("activity_id", profile),))
    routes = stage_semantic_signal_routes((contract,), (matching,)).by_target
    assert routes[("activity", (("activity_id", profile),), ROOM_A)].resolver_id == profile
    assert len(routes) == 1
    other = _consumer("other", kind="activity", params=(("activity_id", "cooking"),))
    with pytest.raises(ValueError, match="no approved registered contract"):
        stage_semantic_signal_routes((contract,), (matching, other))


@pytest.mark.parametrize(
    "contract,error",
    [
        (_contract("unknown"), "unapproved"),
        (_contract(kind="presence"), "unapproved"),
        (_contract(assertion="absent"), "unapproved"),
        (_contract(confidence="routine_affinity"), "unapproved"),
        (_contract(params=(("activity_id", "sleeping"),)), "unapproved"),
        (
            RegisteredIndirectRoute(
                "occupancy.room_present.indirect.v1",
                "other",
                "room_occupancy",
                (),
                frozenset(("room",)),
                "present",
                "calibrated_probability",
            ),
            "unapproved",
        ),
        (
            RegisteredIndirectRoute(
                "occupancy.room_present.indirect.v1",
                TYPE,
                "room_occupancy",
                (),
                frozenset(("casa",)),
                "present",
                "calibrated_probability",
            ),
            "unapproved",
        ),
    ],
)
def test_unknown_or_mismatched_core_contract_rejects(contract, error):
    with pytest.raises(ValueError, match=error):
        stage_semantic_signal_routes((contract,), (_consumer(),))


def test_wrong_scope_and_duplicate_exact_target_reject():
    with pytest.raises(ValueError, match="scope"):
        stage_semantic_signal_routes((_contract(),), (_consumer(scope=CASA),))
    with pytest.raises(ValueError, match="Duplicate exact signal target"):
        stage_semantic_signal_routes((_contract(),), (_consumer(), _consumer("other")))
    with pytest.raises(ValueError, match="Duplicate signal contract"):
        stage_semantic_signal_routes((_contract(), _contract()), (_consumer(),))


def test_empty_index_and_immutable_route_boundary():
    staged = stage_semantic_signal_routes((), ())
    assert staged.by_target == {}
    with pytest.raises(ValueError, match="no approved registered contract"):
        stage_semantic_signal_routes((), (_consumer(),))
    with pytest.raises(TypeError):
        staged.by_target[("room_occupancy", (), ROOM_A)] = object()


@settings(max_examples=20)
@given(st.permutations(("living", "bedroom", "kitchen")))
def test_property_consumer_order_does_not_change_exact_route_inventory(rooms):
    consumers = tuple(_consumer(room, scope=Location("room", room_id=room)) for room in rooms)
    staged = stage_semantic_signal_routes((_contract(),), consumers)
    assert set(staged.by_target) == {
        ("room_occupancy", (), Location("room", room_id=room)) for room in rooms
    }
