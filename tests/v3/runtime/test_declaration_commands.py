"""Panel declarations start at save time and are admitted by backend roles."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.declaration_commands import (
    prepare_household_declaration,
    prepare_household_declaration_end,
)
from custom_components.heima.v3.runtime.declared_context_staging import (
    GuestStayDefaults,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.room_staging import Room
from tests.v3.support.room_builders import stage_test_rooms

START = EvidenceInstant("2026-10-23T10:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-23T11:00:00.000000+00:00")
END = EvidenceInstant("2026-10-23T12:00:00.000000+00:00")
RESIDENT = UserActor("resident", False)
ADMIN = UserActor("none", True)


def _staged():
    rooms = stage_test_rooms(
        (Room("bed", "bed", "Bedroom", 0), Room("living", "living", "Living", 1)),
        ha_area_names={},
    )
    return stage_declared_context(
        (), GuestStayDefaults(("bed",)), rooms=rooms, ha_calendar_ids=frozenset()
    )


def _declare(**overrides):
    args = dict(
        staged=_staged(),
        actor=RESIDENT,
        actor_ref="user.alex",
        declaration_id="d1",
        fact_type="household.guest_stay",
        saved_at=START,
        end=None,
        guest_room_ids=None,
    )
    args.update(overrides)
    return prepare_household_declaration(**args)


@pytest.mark.parametrize(
    ("actor", "allowed"),
    [
        (RESIDENT, True),
        (ADMIN, True),
        (UserActor("guest", True), True),
        (UserActor("guest", False), False),
        (UserActor("none", False), False),
    ],
)
def test_declaration_authority_decision_table(actor, allowed):
    if allowed:
        assert _declare(actor=actor).declared_by == "user.alex"
    else:
        with pytest.raises(PermissionError, match="residents and HA administrators"):
            _declare(actor=actor)


def test_guest_stay_uses_defaults_or_explicit_rooms_and_starts_at_save_instant():
    default = _declare()
    assert (default.start, default.end, default.guest_room_ids, default.revision) == (
        START,
        None,
        ("bed",),
        1,
    )
    explicit = _declare(guest_room_ids=("living",))
    assert explicit.guest_room_ids == ("living",)
    assert _declare(guest_room_ids=()).guest_room_ids == ()
    with pytest.raises(ValueError, match="unknown Rooms"):
        _declare(guest_room_ids=("missing",))
    with pytest.raises(ValueError, match="immutable Room ids"):
        _declare(guest_room_ids=(["bed"],))


def test_planned_absence_requires_end_and_no_guest_rooms():
    absence = _declare(fact_type="household.planned_absence", end=END)
    assert (absence.start, absence.end, absence.guest_room_ids) == (START, END, ())
    with pytest.raises(ValueError, match="needs an end"):
        _declare(fact_type="household.planned_absence")
    with pytest.raises(ValueError, match="no guest rooms"):
        _declare(fact_type="household.planned_absence", end=END, guest_room_ids=("bed",))
    with pytest.raises(ValueError, match="follow start"):
        _declare(fact_type="household.planned_absence", end=START)


def test_end_requires_current_revision_active_instant_and_authority():
    declaration = _declare(end=END)
    ended = prepare_household_declaration_end(
        declaration, actor=RESIDENT, expected_revision=1, saved_at=LATER
    )
    assert (ended.start, ended.end, ended.revision) == (START, LATER, 2)
    assert declaration.end == END and declaration.revision == 1
    with pytest.raises(ValueError, match="Stale"):
        prepare_household_declaration_end(
            declaration, actor=RESIDENT, expected_revision=0, saved_at=LATER
        )
    with pytest.raises(PermissionError):
        prepare_household_declaration_end(
            declaration, actor=UserActor("guest", False), expected_revision=1, saved_at=LATER
        )
    for instant in (START, END):
        with pytest.raises(ValueError, match="not active"):
            prepare_household_declaration_end(
                declaration, actor=RESIDENT, expected_revision=1, saved_at=instant
            )


@given(st.integers(min_value=1, max_value=59))
def test_any_end_inside_active_hour_preserves_start_and_increments_revision(minute):
    declaration = _declare(end=END)
    saved = EvidenceInstant(f"2026-10-23T10:{minute:02d}:00.000000+00:00")
    ended = prepare_household_declaration_end(
        declaration, actor=ADMIN, expected_revision=1, saved_at=saved
    )
    assert ended.start == START and ended.end == saved and ended.revision == 2
