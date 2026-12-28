"""Exclusion edit decisions and typed error identity."""

from dataclasses import asdict, replace
from unittest.mock import patch

import pytest

from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationExclusion,
    DerivationKey,
    HaInventorySnapshot,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_record import (
    layer2_definitions,
    read_layer2_record,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from tests.v3.support.successor_builders import exclusion_edit, successor_base, successor_edit


def _decode(base, edits, inventory=None):
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": edits,
    }
    if inventory is None:
        return decode_successor_change_set(request, base)
    with patch(
        "custom_components.heima.v3.runtime.successor_change_set.layer2_definitions",
        return_value=inventory,
    ):
        return decode_successor_change_set(request, base)


def _inventory(base, **changes):
    stored = layer2_definitions(read_layer2_record(base.records[0]))
    names = {
        "snapshot": "inventory_snapshot",
        "holds": "reconciliation_holds",
        "exclusions": "derivation_exclusions",
    }
    return replace(stored, **{names.get(key, key): value for key, value in changes.items()})


def _assert_error(base, edits, inventory, object_id, field_path, code):
    with pytest.raises(StagingFailure) as caught:
        _decode(base, edits, inventory)
    error = caught.value
    assert (
        error.owner_layer,
        error.object_kind,
        error.object_id,
        error.field_path,
        error.code,
    ) == ("layer2", "derivation_exclusion", object_id, field_path, code)


@pytest.mark.parametrize(
    ("excluded_area", "operation"), [("living", "remove"), ("future", "replace")]
)
def test_room_replace_with_exclusion_has_one_active_to_candidate_diff(excluded_area, operation):
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    edits = [
        successor_edit(
            "room", "living", room, "replace", {**asdict(room), "display_name": "Lounge"}
        ),
        exclusion_edit(excluded_area),
    ]
    edits.sort(key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"]))
    decoded = _decode(base, edits)
    room_diffs = [
        diff
        for diff in decoded.changes
        if diff["owner_layer"] == "layer2"
        and diff["object_kind"] == "room"
        and diff["object_id"] == "living"
    ]
    assert len(room_diffs) == 1
    assert room_diffs[0]["operation"] == operation


@pytest.mark.parametrize(
    ("payload", "valid"),
    [
        pytest.param({"key": {"source": "ha_area", "source_id": "future"}}, True, id="all-true"),
        pytest.param(None, False, id="payload-dict-false"),
        pytest.param(
            {"key": {"source": "ha_area", "source_id": "future"}, "extra": 1},
            False,
            id="outer-shape-false",
        ),
        pytest.param({"key": None}, False, id="key-dict-false"),
        pytest.param({"key": {"source": "ha_area"}}, False, id="key-shape-false"),
    ],
)
def test_exclusion_payload_shape_mcdc(payload, valid):
    base, _ = successor_base()
    edit = exclusion_edit("future")
    edit["payload"] = payload
    if valid:
        assert _decode(base, [edit]).definitions.derivation_exclusions == (
            DerivationExclusion(DerivationKey("ha_area", "future")),
        )
    else:
        _assert_error(base, [edit], None, "ha_area:future", "/payload", "invalid_value")


@pytest.mark.parametrize(
    ("source", "source_id", "valid"),
    [
        pytest.param("ha_area", "future", True, id="all-true"),
        pytest.param(None, "future", False, id="source-text-false"),
        pytest.param("other", "future", False, id="source-member-false"),
        pytest.param("ha_area", None, False, id="id-text-false"),
        pytest.param("ha_area", "", False, id="id-nonempty-false"),
    ],
)
def test_exclusion_key_validity_mcdc(source, source_id, valid):
    base, _ = successor_base()
    edit = exclusion_edit("future")
    edit["payload"] = {"key": {"source": source, "source_id": source_id}}
    if valid:
        assert _decode(base, [edit]).definitions.derivation_exclusions
    else:
        _assert_error(base, [edit], None, "ha_area:future", "/payload/key", "invalid_value")


@pytest.mark.parametrize(
    ("hold_kind", "hold_id", "remove_hold", "conflict"),
    [
        pytest.param("room", "casa_2", False, True, id="matching-room-without-remove"),
        pytest.param("sensor", "casa_2", False, False, id="kind-false"),
        pytest.param("room", "casa_3", False, False, id="key-match-false"),
        pytest.param("room", "casa_2", True, False, id="remove-present"),
    ],
)
def test_exclusion_hold_match_and_remove_mcdc(hold_kind, hold_id, remove_hold, conflict):
    base, _ = successor_base()
    hold = ReconciliationHold(hold_kind, hold_id, None, "staging_error", ())
    inventory = _inventory(
        base,
        snapshot=HaInventorySnapshot(areas=(("casa", None),)),
        holds=(hold,),
    )
    edit = exclusion_edit("casa")
    edits = [edit]
    if remove_hold:
        edits.append(successor_edit("reconciliation_hold", f"room:{hold_id}", hold, "remove", None))
    if conflict:
        _assert_error(base, edits, inventory, "ha_area:casa", "/object_id", "conflict")
    else:
        decoded = _decode(base, edits, inventory)
        assert decoded.definitions.derivation_exclusions == (
            DerivationExclusion(DerivationKey("ha_area", "casa")),
        )
        if remove_hold:
            assert decoded.definitions.reconciliation_holds == ()


@pytest.mark.parametrize(
    ("operation", "fingerprint", "payload", "field_path", "code"),
    [
        (
            "add",
            "stale",
            {"key": {"source": "ha_area", "source_id": "future"}},
            "/expected_fingerprint",
            "invalid_value",
        ),
        ("remove", "correct", {}, "/payload", "invalid_value"),
        ("remove", "stale", None, "/expected_fingerprint", "conflict"),
    ],
)
def test_exclusion_typed_errors(operation, fingerprint, payload, field_path, code):
    base, _ = successor_base()
    exclusion = DerivationExclusion(DerivationKey("ha_area", "future"))
    inventory = _inventory(base, exclusions=(exclusion,))
    actual = object_definition_fingerprint("derivation_exclusion", exclusion)
    edit = exclusion_edit(
        "future",
        operation=operation,
        fingerprint=actual if fingerprint == "correct" else fingerprint,
        payload=payload,
    )
    _assert_error(base, [edit], inventory, "ha_area:future", field_path, code)
