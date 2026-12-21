"""Layer-1 Zone membership and role staging contract."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.zone_staging import (
    Zone,
    ZoneRoleBinding,
    stage_zones,
)
from tests.v3.support.room_builders import stage_test_rooms


def _rooms():
    return stage_test_rooms(
        (
            Room("living", "living", "Living", 0),
            Room("bed", "bed", "Bedroom", 1),
            Room("garden", "garden", "Garden", 0, "exterior"),
        ),
        ha_area_names={},
    )


def test_zone_membership_and_default_role_are_resolved_from_rooms():
    zones = stage_zones((Zone("sleep", "Sleep", frozenset({"bed"})),), (), rooms=_rooms())
    assert zones.zone_ids == frozenset({"sleep"})
    assert zones.thermal_envelope_room_ids == frozenset({"living", "bed"})
    assert zones.by_id["sleep"].room_ids == frozenset({"bed"})
    with pytest.raises(TypeError):
        zones.by_id["other"] = Zone("other", "Other", frozenset({"living"}))


def test_explicit_thermal_role_selects_only_its_zone_and_security_is_independent():
    zones = (Zone("sleep", "Sleep", frozenset({"bed"})),)
    staged = stage_zones(
        zones,
        (
            ZoneRoleBinding("security_perimeter", "sleep"),
            ZoneRoleBinding("thermal_envelope", "sleep"),
        ),
        rooms=_rooms(),
    )
    assert staged.thermal_envelope_room_ids == frozenset({"bed"})


@pytest.mark.parametrize(
    ("zones", "roles", "message"),
    [
        (
            (Zone("a", "One", frozenset({"bed"})), Zone("a", "Two", frozenset({"living"}))),
            (),
            "Duplicate Zone id",
        ),
        (
            (Zone("a", " One ", frozenset({"bed"})), Zone("b", "one", frozenset({"living"}))),
            (),
            "Duplicate Zone display name",
        ),
        ((Zone("a", "One", frozenset({"missing"})),), (), "unregistered Room"),
        (
            (Zone("a", "One", frozenset({"garden"})),),
            (ZoneRoleBinding("thermal_envelope", "a"),),
            "exterior Room",
        ),
        (
            (Zone("a", "One", frozenset({"bed"})),),
            (ZoneRoleBinding("thermal_envelope", "a"), ZoneRoleBinding("thermal_envelope", "a")),
            "Duplicate Zone role",
        ),
        ((), (ZoneRoleBinding("security_perimeter", "missing"),), "unregistered Zone"),
    ],
)
def test_invalid_candidate_is_rejected(zones, roles, message):
    with pytest.raises(ValueError, match=message):
        stage_zones(zones, roles, rooms=_rooms())


@pytest.mark.parametrize("members", [frozenset(), frozenset({""})])
def test_membership_requires_nonempty_immutable_nonempty_ids(members):
    with pytest.raises((TypeError, ValueError)):
        Zone("a", "A", members)


@given(st.sets(st.sampled_from(("living", "bed", "garden")), min_size=1))
@settings(max_examples=30, derandomize=True)
def test_any_nonempty_registered_membership_stages_without_role(members):
    zone = Zone("any", "Any", frozenset(members))
    staged = stage_zones((zone,), (), rooms=_rooms())
    assert staged.by_id["any"] is zone
    assert staged.thermal_envelope_room_ids == frozenset({"living", "bed"})
