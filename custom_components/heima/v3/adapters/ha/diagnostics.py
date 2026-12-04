"""Administrator diagnostics export shared by the HA platform and websocket."""

import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from importlib import import_module
from typing import Literal, Protocol, TypedDict, cast

from ...contracts.instants import format_instant
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.form_schema import plain
from ...runtime.health_projection import HealthProjection
from ...storage.read_diagnostics_records import WINDOWED_SECTIONS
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
    window: Literal["24h", "7d"]


DIAGNOSTICS_MAX_BYTES = 5_000_000


def _encoded_size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def _bound_lists(result: dict[str, object]) -> None:
    """Share the remaining compact-JSON bytes across newest record suffixes."""
    if _encoded_size(result) <= DIAGNOSTICS_MAX_BYTES:
        return
    original = {
        name: cast(list[object], cast(dict[str, object], result[name])["records"])
        for name in WINDOWED_SECTIONS
        if "records" in cast(dict[str, object], result[name])
    }
    for name, records in original.items():
        result[name] = {"records": []}
        if records:
            result[name] = {"records": [], "truncated": {"kept": 0, "dropped": len(records)}}
    base_size = _encoded_size(result)
    if base_size > DIAGNOSTICS_MAX_BYTES:
        return
    costs: dict[str, list[int]] = {}
    for name, records in original.items():
        cumulative = [0]
        empty_marker_size = _encoded_size(result[name])
        for record in reversed(records):
            cumulative.append(
                cumulative[-1] + _encoded_size(record) + (1 if len(cumulative) > 1 else 0)
            )
        costs[name] = [
            size
            + (
                _encoded_size(
                    {"records": [], "truncated": {"kept": number, "dropped": len(records) - number}}
                )
                if number < len(records)
                else _encoded_size({"records": []})
            )
            - empty_marker_size
            for number, size in enumerate(cumulative)
        ]

    # A complete list loses its truncated marker; account for that saving.
    demand = {name: max(0, sizes[-1]) for name, sizes in costs.items()}
    available = DIAGNOSTICS_MAX_BYTES - base_size
    low, high = 0, max(demand.values(), default=0)
    while low < high:
        share = (low + high + 1) // 2
        if sum(min(size, share) for size in demand.values()) <= available:
            low = share
        else:
            high = share - 1
    chosen: dict[str, int] = {}
    for name, records in original.items():
        share = min(demand[name], low)
        chosen[name] = max(
            (number for number, size in enumerate(costs[name]) if size <= share), default=0
        )
    leftover = available - sum(costs[name][count] for name, count in chosen.items())
    while True:
        added = False
        for name in WINDOWED_SECTIONS:
            if name not in chosen or chosen[name] == len(original[name]):
                continue
            count = chosen[name]
            marginal = costs[name][count + 1] - costs[name][count]
            if marginal <= leftover:
                chosen[name] += 1
                leftover -= marginal
                added = True
        if not added:
            break
    for name, records in original.items():
        count = chosen[name]
        section: dict[str, object] = {"records": records[-count:] if count else []}
        if count < len(records):
            section["truncated"] = {"kept": count, "dropped": len(records) - count}
        result[name] = section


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
    hass: _Hass,
    runtime: HAStartupRuntime,
    identity: BuildIdentity,
    window: Literal["24h", "7d"] = "24h",
) -> dict[str, object]:
    """Build independent sections and redact the complete file."""
    active = runtime.active_composition
    generated_at = datetime.now(UTC)
    start = format_instant(
        generated_at - timedelta(days=7) if window == "7d" else generated_at - timedelta(hours=24)
    )
    end = format_instant(generated_at)
    result: dict[str, object] = {
        "schema": "heima_diagnostics_v1",
        "generated_at": generated_at.isoformat(),
        "window": {"name": window, "start": start, "end": end},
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
        records = await runtime.read_diagnostics_records(start, end)
        for name in WINDOWED_SECTIONS:
            result[name] = {"records": records[name]}
    except Exception as error:
        for name in WINDOWED_SECTIONS:
            result[name] = {"section_error": type(error).__name__}
    try:
        mapping, person_ids = _pseudonyms(active)
    except Exception as error:
        for name in ("generation", *WINDOWED_SECTIONS):
            result[name] = {"section_error": type(error).__name__}
        return result
    redacted = cast(dict[str, object], _redact(result, mapping, person_ids))
    _bound_lists(redacted)
    return redacted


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
            await build_diagnostics(hass, runtime, identity, message["window"]),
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
