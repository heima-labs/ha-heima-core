"""Pure staging of the recipient-only Layer-6 definition generation."""

from dataclasses import dataclass
from typing import cast

from ..storage.layer_record import LayerRecordFrame, build_layer_record, read_layer_record
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import StagedLayerRecord
from .definition_codec import encode_definition
from .staging_error import StagingErrorCode, StagingFailure


@dataclass(frozen=True, slots=True)
class NotificationEndpoint:
    service: str
    supports_actions: bool


@dataclass(frozen=True, slots=True)
class NotificationRecipient:
    recipient_id: str
    ha_person_id: str | None
    endpoints: tuple[NotificationEndpoint, ...]
    administrator: bool


@dataclass(frozen=True, slots=True)
class Layer6Generation:
    generation_id: str
    definition_fingerprint: str
    recipients: tuple[NotificationRecipient, ...]
    house_endpoints: tuple[()] = ()
    silenced_families: frozenset[str] = frozenset()


def should_check_ha_service(recipient_id: str, changed: set[str], bootstrap: bool) -> bool:
    """Only an authored add or replacement takes a frozen HA service check."""
    return not bootstrap and recipient_id in changed


def keep_missing_person(ha_person_id: str, persons: frozenset[str], bootstrap: bool) -> bool:
    """Bootstrap preserves a recipient while Layer 2 excludes its Person."""
    return bootstrap and ha_person_id not in persons


def _failure(
    code: str,
    path: str,
    recipient_id: str,
    message: str,
    params: dict[str, str | int | float | bool] | None = None,
) -> StagingFailure:
    return StagingFailure(cast(StagingErrorCode, code), path, message, params).bind(
        "layer6", "recipient", recipient_id
    )


def decode_recipient(value: object, recipient_id: str) -> NotificationRecipient:
    """Decode the complete admin or stored payload at its trust boundary."""
    if not isinstance(value, dict):
        raise _failure("invalid_type", "/payload", recipient_id, "Recipient needs an object")
    fields = {
        "recipient_id",
        "ha_person_id",
        "endpoints",
        "administrator",
    }
    missing = fields - value.keys()
    if missing:
        key = sorted(missing)[0]
        raise _failure("required", f"/{key}", recipient_id, f"Recipient needs {key}")
    extra = value.keys() - fields
    if extra:
        key = sorted(extra)[0]
        raise _failure(
            "invalid_value", f"/{key}", recipient_id, f"Unexpected recipient field {key}"
        )
    raw = cast(dict[str, object], value)
    if not isinstance(raw["recipient_id"], str) or not raw["recipient_id"]:
        raise _failure("required", "/recipient_id", recipient_id, "Recipient id is required")
    if raw["recipient_id"] != recipient_id:
        raise _failure("conflict", "/recipient_id", recipient_id, "Edit id differs")
    person = raw["ha_person_id"]
    if person is not None and (not isinstance(person, str) or not person):
        raise _failure("invalid_value", "/ha_person_id", recipient_id, "Person id is invalid")
    if not isinstance(raw["administrator"], bool):
        raise _failure(
            "invalid_type", "/administrator", recipient_id, "Administrator needs boolean"
        )
    if not isinstance(raw["endpoints"], list):
        raise _failure("invalid_type", "/endpoints", recipient_id, "Endpoints need array")
    endpoints: list[NotificationEndpoint] = []
    for index, item in enumerate(cast(list[object], raw["endpoints"])):
        if not isinstance(item, dict) or item.keys() != {"service", "supports_actions"}:
            raise _failure(
                "required", f"/endpoints/{index}", recipient_id, "Endpoint needs all fields"
            )
        endpoint = cast(dict[str, object], item)
        if not isinstance(endpoint["service"], str):
            raise _failure(
                "invalid_type", f"/endpoints/{index}/service", recipient_id, "Service needs text"
            )
        if not isinstance(endpoint["supports_actions"], bool):
            raise _failure(
                "invalid_type",
                f"/endpoints/{index}/supports_actions",
                recipient_id,
                "Actions needs boolean",
            )
        endpoints.append(NotificationEndpoint(endpoint["service"], endpoint["supports_actions"]))
    return NotificationRecipient(recipient_id, person, tuple(endpoints), raw["administrator"])


def read_layer6_frame(
    stored: StoredLayerDefinition | StagedLayerRecord,
) -> LayerRecordFrame:
    frame = read_layer_record(stored, "layer6")
    if frame.inputs or frame.assigned:
        raise ValueError("Stored Layer-6 record has unexpected inputs or assigned values")
    for item in frame.objects:
        if item.object_kind != "recipient" or item.assigned:
            raise ValueError("Stored Layer-6 record has invalid recipient object")
    return frame


def recipient_definitions(
    stored: StoredLayerDefinition | StagedLayerRecord,
) -> tuple[NotificationRecipient, ...]:
    frame = read_layer6_frame(stored)
    return tuple(decode_recipient(item.definition, item.object_id) for item in frame.objects)


def _stage_recipient_record(ordered: tuple[NotificationRecipient, ...]) -> StagedLayerRecord:
    return build_layer_record(
        "layer6",
        (
            ("recipient", item.recipient_id, cast(dict[str, object], encode_definition(item)), {})
            for item in ordered
        ),
        {},
        {},
    )


def _check_bootstrap_record(
    record: StagedLayerRecord, stored: StoredLayerDefinition | StagedLayerRecord
) -> None:
    if record.ref != stored.ref or record.definition_bytes != stored.definition_bytes:
        raise ValueError("Stored Layer-6 generation differs from staged definition")


def stage_layer6_recipients(
    persons: frozenset[str],
    *,
    stored: StoredLayerDefinition | StagedLayerRecord | None = None,
    edits: tuple[dict[str, object], ...] = (),
    notify_services: frozenset[str] = frozenset(),
    bootstrap: bool = False,
) -> tuple[Layer6Generation, StagedLayerRecord, tuple[str, ...]]:
    """Stage all recipients; bootstrap keeps only missing Person references."""
    previous = () if stored is None else recipient_definitions(stored)
    recipients = {item.recipient_id: item for item in previous}
    if len(recipients) != len(previous):
        duplicate = next(
            item.recipient_id
            for item in previous
            if sum(other.recipient_id == item.recipient_id for other in previous) > 1
        )
        raise _failure("duplicate", "/recipient_id", duplicate, "Duplicate recipient id")
    changed: set[str] = set()
    for edit in edits:
        recipient_id = cast(str, edit["object_id"])
        operation = edit["operation"]
        if operation == "remove":
            recipients.pop(recipient_id)
        else:
            recipients[recipient_id] = decode_recipient(edit["payload"], recipient_id)
            changed.add(recipient_id)
    seen_people: dict[str, str] = {}
    missing: list[str] = []
    for recipient in sorted(recipients.values(), key=lambda item: item.recipient_id):
        recipient_id = recipient.recipient_id
        if recipient.ha_person_id is None:
            if not recipient.administrator:
                raise _failure(
                    "required",
                    "/ha_person_id",
                    recipient_id,
                    "Recipient needs Person or administrator",
                )
        else:
            if previous_id := seen_people.get(recipient.ha_person_id):
                offending_id = (
                    previous_id
                    if previous_id in changed and recipient_id not in changed
                    else recipient_id
                )
                raise _failure(
                    "duplicate", "/ha_person_id", offending_id, "Person has two recipients"
                )
            seen_people[recipient.ha_person_id] = recipient_id
            if keep_missing_person(recipient.ha_person_id, persons, bootstrap):
                missing.append(recipient_id)
            elif recipient.ha_person_id not in persons:
                raise _failure(
                    "unknown_reference",
                    "/ha_person_id",
                    recipient_id,
                    "Person is not active",
                    {"reference_kind": "person"},
                )
        services: set[str] = set()
        for index, endpoint in enumerate(recipient.endpoints):
            path = f"/endpoints/{index}/service"
            if endpoint.service in services:
                raise _failure("duplicate", path, recipient_id, "Duplicate endpoint")
            services.add(endpoint.service)
            if not endpoint.service.startswith("notify."):
                raise _failure("invalid_value", path, recipient_id, "Service needs notify domain")
            if should_check_ha_service(recipient_id, changed, bootstrap):
                name = endpoint.service.removeprefix("notify.")
                if name not in notify_services:
                    raise _failure(
                        "unknown_reference",
                        path,
                        recipient_id,
                        "Unknown notify service",
                        {"reference_kind": "notify_service"},
                    )
                if endpoint.supports_actions and not name.startswith("mobile_app_"):
                    raise _failure(
                        "unsupported",
                        f"/endpoints/{index}/supports_actions",
                        recipient_id,
                        "Actions require mobile app",
                    )
    ordered = tuple(sorted(recipients.values(), key=lambda item: item.recipient_id))
    record = _stage_recipient_record(ordered)
    ref = record.ref
    fingerprint = ref.definition_fingerprint
    if bootstrap and stored is not None:
        _check_bootstrap_record(record, stored)
    return Layer6Generation(ref.generation_id, fingerprint, ordered), record, tuple(missing)
