"""Administrator diagnostics export shared by the HA platform and websocket."""

import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.form_schema import plain
from ...runtime.health_projection import HealthProjection
from .build_info import BuildIdentity
from .info_websocket import build_versions, process_start
from .startup import HAStartupRuntime


class _Hass(Protocol):
    data: dict[str, object]

    async def async_add_executor_job(self, target: Callable[[], object]) -> object: ...


class _User(Protocol):
    is_admin: bool


class _Connection(Protocol):
    user: _User | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    window: str


def _generation(active: ChangeSetPreview | None) -> dict[str, object]:
    if active is None:
        return {"composed_generation_id": None, "manifest": None, "configuration": {}}
    manifest = active.producers.manifest
    return {
        "composed_generation_id": manifest.composed_generation_id,
        "manifest": plain(asdict(manifest)),
        "configuration": {
            record.ref.layer: json.loads(record.definition_bytes) for record in active.records
        },
    }


def _pseudonyms(active: ChangeSetPreview | None) -> tuple[dict[str, str], frozenset[str]]:
    if active is None:
        return {}, frozenset()
    persons = active.registry.persons.persons
    recipients = active.layer6.recipients
    person_ids = {person.ha_person_id for person in persons}
    person_ids.update(
        recipient.ha_person_id for recipient in recipients if recipient.ha_person_id is not None
    )
    person_tokens = {
        value: f"person_{number}" for number, value in enumerate(sorted(person_ids), 1)
    }
    manifest_actor = active.producers.manifest.actor_ref
    user_ids = {person.ha_user_id for person in persons if person.ha_user_id is not None}
    if manifest_actor != "system":
        user_ids.add(manifest_actor)
    mapping = {value: f"ha_user_{number}" for number, value in enumerate(sorted(user_ids), 1)}
    mapping.update(person_tokens)
    for sensor in active.registry.person_producers.sensors:
        person_id = sensor.sensor_input.read.sensor_id
        mapping[sensor.sensor_input.read.binding.entity_id] = f"person.{person_tokens[person_id]}"
    unlinked = sorted(
        recipient.recipient_id for recipient in recipients if recipient.ha_person_id is None
    )
    mapping.update({value: f"recipient_{number}" for number, value in enumerate(unlinked, 1)})
    for recipient in recipients:
        if recipient.ha_person_id is not None:
            mapping[recipient.recipient_id] = person_tokens[recipient.ha_person_id]
    services = sorted(
        {endpoint.service for recipient in recipients for endpoint in recipient.endpoints}
    )
    mapping.update({value: f"notify_target_{number}" for number, value in enumerate(services, 1)})
    return mapping, frozenset(person_ids)


def _redact(value: object, mapping: dict[str, str], person_ids: frozenset[str]) -> object:
    if isinstance(value, dict):
        return {
            _redact(key, mapping, person_ids): (
                _redact(item, mapping, frozenset())
                if isinstance(key, str)
                and (key == "entity_id" or key.endswith(("_entity_id", "_entity_ids")))
                else _redact(item, mapping, person_ids)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(item, mapping, person_ids) for item in value]
    if isinstance(value, str):
        if value in mapping:
            return mapping[value]
        head, separator, suffix = value.rpartition(".")
        if separator and suffix in person_ids:
            return f"{head}.{mapping[suffix]}"
    return value


def _health(hass: _Hass) -> dict[str, object]:
    projection = hass.data.get("heima_health")
    if projection is None:
        raise LookupError("Health projection is unavailable")
    health = cast(HealthProjection, projection)
    return {
        "state": health.state,
        "runtime_error_causes": list(health.runtime.causes),
        "persistence": {"write_failing": health.persistence.write_failing},
        "degradation_codes": list(health.degradation_codes),
    }


async def build_diagnostics(
    hass: _Hass, runtime: HAStartupRuntime, identity: BuildIdentity
) -> dict[str, object]:
    """Build independent sections and redact the complete file."""
    active = runtime.active_composition
    result: dict[str, object] = {
        "schema": "heima_diagnostics_v1",
        "generated_at": datetime.now(UTC).isoformat(),
    }
    try:
        started = process_start()
        result["versions"] = await build_versions(hass, runtime, identity, started, active)
    except Exception as error:
        result["versions"] = {"section_error": type(error).__name__}
    for name, sync_builder in (
        ("generation", lambda: _generation(active)),
        ("health", lambda: _health(hass)),
    ):
        try:
            result[name] = sync_builder()
        except Exception as error:
            result[name] = {"section_error": type(error).__name__}
    try:
        mapping, person_ids = _pseudonyms(active)
    except Exception as error:
        result["generation"] = {"section_error": type(error).__name__}
        return result
    return cast(dict[str, object], _redact(result, mapping, person_ids))


def register_diagnostics_websocket(
    hass: _Hass, runtime: HAStartupRuntime, identity: BuildIdentity
) -> None:
    api = import_module("homeassistant.components.websocket_api")
    voluptuous = import_module("voluptuous")

    async def diagnostics(_hass: object, connection: _Connection, message: _Message) -> None:
        user = connection.user
        if user is None or not user.is_admin:
            connection.send_error(message["id"], "unauthorized", "Administrator role is required")
            return
        connection.send_result(
            message["id"],
            await build_diagnostics(hass, runtime, identity),
        )

    api.async_register_command(
        hass,
        api.websocket_command(
            {
                "type": "heima/v3/diagnostics",
                voluptuous.Optional("window", default="24h"): voluptuous.In(["24h", "7d"]),
            }
        )(api.async_response(diagnostics)),
    )
