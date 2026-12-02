"""Recipient generation rules and CA4-227 staging modes."""

import json
from dataclasses import asdict

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import change_set_snapshot, restart_composition
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.layer6_recipient_staging import (
    NotificationEndpoint,
    NotificationRecipient,
    stage_layer6_recipients,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from tests.v3.adapters.ha.test_first_start_change_set import _physical_room_and_casa_change_set
from tests.v3.support.person_hass import person_hass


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


async def _active_with_recipient(tmp_path, monkeypatch, *, invalidate):
    person_edit = {
        "owner_layer": "layer2",
        "object_kind": "person",
        "object_id": "p1",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": None},
    }
    request = {
        "base_composed_generation_id": None,
        "edits": [person_edit, edit(recipient(endpoints=()))],
    }
    decoded = decode_change_set(request)
    first = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot(
                {}, (HAPersonSource("p1", "person.p1", 0),), frozenset(), frozenset(), {}
            ),
        ),
        layer6_edits=decoded.layer6_edits,
        labels={},
    )
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="person-recipient",
            change_set_fingerprint="person-recipient",
            reviewed_fingerprint=first.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    hass, imported = person_hass(
        items=[{"id": "p1", "user_id": None, "device_trackers": []}], entities=["p1"]
    )
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    if invalidate:
        original = restart_composition.stage_supported_layer2_archive
        first_call = True

        def reject_once(*args, **kwargs):
            nonlocal first_call
            if first_call:
                first_call = False
                raise StagingFailure("unsupported", None, "Test code upgrade").bind(
                    "layer2", "person", "p1"
                )
            return original(*args, **kwargs)

        monkeypatch.setattr(restart_composition, "stage_supported_layer2_archive", reject_once)
    restarted = await start_ha_runtime(path)
    await restart_composition.restage_first_start_composition(hass, restarted)
    return restarted.active_composition, restarted


def _stage_successor(active, edited):
    request = {
        "base_composed_generation_id": active.producers.manifest.composed_generation_id,
        "edits": [edited],
    }
    decoded = decode_successor_change_set(request, active)
    registry = stage_change_set(
        decoded,
        RegistryHASnapshot(
            {},
            (HAPersonSource("p1", "person.p1", 0),) if decoded.definitions.persons else (),
            frozenset(),
            frozenset(),
            {},
        ),
    )
    return stage_change_set_preview(
        registry,
        active=active,
        stored_layer5=active.records[3],
        stored_layer6=active.records[4],
        base_composed_generation_id=request["base_composed_generation_id"],
        labels={},
    )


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
@pytest.mark.asyncio
async def test_later_unrelated_change_rejects_missing_person(tmp_path, monkeypatch):
    active, runtime = await _active_with_recipient(tmp_path, monkeypatch, invalidate=True)
    try:
        sensor_edit = next(
            item
            for item in _physical_room_and_casa_change_set()["edits"]
            if item["object_kind"] == "sensor" and item["object_id"] == "casa_motion"
        )
        with pytest.raises(StagingFailure) as failure:
            _stage_successor(active, sensor_edit)
    finally:
        await runtime.aclose()
    assert_error(failure, "unknown_reference", "/ha_person_id", {"reference_kind": "person"}, "r1")


@pytest.mark.spec("CA4-227/S9")
@pytest.mark.asyncio
async def test_removing_referenced_person_rejects_unchanged_recipient(tmp_path, monkeypatch):
    active, runtime = await _active_with_recipient(tmp_path, monkeypatch, invalidate=False)
    try:
        removal = {
            "owner_layer": "layer2",
            "object_kind": "person",
            "object_id": "p1",
            "operation": "remove",
            "expected_fingerprint": object_definition_fingerprint(
                "person", active.registry.persons.by_person_id["p1"]
            ),
            "payload": None,
        }
        with pytest.raises(StagingFailure) as failure:
            _stage_successor(active, removal)
    finally:
        await runtime.aclose()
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
