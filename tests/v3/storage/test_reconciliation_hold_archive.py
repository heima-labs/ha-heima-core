"""The optional Room hold archive accepts only the closed stored shape."""

import json
from copy import deepcopy

import pytest

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.ha_inventory_snapshot import ReconciliationHold
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.registry_definition_fingerprint import (
    project_registry_definition,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.storage.decode_layer2_inventory import _decode_reconciliation_holds


def _stored_hold():
    room = Room("living", "living", "Living", 0)
    return json.loads(
        canonical_json_bytes(
            project_registry_definition(
                ReconciliationHold(
                    "room", "living", encode_layer2_definition("room", room), "staging_error", ()
                )
            )
        )
    )


def test_absent_hold_field_decodes_empty_and_valid_hold_round_trips():
    assert _decode_reconciliation_holds({}) == ()
    hold = _decode_reconciliation_holds({"reconciliation_holds": [_stored_hold()]})[0]
    assert (hold.object_kind, hold.object_id, hold.cause, hold.consumers) == (
        "room",
        "living",
        "staging_error",
        (),
    )
    assert hold.held_definition == encode_layer2_definition(
        "room", Room("living", "living", "Living", 0)
    )


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("object_kind", "sensor"),
        ("object_id", ""),
        ("cause", "impact"),
        ("consumers", [["reaction", "authored"]]),
        ("held_definition", []),
        ("held_definition", {"wrong": []}),
        ("held_definition", {"$map": [["room_id", "other"]]}),
    ],
)
def test_invalid_hold_field_is_rejected(field, replacement):
    raw = deepcopy(_stored_hold())
    raw["$fields"][field] = replacement
    with pytest.raises(ValueError):
        _decode_reconciliation_holds({"reconciliation_holds": [raw]})


def test_hold_array_and_canonical_unique_order_are_required():
    raw = _stored_hold()
    with pytest.raises(ValueError):
        _decode_reconciliation_holds({"reconciliation_holds": {}})
    with pytest.raises(ValueError):
        _decode_reconciliation_holds({"reconciliation_holds": [raw, raw]})


@pytest.mark.parametrize("object_id", ["", 42])
def test_held_addition_still_requires_a_text_object_id(object_id):
    raw = deepcopy(_stored_hold())
    raw["$fields"]["held_definition"] = None
    raw["$fields"]["object_id"] = object_id
    with pytest.raises(ValueError):
        _decode_reconciliation_holds({"reconciliation_holds": [raw]})
