"""Room-reference failures retain the identity needed for hold attribution."""

import pytest

from custom_components.heima.v3.runtime.declared_context_staging import (
    GuestStayDefaults,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    HaInventorySnapshot,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import Zone, stage_zones
from tests.v3.support.room_builders import stage_test_rooms


@pytest.mark.parametrize(
    ("stage", "code", "path", "kind", "object_id"),
    [
        (
            lambda rooms: stage_topology((Opening("owner", "missing", "door"),), rooms=rooms),
            "unknown_reference",
            "/room_id",
            "opening",
            "owner",
        ),
        (
            lambda rooms: stage_topology(
                (Opening("other", "living", "door", other_side="missing"),), rooms=rooms
            ),
            "unknown_reference",
            "/other_side",
            "opening",
            "other",
        ),
        (
            lambda rooms: stage_topology(
                (Opening("window", "living", "window", other_side="upper"),), rooms=rooms
            ),
            "invalid_value",
            "/type",
            "opening",
            "window",
        ),
        (
            lambda rooms: stage_zones(
                (Zone("missing", "Missing", frozenset({"absent"})),), (), rooms=rooms
            ),
            "unknown_reference",
            "/room_ids",
            "zone",
            "missing",
        ),
        (
            lambda rooms: stage_declared_context(
                (), GuestStayDefaults(("absent",)), rooms=rooms, ha_calendar_ids=frozenset()
            ),
            "unknown_reference",
            "/guest_room_ids",
            "guest_stay_defaults",
            "guest_stay_defaults",
        ),
    ],
)
def test_room_reference_failure_is_typed_and_bound(stage, code, path, kind, object_id):
    rooms = stage_test_rooms(
        (Room("living", "living", None, 0), Room("upper", "upper", None, 1)),
        ha_area_names={},
    )
    with pytest.raises(StagingFailure) as caught:
        stage(rooms)
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        code,
        path,
        {"reference_kind": "room"},
    )
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer2",
        kind,
        object_id,
    )


@pytest.mark.parametrize(
    ("snapshot", "definition", "expected_ids", "diagnostic"),
    [
        (HaInventorySnapshot(areas=(("new", None),)), None, (), False),
        (
            HaInventorySnapshot(areas=(("living", None),)),
            encode_layer2_definition("room", Room("living", "living", None, 0)),
            ("living",),
            False,
        ),
        (
            HaInventorySnapshot(),
            encode_layer2_definition("room", Room("living", "living", None, 0)),
            ("living",),
            True,
        ),
    ],
)
def test_held_room_emission_uses_committed_definition(
    snapshot, definition, expected_ids, diagnostic
):
    object_id = "new" if definition is None else "living"
    hold = ReconciliationHold("room", object_id, definition, "staging_error", ())
    staged = stage_rooms((), inventory=snapshot, holds=(hold,))
    assert tuple(staged.by_id) == expected_ids
    assert bool(staged.diagnostics) is diagnostic


def test_held_emission_processes_all_holds_and_preserves_room_fields():
    room = Room("living", "living", "Living", 2, "exterior")
    holds = (
        ReconciliationHold("sensor", "ignored", None, "staging_error", ()),
        ReconciliationHold("room", "new", None, "staging_error", ()),
        ReconciliationHold(
            "room", "living", encode_layer2_definition("room", room), "staging_error", ()
        ),
    )
    staged = stage_rooms((), inventory=HaInventorySnapshot(), holds=holds)
    assert staged.rooms == (room,)
    assert staged.diagnostics[0].field_path == "/ha_area_id"
