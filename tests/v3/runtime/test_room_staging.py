"""Stored HA area inventory determines the staged Room generation."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationKey,
    HaInventorySnapshot,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.room_staging import stage_rooms
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology


@pytest.mark.spec("CA4-255/S1")
@pytest.mark.spec("CA4-255/S7")
def test_snapshot_areas_create_rooms_even_when_empty_and_no_floors():
    areas = ("bed", "hall", "kitchen", "living", "store")
    staged = stage_rooms(
        (), inventory=HaInventorySnapshot(areas=tuple((area, None) for area in areas))
    )
    assert tuple(room.room_id for room in staged.rooms) == areas
    assert all(room.floor == 0 and room.enclosure == "interior" for room in staged.rooms)


@pytest.mark.spec("CA4-255/S2")
def test_floorless_room_is_valid_location_but_opening_stops_at_its_field():
    snapshot = HaInventorySnapshot(
        areas=(("taverna", "basement"), ("unplaced", None)),
        floors=(("basement", -1),),
    )
    staged = stage_rooms((), inventory=snapshot)
    assert staged.by_id["taverna"].floor == -1
    assert staged.by_id["unplaced"].floor is None
    assert "unplaced" in staged.room_ids
    with pytest.raises(StagingFailure, match="floor to indicate") as failure:
        stage_topology((Opening("door", "taverna", "door", None, "unplaced", None),), rooms=staged)
    assert failure.value.field_path == "/other_side"


@pytest.mark.spec("CA4-255/S3")
def test_recorded_floor_wins_over_changed_ha_level():
    answer = DerivationAnswer(DerivationKey("ha_area", "taverna"), {"/floor": 2})
    snapshot = HaInventorySnapshot(areas=(("taverna", "basement"),), floors=(("basement", -1),))
    assert stage_rooms((), inventory=snapshot, answers=(answer,)).by_id["taverna"].floor == 2


@pytest.mark.spec("CA4-255/S6")
def test_reserved_outside_id_takes_first_suffix():
    staged = stage_rooms((), inventory=HaInventorySnapshot(areas=(("outside", None),)))
    assert staged.by_id["outside_2"].ha_area_id == "outside"


@pytest.mark.spec("CA4-255/S18")
def test_staging_uses_no_live_area_name_and_checks_only_explicit_names():
    snapshot = HaInventorySnapshot(areas=(("a", None), ("b", None)))
    assert stage_rooms((), inventory=snapshot).room_ids == frozenset({"a", "b"})
    answers = (
        DerivationAnswer(DerivationKey("ha_area", "a"), {"/display_name": "Same"}),
        DerivationAnswer(DerivationKey("ha_area", "b"), {"/display_name": "same"}),
    )
    with pytest.raises(StagingFailure) as failure:
        stage_rooms((), inventory=snapshot, answers=answers)
    assert (failure.value.code, failure.value.field_path) == ("duplicate", "/display_name")


def test_invalid_answer_reverts_to_default_with_staging_diagnostic():
    snapshot = HaInventorySnapshot(areas=(("a", None),))
    answer = DerivationAnswer(DerivationKey("ha_area", "a"), {"/floor": "unknown"})
    staged = stage_rooms((), inventory=snapshot, answers=(answer,))
    assert staged.by_id["a"].floor == 0
    assert [(item.object_id, item.field_path, item.code) for item in staged.diagnostics] == [
        ("a", "/floor", "invalid_value")
    ]


@pytest.mark.spec("CA4-255/S3")
def test_invalid_room_answer_reaches_preview_warning():
    inventory = HaInventorySnapshot(areas=(("a", None),))
    answer = DerivationAnswer(DerivationKey("ha_area", "a"), {"/floor": "unknown"})
    definitions = RegistryDefinitions(
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        GuestStayDefaults(()),
        inventory_snapshot=inventory,
        derivation_answers=(answer,),
    )
    candidate = stage_registry_candidate(
        "rooms",
        definitions,
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
    )
    preview = stage_change_set_preview(candidate, labels={})
    assert preview.registry.rooms.by_id["a"].floor == 0
    assert [warning.as_dict() for warning in preview.warnings] == [
        {
            "owner_layer": "layer2",
            "object_kind": "room",
            "object_id": "a",
            "field_path": "/floor",
            "code": "invalid_value",
            "params": {},
        }
    ]


@given(ids=st.lists(st.text(alphabet="abc", min_size=1, max_size=4), unique=True, max_size=8))
@settings(max_examples=25)
def test_area_order_derives_the_same_room_ids(ids):
    ordered = tuple(sorted(ids))
    snapshot = HaInventorySnapshot(areas=tuple((area, None) for area in ordered))
    staged = stage_rooms((), inventory=snapshot)
    restaged = stage_rooms(staged.rooms, inventory=snapshot)
    assert staged.rooms == restaged.rooms
