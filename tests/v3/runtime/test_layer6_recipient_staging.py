"""Recipient generation rules and CA4-227 staging modes."""

import json
from dataclasses import asdict

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.layer6_recipient_staging import (
    NotificationEndpoint,
    NotificationRecipient,
    stage_layer6_recipients,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure


def recipient(recipient_id="r1", person="p1", endpoints=None, administrator=False):
    return NotificationRecipient(
        recipient_id,
        person,
        (NotificationEndpoint("notify.mobile_app_phone", False),)
        if endpoints is None
        else endpoints,
        administrator,
    )


def edit(value, operation="add", object_id=None):
    return {
        "owner_layer": "layer6",
        "object_kind": "recipient",
        "object_id": object_id or value.recipient_id,
        "operation": operation,
        "expected_fingerprint": None,
        "payload": json.loads(json.dumps(asdict(value))),
    }


def stage(
    *edits,
    persons=frozenset({"p1", "p2"}),
    services=frozenset({"mobile_app_phone"}),
    stored=None,
    bootstrap=False,
):
    return stage_layer6_recipients(
        persons, stored=stored, edits=tuple(edits), notify_services=services, bootstrap=bootstrap
    )


def assert_error(failure, code, path, params, object_id):
    error = failure.value.as_error().as_dict()
    assert error == {
        "owner_layer": "layer6",
        "object_kind": "recipient",
        "object_id": object_id,
        "field_path": path,
        "code": code,
        "params": params,
    }


@pytest.mark.parametrize(
    ("name", "edits", "persons", "services", "code", "path", "params", "object_id"),
    [
        (
            "duplicate_recipient_id",
            (edit(recipient()), edit(recipient())),
            {"p1"},
            {"mobile_app_phone"},
            "duplicate",
            "/recipient_id",
            {},
            "r1",
        ),
        (
            "id_mismatch",
            (edit(recipient(), object_id="other"),),
            {"p1"},
            {"mobile_app_phone"},
            "conflict",
            "/recipient_id",
            {},
            "other",
        ),
        (
            "same_person",
            (edit(recipient()), edit(recipient("r2"))),
            {"p1"},
            {"mobile_app_phone"},
            "duplicate",
            "/ha_person_id",
            {},
            "r2",
        ),
        (
            "missing_person",
            (edit(recipient()),),
            set(),
            {"mobile_app_phone"},
            "unknown_reference",
            "/ha_person_id",
            {"reference_kind": "person"},
            "r1",
        ),
        (
            "person_required",
            (edit(recipient(person=None, administrator=False)),),
            set(),
            set(),
            "required",
            "/ha_person_id",
            {},
            "r1",
        ),
        (
            "endpoint_duplicate",
            (
                edit(
                    recipient(
                        endpoints=(
                            NotificationEndpoint("notify.mobile_app_phone", False),
                            NotificationEndpoint("notify.mobile_app_phone", True),
                        )
                    )
                ),
            ),
            {"p1"},
            {"mobile_app_phone"},
            "duplicate",
            "/endpoints/1/service",
            {},
            "r1",
        ),
        (
            "domain",
            (edit(recipient(endpoints=(NotificationEndpoint("mail.phone", False),))),),
            {"p1"},
            set(),
            "invalid_value",
            "/endpoints/0/service",
            {},
            "r1",
        ),
        (
            "unknown_service",
            (edit(recipient(endpoints=(NotificationEndpoint("notify.absent", False),))),),
            {"p1"},
            set(),
            "unknown_reference",
            "/endpoints/0/service",
            {"reference_kind": "notify_service"},
            "r1",
        ),
        (
            "actions",
            (edit(recipient(endpoints=(NotificationEndpoint("notify.email", True),))),),
            {"p1"},
            {"email"},
            "unsupported",
            "/endpoints/0/supports_actions",
            {},
            "r1",
        ),
    ],
)
def test_staging_error_table(name, edits, persons, services, code, path, params, object_id):
    with pytest.raises(StagingFailure) as failure:
        if name == "duplicate_recipient_id":
            decode_change_set({"base_composed_generation_id": None, "edits": list(edits)})
        else:
            stage(*edits, persons=frozenset(persons), services=frozenset(services))
    assert_error(failure, code, path, params, object_id)


@pytest.mark.spec("CA4-227/S1")
def test_added_unknown_service_rejected():
    with pytest.raises(StagingFailure) as failure:
        stage(
            edit(recipient(endpoints=(NotificationEndpoint("notify.absent", False),))),
            services=frozenset(),
        )
    assert_error(
        failure,
        "unknown_reference",
        "/endpoints/0/service",
        {"reference_kind": "notify_service"},
        "r1",
    )


@pytest.mark.spec("CA4-227/S2")
def test_added_non_mobile_actions_rejected():
    with pytest.raises(StagingFailure) as failure:
        stage(
            edit(recipient(endpoints=(NotificationEndpoint("notify.email", True),))),
            services=frozenset({"email"}),
        )
    assert_error(failure, "unsupported", "/endpoints/0/supports_actions", {}, "r1")


@pytest.mark.spec("CA4-227/S3")
def test_unchanged_endpoint_survives_unrelated_change():
    _, record, _ = stage(edit(recipient()))
    generation, same, _ = stage(stored=record, services=frozenset())
    assert generation.recipients == (recipient(),)
    assert same.ref == record.ref
    assert same.definition_bytes == record.definition_bytes


@pytest.mark.spec("CA4-227/S4")
def test_replaced_recipient_checks_service_again():
    _, record, _ = stage(edit(recipient()))
    with pytest.raises(StagingFailure) as failure:
        stage(edit(recipient(), "replace"), stored=record, services=frozenset())
    assert_error(
        failure,
        "unknown_reference",
        "/endpoints/0/service",
        {"reference_kind": "notify_service"},
        "r1",
    )


@pytest.mark.spec("CA4-227/S5")
def test_bootstrap_ignores_service_registry():
    _, record, _ = stage(edit(recipient()))
    generation, same, missing = stage(stored=record, services=frozenset(), bootstrap=True)
    assert generation.recipients == (recipient(),)
    assert same.ref == record.ref
    assert missing == ()


@pytest.mark.parametrize("administrator", [False, True])
@pytest.mark.spec("CA4-227/S6")
@pytest.mark.spec("CA4-227/S7")
def test_bootstrap_keeps_recipient_after_person_invalidation(administrator):
    value = recipient(administrator=administrator)
    _, record, _ = stage(edit(value))
    generation, same, missing = stage(stored=record, persons=frozenset(), bootstrap=True)
    assert generation.recipients == (value,)
    assert same.ref == record.ref
    assert missing == ("r1",)


@pytest.mark.spec("CA4-227/S8")
def test_later_unrelated_change_rejects_missing_person():
    _, record, _ = stage(edit(recipient()))
    with pytest.raises(StagingFailure) as failure:
        stage(stored=record, persons=frozenset())
    assert_error(failure, "unknown_reference", "/ha_person_id", {"reference_kind": "person"}, "r1")


@pytest.mark.spec("CA4-227/S9")
def test_removing_referenced_person_rejects_unchanged_recipient():
    _, record, _ = stage(edit(recipient()))
    with pytest.raises(StagingFailure) as failure:
        stage(stored=record, persons=frozenset())
    assert_error(failure, "unknown_reference", "/ha_person_id", {"reference_kind": "person"}, "r1")


def test_canonical_generation_and_empty_endpoints():
    _, record, _ = stage(edit(recipient("r2", "p2", ())), edit(recipient("r1", "p1", ())))
    generation, same, _ = stage(stored=record, bootstrap=True)
    assert [item.recipient_id for item in generation.recipients] == ["r1", "r2"]
    assert generation.house_endpoints == ()
    assert generation.silenced_families == frozenset()
    assert same.ref == record.ref
    empty, empty_record, _ = stage()
    assert empty.recipients == ()
    assert empty_record.ref.layer == "layer6"


def test_duplicate_person_error_binds_new_recipient_even_when_sorted_first():
    _, stored, _ = stage(edit(recipient("z_existing")))
    with pytest.raises(StagingFailure) as failure:
        stage(edit(recipient("a_new")), stored=stored)
    assert_error(failure, "duplicate", "/ha_person_id", {}, "a_new")


@given(st.integers(min_value=0, max_value=12))
def test_endpoint_error_pointer_tracks_its_item(index):
    # Distinct known prefixes avoid the earlier duplicate rule.
    endpoints = tuple(
        NotificationEndpoint(f"notify.mobile_app_{item}", False) for item in range(index)
    ) + (NotificationEndpoint("bad.service", False),)
    with pytest.raises(StagingFailure) as failure:
        stage(
            edit(recipient(endpoints=endpoints)),
            services=frozenset(f"mobile_app_{item}" for item in range(index)),
        )
    assert_error(failure, "invalid_value", f"/endpoints/{index}/service", {}, "r1")
