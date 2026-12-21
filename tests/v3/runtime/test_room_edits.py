"""Administrator Room edits bind to stored derivation answers."""

from dataclasses import asdict

import pytest

from custom_components.heima.v3.adapters.ha.object_websocket import _objects
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from tests.v3.support.successor_builders import successor_base, successor_edit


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


@pytest.mark.spec("CA4-255/S10")
def test_room_replace_stores_only_editable_difference_and_rejects_source_change():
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
