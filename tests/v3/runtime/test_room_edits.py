"""Administrator Room edits bind to stored derivation answers."""

from dataclasses import asdict, replace
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.object_websocket import _objects
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationKey,
    HaInventorySnapshot,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_record import (
    layer2_definitions,
    read_layer2_record,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import (
    _record_room_changes,
    decode_successor_change_set,
)
from tests.v3.support.first_start_builders import sample_states
from tests.v3.support.layer2_record_views import inventory_view
from tests.v3.support.successor_builders import successor_base, successor_edit, successor_preview


@pytest.mark.spec("CA4-255/S10")
@pytest.mark.spec("CA4-254/S12")
@pytest.mark.parametrize("operation", ("add", "remove"))
def test_first_start_room_add_or_remove_conflicts(operation):
    edit = {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "living",
        "operation": operation,
        "expected_fingerprint": None,
        "payload": None
        if operation == "remove"
        else asdict(successor_base()[0].registry.rooms.by_id["living"]),
    }
    with pytest.raises(StagingFailure) as failure:
        decode_change_set({"base_composed_generation_id": None, "edits": [edit]})
    assert (failure.value.code, failure.value.field_path) == ("conflict", "/object_kind")


@pytest.mark.spec("CA4-255/S10")
@pytest.mark.spec("CA4-254/S12")
@pytest.mark.parametrize("operation", ("add", "remove"))
def test_successor_room_add_or_remove_conflicts(operation):
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    edit = successor_edit("room", "living", room, operation, None)
    if operation == "add":
        edit["expected_fingerprint"] = None
        edit["payload"] = asdict(room)
    with pytest.raises(StagingFailure) as failure:
        decode_successor_change_set(
            {
                "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                "edits": [edit],
            },
            base,
        )
    assert (failure.value.code, failure.value.field_path) == ("conflict", "/object_kind")


@pytest.mark.parametrize(
    ("operation", "object_id", "payload", "expected"),
    (
        ("remove", "ha_area:missing", None, ("unknown_reference", "/object_id")),
        (
            "add",
            "ha_area:wrong",
            {"key": {"source": "ha_area", "source_id": "living"}},
            ("invalid_value", "/object_id"),
        ),
        (
            "add",
            "other:x",
            {"key": {"source": "other", "source_id": "x"}},
            ("invalid_value", "/payload/key"),
        ),
        (
            "replace",
            "ha_area:living",
            {"key": {"source": "ha_area", "source_id": "living"}},
            ("unsupported", "/operation"),
        ),
    ),
)
def test_exclusion_edit_validation(operation, object_id, payload, expected):
    base, _ = successor_base()
    candidate = {
        "owner_layer": "layer2",
        "object_kind": "derivation_exclusion",
        "object_id": object_id,
        "operation": operation,
        "expected_fingerprint": None,
        "payload": payload,
    }
    with pytest.raises(StagingFailure) as failure:
        decode_successor_change_set(
            {
                "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                "edits": [candidate],
            },
            base,
        )
    assert (failure.value.code, failure.value.field_path) == expected


def test_exclusion_of_underived_key_is_accepted():
    base, _ = successor_base()
    edit = {
        "owner_layer": "layer2",
        "object_kind": "derivation_exclusion",
        "object_id": "ha_area:future",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"key": {"source": "ha_area", "source_id": "future"}},
    }
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": base.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        base,
    )
    assert decoded.definitions.derivation_exclusions[0].key == DerivationKey("ha_area", "future")
    assert "future" not in successor_preview(base, edit, sample_states()).registry.rooms.by_id


@pytest.mark.spec("CA4-254/S12")
def test_suffixed_held_addition_requires_matching_exclusion_remove():
    base, _ = successor_base()
    inventory = inventory_view(read_layer2_record(base.records[0]))
    held = replace(
        inventory,
        snapshot=HaInventorySnapshot(areas=(("casa", None),)),
        holds=(ReconciliationHold("room", "casa_2", None, "staging_error", ()),),
    )
    exclusion = {
        "owner_layer": "layer2",
        "object_kind": "derivation_exclusion",
        "object_id": "ha_area:casa",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"key": {"source": "ha_area", "source_id": "casa"}},
    }
    envelope = {"base_composed_generation_id": base.producers.manifest.composed_generation_id}
    with patch(
        "custom_components.heima.v3.runtime.successor_change_set.layer2_definitions",
        return_value=replace(
            layer2_definitions(read_layer2_record(base.records[0])),
            inventory_snapshot=held.snapshot,
            reconciliation_holds=held.holds,
        ),
    ):
        with pytest.raises(StagingFailure) as failure:
            decode_successor_change_set({**envelope, "edits": [exclusion]}, base)
        assert (
            failure.value.owner_layer,
            failure.value.object_kind,
            failure.value.object_id,
            failure.value.field_path,
            failure.value.code,
        ) == ("layer2", "derivation_exclusion", "ha_area:casa", "/object_id", "conflict")
        remove_hold = successor_edit(
            "reconciliation_hold", "room:casa_2", held.holds[0], "remove", None
        )
        decoded = decode_successor_change_set({**envelope, "edits": [exclusion, remove_hold]}, base)
    assert decoded.definitions.reconciliation_holds == ()
    assert decoded.definitions.derivation_exclusions[0].key == DerivationKey("ha_area", "casa")
    assert "casa_2" not in {room.room_id for room in decoded.definitions.rooms}


@pytest.mark.spec("CA4-255/S10")
def test_room_replace_records_changed_field_and_rejects_source_change():
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    envelope = {"base_composed_generation_id": base.producers.manifest.composed_generation_id}
    changed = successor_edit(
        "room", "living", room, "replace", {**asdict(room), "display_name": "Lounge"}
    )
    decoded = decode_successor_change_set({**envelope, "edits": [changed]}, base)
    answer = next(
        answer
        for answer in decoded.definitions.derivation_answers
        if answer.key.source_id == "living"
    )
    assert answer.values == {"/display_name": "Lounge"}
    assert _objects(base, "room")[0]["editable_fields"] == ["/display_name", "/enclosure", "/floor"]
    source_change = successor_edit(
        "room", "living", room, "replace", {**asdict(room), "ha_area_id": "other"}
    )
    with pytest.raises(StagingFailure) as failure:
        decode_successor_change_set({**envelope, "edits": [source_change]}, base)
    assert (failure.value.code, failure.value.field_path) == ("unsupported", "/ha_area_id")


@pytest.mark.spec("CA4-255/S3")
@pytest.mark.parametrize(
    ("initial", "replacement", "expected"),
    (
        (
            {"floor": 2, "enclosure": "exterior"},
            {"display_name": "Lounge"},
            {"/floor": 2, "/enclosure": "exterior", "/display_name": "Lounge"},
        ),
        (
            {"enclosure": "exterior"},
            {"enclosure": "interior"},
            {"/display_name": "Living", "/enclosure": "interior"},
        ),
        ({"floor": 2}, {"floor": 0}, {"/display_name": "Living", "/floor": 0}),
        ({"floor": 2}, {"display_name": "Lounge"}, {"/floor": 2, "/display_name": "Lounge"}),
    ),
)
def test_room_replace_changes_only_recorded_fields(initial, replacement, expected):
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    first = successor_preview(
        base,
        successor_edit("room", "living", room, "replace", {**asdict(room), **initial}),
        sample_states(),
    )
    active_room = first.registry.rooms.by_id["living"]
    edit = successor_edit(
        "room", "living", active_room, "replace", {**asdict(active_room), **replacement}
    )
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": first.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        first,
    )
    answer = next(
        answer
        for answer in decoded.definitions.derivation_answers
        if answer.key.source_id == "living"
    )
    assert answer.values == expected
    if replacement == {"floor": 0}:
        later = stage_rooms(
            (active_room,),
            inventory=HaInventorySnapshot(areas=(("living", "ground"),), floors=(("ground", 3),)),
            answers=decoded.definitions.derivation_answers,
        )
        assert later.by_id["living"].floor == 0


@pytest.mark.spec("CA4-255/S3")
def test_room_replace_keeps_recorded_default_when_other_field_changes():
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    raised = successor_preview(
        base,
        successor_edit("room", "living", room, "replace", {**asdict(room), "floor": 2}),
        sample_states(),
    )
    raised_room = raised.registry.rooms.by_id["living"]
    recorded_default = successor_preview(
        raised,
        successor_edit(
            "room", "living", raised_room, "replace", {**asdict(raised_room), "floor": 0}
        ),
        sample_states(),
    )
    current = recorded_default.registry.rooms.by_id["living"]
    edit = successor_edit(
        "room", "living", current, "replace", {**asdict(current), "display_name": "Lounge"}
    )
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": recorded_default.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        recorded_default,
    )
    answer = next(
        answer
        for answer in decoded.definitions.derivation_answers
        if answer.key.source_id == "living"
    )
    assert answer.values["/floor"] == 0


@pytest.mark.spec("CA4-255/S3")
@pytest.mark.parametrize(
    ("replacement", "expected"),
    (
        (Room("living", "living", None, 0), None),
        (Room("living", "living", "Lounge", 0), {"/display_name": "Lounge"}),
    ),
)
def test_room_replace_without_prior_answer_records_only_changed_value(replacement, expected):
    key = DerivationKey("ha_area", "living")
    previous = Room("living", "living", None, 0)
    answer = _record_room_changes(key, None, previous, replacement)
    assert (None if answer is None else answer.values) == expected


@pytest.mark.spec("CA4-255/S3")
@given(floor=st.integers(min_value=-100, max_value=100))
@settings(max_examples=30)
def test_unrelated_room_name_edit_preserves_any_recorded_floor(floor):
    key = DerivationKey("ha_area", "living")
    prior = DerivationAnswer(key, {"/floor": floor})
    room = Room("living", "living", None, floor)
    answer = _record_room_changes(key, prior, room, Room("living", "living", "Lounge", floor))
    assert answer is not None
    assert answer.values["/floor"] == floor
