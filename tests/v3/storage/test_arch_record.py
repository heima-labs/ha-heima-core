"""ARCH record frame, L3 emptiness and L6 recipient round trips."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.layer6_recipient_staging import (
    NotificationEndpoint,
    NotificationRecipient,
    read_layer6_frame,
    recipient_definitions,
    stage_layer6_recipients,
)
from custom_components.heima.v3.storage.empty_layer_generation import (
    restage_empty_layer3_generation,
    stage_empty_layer3_generation,
    stage_empty_layer5_generation,
)
from custom_components.heima.v3.storage.layer_record import build_layer_record, read_layer_record
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition


def _recipient(recipient_id: str) -> NotificationRecipient:
    return NotificationRecipient(
        recipient_id,
        None,
        (NotificationEndpoint("notify.mobile_app_phone", True),),
        True,
    )


def test_arch_s4_s6_empty_records_are_exact_and_plain():
    layer3 = stage_empty_layer3_generation()
    layer6 = stage_layer6_recipients(frozenset())[1]
    for layer, record in (("layer3", layer3), ("layer6", layer6)):
        assert record.definition_bytes == canonical_json_bytes(
            {"layer": layer, "objects": [], "inputs": {}, "assigned": {}}
        )
        digest = sha256(record.definition_bytes).hexdigest()
        assert record.ref.generation_id == f"{layer}-{digest}"
        assert record.ref.definition_fingerprint == digest
        assert all(
            marker not in record.definition_bytes
            for marker in (b"$type", b"$fields", b"$set", b"$map", b"$bytes")
        )
    assert (
        restage_empty_layer3_generation(StoredLayerDefinition(layer3.ref, layer3.definition_bytes))
        == layer3
    )
    assert stage_empty_layer5_generation().definition_bytes == canonical_json_bytes(
        {"layer": "layer5", "definitions": []}
    )


def test_arch_s4_layer6_round_trip_and_canonical_order():
    first = _recipient("z")
    staged = stage_layer6_recipients(
        frozenset(),
        edits=(
            {
                "object_id": "z",
                "operation": "add",
                "payload": {
                    "recipient_id": "z",
                    "ha_person_id": None,
                    "endpoints": [{"service": "notify.mobile_app_phone", "supports_actions": True}],
                    "administrator": True,
                },
            },
        ),
        notify_services=frozenset({"mobile_app_phone"}),
    )[1]
    assert recipient_definitions(staged) == (first,)
    second = _recipient("a")
    record = build_layer_record(
        "layer6",
        (
            (
                "recipient",
                item.recipient_id,
                {
                    "recipient_id": item.recipient_id,
                    "ha_person_id": None,
                    "endpoints": [{"service": "notify.mobile_app_phone", "supports_actions": True}],
                    "administrator": True,
                },
                {},
            )
            for item in (first, second)
        ),
        {},
        {},
    )
    assert recipient_definitions(record) == (second, first)
    assert [item.object_id for item in read_layer6_frame(record).objects] == ["a", "z"]
    assert all(
        marker not in record.definition_bytes
        for marker in (b"$type", b"$fields", b"$set", b"$map", b"$bytes")
    )


@given(st.lists(st.text(alphabet="aAzZ09_", min_size=1, max_size=5), unique=True, max_size=8))
@settings(max_examples=40, deadline=None)
def test_arch_s4_builder_order_is_permutation_invariant(ids):
    objects = [("recipient", value, {"recipient_id": value}, {}) for value in ids]
    forward = build_layer_record("layer6", objects, {}, {})
    reverse = build_layer_record("layer6", reversed(objects), {}, {})
    assert forward == reverse
    assert [item.object_id for item in read_layer_record(forward, "layer6").objects] == sorted(ids)


def test_arch_s4_builder_orders_by_kind_then_id():
    objects = [("b_kind", "a", {}, {}), ("a_kind", "z", {}, {})]
    frame = read_layer_record(build_layer_record("layer6", objects, {}, {}), "layer6")
    assert frame.layer == "layer6"
    assert [(item.object_kind, item.object_id) for item in frame.objects] == [
        ("a_kind", "z"),
        ("b_kind", "a"),
    ]


@pytest.mark.parametrize(("field", "value"), (("object_kind", 1), ("object_id", 1)))
def test_arch_s6_frame_rejects_non_text_identity(field, value):
    row = {"object_kind": "kind", "object_id": "id", "definition": {}, "assigned": {}}
    row[field] = value
    raw = {"layer": "layer6", "objects": [row], "inputs": {}, "assigned": {}}
    base = stage_layer6_recipients(frozenset())[1]
    with pytest.raises(ValueError, match="identity"):
        read_layer_record(StoredLayerDefinition(base.ref, canonical_json_bytes(raw)), "layer6")


@pytest.mark.parametrize(
    ("kind", "object_id", "valid"),
    (
        ("recipient", "a", True),
        ("", "a", False),
        ("recipient", "", False),
        ("recipient", "same", False),
    ),
)
def test_arch_s4_builder_identity_mcdc(kind, object_id, valid):
    objects = [("recipient", "same", {}, {}), (kind, object_id, {}, {})]
    if valid:
        assert (
            len(read_layer_record(build_layer_record("layer6", objects, {}, {}), "layer6").objects)
            == 2
        )
    else:
        with pytest.raises(ValueError):
            build_layer_record("layer6", objects, {}, {})


@pytest.mark.parametrize(
    "change",
    (
        "wrong_layer",
        "extra_top",
        "missing_top",
        "extra_object",
        "missing_object",
        "empty_id",
        "non_object_definition",
        "non_object_inputs",
        "unsorted",
        "duplicate",
        "wrong_kind",
        "assigned",
        "old_l3",
        "old_l6",
    ),
)
def test_arch_s6_frame_rejects_invalid_record(change):
    raw = {
        "layer": "layer6",
        "objects": [
            {
                "object_kind": "recipient",
                "object_id": "a",
                "definition": {
                    "recipient_id": "a",
                    "ha_person_id": None,
                    "endpoints": [],
                    "administrator": True,
                },
                "assigned": {},
            }
        ],
        "inputs": {},
        "assigned": {},
    }
    raw = deepcopy(raw)
    if change == "wrong_layer":
        raw["layer"] = "layer3"
    elif change == "extra_top":
        raw["extra"] = 1
    elif change == "missing_top":
        del raw["inputs"]
    elif change == "extra_object":
        raw["objects"][0]["extra"] = 1
    elif change == "missing_object":
        del raw["objects"][0]["assigned"]
    elif change == "empty_id":
        raw["objects"][0]["object_id"] = ""
    elif change == "non_object_definition":
        raw["objects"][0]["definition"] = []
    elif change == "non_object_inputs":
        raw["inputs"] = []
    elif change == "unsorted":
        other = deepcopy(raw["objects"][0])
        other["object_id"] = "b"
        raw["objects"].insert(0, other)
    elif change == "duplicate":
        raw["objects"].append(deepcopy(raw["objects"][0]))
    elif change == "wrong_kind":
        raw["objects"][0]["object_kind"] = "sensor"
    elif change == "assigned":
        raw["objects"][0]["assigned"] = {"unexpected": True}
    elif change == "old_l3":
        raw = {"layer": "layer3", "definitions": []}
    elif change == "old_l6":
        raw = {"layer": "layer6", "recipients": []}
    base = stage_layer6_recipients(frozenset())[1]
    stored = StoredLayerDefinition(base.ref, canonical_json_bytes(raw))
    with pytest.raises(ValueError):
        if change == "old_l3":
            read_layer_record(stored, "layer3")
        else:
            read_layer6_frame(stored)


@pytest.mark.parametrize(
    ("change", "valid"),
    (
        ("valid", True),
        ("top_list", False),
        ("extra_top", False),
        ("raw_layer", False),
        ("ref_layer", False),
        ("objects_list", False),
        ("inputs_list", False),
        ("assigned_list", False),
        ("object_list", False),
        ("object_extra", False),
        ("kind_number", False),
        ("kind_empty", False),
        ("id_number", False),
        ("id_empty", False),
        ("definition_list", False),
        ("object_assigned_list", False),
        ("ordered_pair", True),
        ("reversed_pair", False),
        ("l6_inputs", False),
        ("l6_assigned", False),
        ("l6_kind", False),
        ("l6_object_assigned", False),
    ),
)
def test_arch_s6_frame_mcdc(change, valid):
    base = stage_layer6_recipients(frozenset())[1]
    row = {
        "object_kind": "recipient",
        "object_id": "a",
        "definition": {
            "recipient_id": "a",
            "ha_person_id": None,
            "endpoints": [],
            "administrator": True,
        },
        "assigned": {},
    }
    raw = {"layer": "layer6", "objects": [row], "inputs": {}, "assigned": {}}
    raw = deepcopy(raw)
    ref = base.ref
    if change == "top_list":
        raw = []
    elif change == "extra_top":
        raw["extra"] = 1
    elif change == "raw_layer":
        raw["layer"] = "layer3"
    elif change == "ref_layer":
        ref = replace(ref, layer="layer3")
    elif change == "objects_list":
        raw["objects"] = {}
    elif change == "inputs_list":
        raw["inputs"] = []
    elif change == "assigned_list":
        raw["assigned"] = []
    elif change == "object_list":
        raw["objects"][0] = []
    elif change == "object_extra":
        raw["objects"][0]["extra"] = 1
    elif change == "kind_number":
        raw["objects"][0]["object_kind"] = 1
    elif change == "kind_empty":
        raw["objects"][0]["object_kind"] = ""
    elif change == "id_number":
        raw["objects"][0]["object_id"] = 1
    elif change == "id_empty":
        raw["objects"][0]["object_id"] = ""
    elif change == "definition_list":
        raw["objects"][0]["definition"] = []
    elif change == "object_assigned_list":
        raw["objects"][0]["assigned"] = []
    elif change in ("ordered_pair", "reversed_pair"):
        second = deepcopy(row)
        second["object_id"] = "b"
        second["definition"]["recipient_id"] = "b"
        raw["objects"] = [row, second] if change == "ordered_pair" else [second, row]
    elif change == "l6_inputs":
        raw["inputs"] = {"unexpected": True}
    elif change == "l6_assigned":
        raw["assigned"] = {"unexpected": True}
    elif change == "l6_kind":
        raw["objects"][0]["object_kind"] = "sensor"
    elif change == "l6_object_assigned":
        raw["objects"][0]["assigned"] = {"unexpected": True}
    stored = StoredLayerDefinition(ref, canonical_json_bytes(raw))
    if valid:
        assert len(read_layer6_frame(stored).objects) == len(raw["objects"])
    else:
        with pytest.raises(ValueError):
            read_layer6_frame(stored)


@pytest.mark.parametrize(
    ("layer", "change"),
    (
        ("layer3", "valid"),
        ("layer3", "ref"),
        ("layer3", "bytes"),
        ("layer6", "valid"),
        ("layer6", "ref"),
        ("layer6", "bytes"),
    ),
)
def test_arch_s6_restage_identity_mcdc(layer, change):
    if layer == "layer3":
        record = stage_empty_layer3_generation()
    else:
        record = stage_layer6_recipients(frozenset())[1]
    ref = replace(record.ref, generation_id="other") if change == "ref" else record.ref
    raw = record.definition_bytes + b" " if change == "bytes" else record.definition_bytes
    stored = StoredLayerDefinition(ref, raw)
    if change == "valid":
        if layer == "layer3":
            assert restage_empty_layer3_generation(stored) == record
        else:
            assert stage_layer6_recipients(frozenset(), stored=stored, bootstrap=True)[1] == record
    else:
        with pytest.raises(ValueError):
            if layer == "layer3":
                restage_empty_layer3_generation(stored)
            else:
                stage_layer6_recipients(frozenset(), stored=stored, bootstrap=True)
