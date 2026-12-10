"""Administrator diagnostics export shared by the HA platform and websocket."""

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from importlib import import_module
from typing import Literal, Protocol, TypedDict, cast

from ...contracts.fact_state import FactIdentityKey
from ...contracts.instants import EvidenceInstant, format_instant, parse_instant
from ...contracts.location import location_key_json
from ...contracts.timing import AtJob, CronEntry
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.clock import ClockComparison
from ...runtime.committed_state_observers import CommittedStateObservers
from ...runtime.divergence_hold import ChannelKey, LiveHoldSnapshot, facet_fingerprint
from ...runtime.event_claim_admission import ProducerDiagnostic
from ...runtime.fact_retry_queue import FactRetryQueue
from ...runtime.form_schema import plain
from ...runtime.health_projection import HealthProjection
from ...runtime.history_view_requirement_staging import EventBufferStream
from ...runtime.queue_loss import GlobalQueueLoss
from ...runtime.resource_health import RuntimeResourceHealthOwner
from ...runtime.retry_queue_policy import RetryQueueBudget
from ...storage.clock_gap_owner import ClockGapDiagnostic
from ...storage.clock_gaps import ClockGapDurability
from ...storage.read_diagnostics_records import WINDOWED_SECTIONS
from ...storage.read_durable_diagnostics import DurableDiagnosticsRead
from .build_info import BuildIdentity
from .info_websocket import build_versions, process_start
from .startup import HAStartupRuntime


class _Hass(Protocol):
    data: dict[str, object]

    async def async_add_executor_job(self, target: Callable[[], object]) -> object: ...


class _ResourceBudgetReadPort(Protocol):
    @property
    def latest(self) -> RetryQueueBudget: ...


class _ActiveCycleReadPort(Protocol):
    @property
    def producer_diagnostics(self) -> tuple[ProducerDiagnostic, ...]: ...

    @property
    def divergence_holds(self) -> tuple[LiveHoldSnapshot, ...]: ...

    @property
    def hold_audit_failures(self) -> Mapping[ChannelKey, str]: ...

    @property
    def hold_audit_discards(self) -> Mapping[ChannelKey, str]: ...

    @property
    def retry_queue(self) -> FactRetryQueue: ...

    @property
    def retry_queue_budget(self) -> RetryQueueBudget: ...

    @property
    def pending_jobs(self) -> tuple[AtJob, ...]: ...

    @property
    def cron_entries(self) -> tuple[CronEntry, ...]: ...

    @property
    def clock_gaps(self) -> tuple[ClockGapDurability, ...]: ...

    @property
    def clock_gap_diagnostics(self) -> tuple[ClockGapDiagnostic, ...]: ...

    @property
    def last_clock_comparison(self) -> ClockComparison | None: ...

    @property
    def last_cycle_instant(self) -> EvidenceInstant | None: ...

    @property
    def execution_instant(self) -> EvidenceInstant: ...

    @property
    def committed_states(self) -> CommittedStateObservers: ...

    @property
    def epoch_id(self) -> str: ...

    @property
    def baseline_epoch_id(self) -> str | None: ...

    @property
    def baseline_loss(self) -> GlobalQueueLoss | None: ...

    @property
    def recovery_key_counts(self) -> tuple[int, int]: ...

    @property
    def hold_audit_blocked_at(self) -> EvidenceInstant | None: ...

    @property
    def hold_audit_gap_streams(self) -> frozenset[EventBufferStream]: ...

    @property
    def unseeded_baseline_keys(self) -> frozenset[FactIdentityKey]: ...


class _SystemHealthNotificationsReadPort(Protocol):
    @property
    def pending_jobs(self) -> tuple[AtJob, ...]: ...

    @property
    def diagnostics(self) -> Mapping[str, int]: ...


class _User(Protocol):
    is_admin: bool


class _Connection(Protocol):
    user: _User | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    window: Literal["24h", "7d"]


class _StreamReason(TypedDict):
    reason: str
    start: str
    source: str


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
            result[name] = {
                "records": [],
                "truncated": {"kept": 0, "dropped": len(records)},
            }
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
                    {
                        "records": [],
                        "truncated": {"kept": number, "dropped": len(records) - number},
                    }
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
            (number for number, size in enumerate(costs[name]) if size <= share),
            default=0,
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


def _pseudonyms(
    active: ChangeSetPreview | None,
) -> tuple[dict[str, str], frozenset[str]]:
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


def _write_outcomes(hass: _Hass, kinds: tuple[str, ...]) -> dict[str, object]:
    """L0 §10 write-outcome records of one section's own write kinds."""
    projection = hass.data.get("heima_health")
    if projection is None:
        raise LookupError("Health projection is unavailable")
    records = cast(HealthProjection, projection).persistence.records
    return {kind: asdict(records[kind]) if kind in records else None for kind in kinds}


def _active_cycle(hass: _Hass) -> _ActiveCycleReadPort:
    owner = hass.data.get("heima_active_cycle")
    if owner is None:
        raise LookupError("Active cycle is unavailable")
    return cast(_ActiveCycleReadPort, owner)


def _system_health_notifications(hass: _Hass) -> _SystemHealthNotificationsReadPort:
    owner = hass.data.get("heima_system_health_notifications")
    if owner is None:
        raise LookupError("System health notifications are unavailable")
    return cast(_SystemHealthNotificationsReadPort, owner)


def _job(job: AtJob) -> dict[str, object]:
    return {
        "job_id": job.job_id,
        "owner": job.owner,
        "due": job.due,
        "label": job.label,
        "basis": job.basis,
    }


def _timing(hass: _Hass) -> dict[str, object]:
    result: dict[str, object] = {}
    try:
        owner = _active_cycle(hass)
        result["active_cycle"] = {
            "pending_jobs": [_job(job) for job in owner.pending_jobs],
            "cron_entries": [plain(entry) for entry in owner.cron_entries],
        }
    except Exception as error:
        result["active_cycle"] = {"section_error": type(error).__name__}
    try:
        notifications = _system_health_notifications(hass)
        result["system_health_notifications"] = {
            "pending_jobs": [_job(job) for job in notifications.pending_jobs]
        }
    except Exception as error:
        result["system_health_notifications"] = {"section_error": type(error).__name__}
    return result


def _producer_diagnostics(hass: _Hass) -> dict[str, object]:
    return {"entries": [plain(item) for item in _active_cycle(hass).producer_diagnostics]}


def _divergence_holds(hass: _Hass) -> dict[str, object]:
    owner = _active_cycle(hass)
    queued_operations = {
        cast(Mapping[str, object], item.fact.value)["operation_id"]
        for item in owner.retry_queue.queued_facts
        if item.fact.fact_type == "manual_hold.lifecycle"
    }
    now = parse_instant(owner.execution_instant)
    entries = []
    for hold in owner.divergence_holds:
        expected = dict(hold.target.expected_facets)
        observed = dict(hold.observed_facets)
        audit_constructed = hold.last_operation_id != owner.hold_audit_failures.get(hold.entry.key)
        audit_discarded = hold.last_operation_id == owner.hold_audit_discards.get(hold.entry.key)
        durability_pending = hold.last_operation_id in queued_operations
        entries.append(
            {
                "actuator_id": hold.entry.actuator_id,
                "controlled_channel": hold.entry.controlled_channel,
                "hold_id": hold.entry.hold_id,
                "divergent_facets": list(hold.entry.divergent_facets),
                "scope": hold.entry.scope,
                "release_mode": "fixed_duration",
                "expires_at": hold.entry.expires_at,
                "remaining_seconds": max(
                    0.0, (parse_instant(hold.entry.expires_at) - now).total_seconds()
                ),
                "next_step_identity": None,
                "reaction_id": hold.target.reaction_id,
                "reaction_generation_id": hold.target.reaction_generation_id,
                "reaction_activation_id": hold.target.reaction_activation_id,
                "origin": hold.origin,
                "origin_proof": hold.origin_proof,
                "manual_actor": hold.manual_actor,
                "expected_values": expected,
                "observed_values": observed,
                "expected_fingerprint": facet_fingerprint(expected),
                "observed_fingerprint": facet_fingerprint(observed),
                "last_operation_id": hold.last_operation_id,
                "audit_constructed": audit_constructed,
                "audit_discarded": audit_discarded,
                "durability_pending": durability_pending,
                "written": audit_constructed and not durability_pending and not audit_discarded,
            }
        )
    return {"entries": entries}


def _clock(hass: _Hass) -> dict[str, object]:
    owner = _active_cycle(hass)
    details = {item.gap_id: item for item in owner.clock_gap_diagnostics}
    gaps = []
    for item in owner.clock_gaps:
        detail = details[item.gap_id]
        gaps.append(
            {
                "gap_id": item.gap_id,
                "start": item.gap.start,
                "end": item.gap.end,
                "await_floor_recovery": item.gap.await_floor_recovery,
                "opening_receipt_present": item.opening_receipt is not None,
                "closing_receipt_present": item.closing_receipt is not None,
                "direction": detail.direction,
                "size_ns": detail.size_ns,
                "detection_point": detail.detection_point,
                "wall_behind_floor": detail.wall_behind_floor,
                "end_rule": detail.end_rule,
                "rearmed_jobs": [
                    {"owner": owner_id, "job_id": job_id}
                    for owner_id, job_id in detail.rearmed_jobs
                ],
                "rearm_failures": [
                    {"owner": owner_id, "job_id": job_id, "error_type": error_type}
                    for owner_id, job_id, error_type in detail.rearm_failures
                ],
            }
        )
    return {
        "last_cycle_instant": owner.last_cycle_instant,
        "last_clock_comparison": plain(owner.last_clock_comparison),
        "gaps": gaps,
    }


def _committed_state_observers(hass: _Hass) -> dict[str, object]:
    return {
        "subscriptions": [
            {
                "subscriber_id": slot.subscription.subscriber_id,
                "fact_key": plain(slot.subscription.fact_key),
                "pending": slot.pending,
                "last_delivered_cycle_when": slot.last_delivered_cycle_when,
                "failure_count": slot.failure_count,
            }
            for slot in _active_cycle(hass).committed_states.slots
        ]
    }


def _retry_queue(hass: _Hass) -> dict[str, object]:
    owner = _active_cycle(hass)
    queue = owner.retry_queue
    pending_count, acknowledged_count = owner.recovery_key_counts
    return {
        "queued_bytes": queue.queued_bytes,
        "capacity_bytes": queue.capacity_bytes,
        "budget_source": owner.retry_queue_budget.source,
        "stream_losses": [plain(item) for item in queue.stream_losses],
        "discarded_by_stream": {} if queue.global_loss is not None else queue.discarded_by_stream,
        "global_discarded_facts": queue.global_discarded_counts[0],
        "global_discarded_boundaries": queue.global_discarded_counts[1],
        "closure_new_epoch_count": queue.closure_new_epoch_count,
        "global_loss": {
            "open": plain(queue.global_loss),
            "pending": queue.pending_global_loss is not None,
            "closing": queue.closing_global_loss is not None,
        },
        "epoch_id": owner.epoch_id,
        "baseline_epoch_id": owner.baseline_epoch_id,
        "baseline_loss": plain(owner.baseline_loss),
        "pending_recovery_keys": pending_count,
        "acknowledged_recovery_keys": acknowledged_count,
    }


def _notification_outbox(
    hass: _Hass, durable: DurableDiagnosticsRead, generated_at: datetime
) -> dict[str, object]:
    counts: dict[str, dict[str, int]] = {}
    ages: dict[str, float | None] = {}
    for row in durable.outbox:
        counts.setdefault(row.kind, {})[row.phase] = row.count
        ages.setdefault(row.kind, None)
        if row.oldest_ready_at is not None:
            ages[row.kind] = (generated_at - parse_instant(row.oldest_ready_at)).total_seconds()
    try:
        delivery: object = dict(_system_health_notifications(hass).diagnostics)
    except Exception as error:
        delivery = {"section_error": type(error).__name__}
    return {
        "counts": counts,
        "oldest_ready_age_seconds": ages,
        "delivery_counters": delivery,
        "write_outcomes": _write_outcomes(hass, ("notification_outbox",)),
    }


def _observation_continuity(hass: _Hass, durable: DurableDiagnosticsRead) -> dict[str, object]:
    open_epoch = next((epoch for epoch in durable.global_epochs if epoch.open), None)
    reasons: dict[tuple[str, str, str], list[_StreamReason]] = {}

    def add(
        kind: str, fact_type: str, where_key: str, reason: str, start: str, source: str
    ) -> None:
        reasons.setdefault((kind, fact_type, where_key), []).append(
            {"reason": reason, "start": start, "source": source}
        )

    for gap in durable.open_source_age_gaps:
        add(
            gap.kind,
            gap.fact_type,
            gap.where_key,
            "required_stream_unavailable",
            gap.when_utc,
            "source_age",
        )
    live_entries: list[tuple[str, str, str, str, str, str]] = []
    try:
        owner = _active_cycle(hass)
        blocked_at: object = owner.hold_audit_blocked_at
        for stream in owner.hold_audit_gap_streams:
            live_entries.append(
                (
                    "event",
                    stream.fact_type,
                    location_key_json(stream.where),
                    "required_stream_unavailable",
                    cast(EvidenceInstant, blocked_at),
                    "hold_audit",
                )
            )
        baseline_loss = owner.baseline_loss
        if baseline_loss is not None:
            for key in owner.unseeded_baseline_keys:
                live_entries.append(
                    (
                        "state",
                        key.fact_type,
                        location_key_json(key.where),
                        "queue_overflow",
                        baseline_loss.invalidated_at,
                        "unseeded_baseline",
                    )
                )
        live_streams_error: object = None
    except Exception as error:
        blocked_at = {"section_error": type(error).__name__}
        live_streams_error = {"section_error": type(error).__name__}
    else:
        for entry in live_entries:
            add(*entry)

    def reason_order(item: _StreamReason) -> tuple[str, str, str]:
        return (item["reason"], item["start"], item["source"])

    streams = []
    for kind, fact_type, where_key in sorted(reasons):
        entries = reasons[(kind, fact_type, where_key)]
        entries.sort(key=reason_order)
        streams.append(
            {
                "kind": kind,
                "fact_type": fact_type,
                "where_key": where_key,
                "reasons": entries,
            }
        )
    return {
        "watermark": durable.watermark,
        "process_interruption": (
            asdict(durable.process_interruption)
            if durable.process_interruption is not None
            else None
        ),
        "producer_blocked_at": blocked_at,
        "live_streams_error": live_streams_error,
        "open_global_epoch": asdict(open_epoch) if open_epoch is not None else None,
        "streams": streams,
        "write_outcomes": _write_outcomes(
            hass, ("process_interruption", "clock_boundary", "continuity_watermark")
        ),
    }


def _durable_queue_losses(durable: DurableDiagnosticsRead) -> dict[str, object]:
    return {
        "streams": [asdict(row) for row in durable.stream_losses],
        "global_epochs": [asdict(row) for row in durable.global_epochs],
    }


def _runtime_health(hass: _Hass) -> dict[str, object]:
    raw_owner = hass.data.get("heima_resource_health")
    if raw_owner is None:
        raise LookupError("Resource health owner is unavailable")
    owner = cast(RuntimeResourceHealthOwner, raw_owner)
    fields = (
        "effective_cpu_capacity",
        "enforceable_memory_limit",
        "cgroup_memory_current",
        "process_rss",
        "process_cpu_time",
        "cgroup_memory_events",
        "cpu_pressure",
        "memory_pressure",
    )
    budget = cast(_ResourceBudgetReadPort, hass.data["heima_resource_budget"])
    snapshot = owner.latest
    if snapshot is None:
        return {
            "latest_snapshot": None,
            "probe_source": None,
            "capabilities": [],
            "freshness": "not_refreshed",
            "absent_fields": list(fields),
            "unavailable_fields": [{"field": field, "reason": "not_refreshed"} for field in fields],
            "degraded_fields": [],
            "effective_cpu_capacity": None,
            "enforceable_memory_limit_bytes": None,
            "cycle_latency_sample_count": 0,
            "cycle_latency_distribution_ns": [],
            "last_probe_failure": None,
            "retry_queue_budget": asdict(budget.latest),
        }
    probe = snapshot.probe
    capabilities = sorted(probe.capabilities) if probe is not None else []
    absent = [field for field in fields if field not in capabilities]
    snapshot_data = asdict(snapshot)
    if probe is not None:
        probe_data = asdict(probe)
        probe_data["capabilities"] = capabilities
        snapshot_data["probe"] = probe_data
    return {
        "latest_snapshot": snapshot_data,
        "probe_source": probe.source if probe is not None else None,
        "capabilities": capabilities,
        "freshness": "stale" if snapshot.probe_stale else "fresh",
        "absent_fields": absent,
        "unavailable_fields": [
            {"field": field, "reason": "probe_unavailable" if probe is None else "not_available"}
            for field in absent
        ],
        "degraded_fields": (
            [{"field": field, "reason": snapshot.last_probe_failure} for field in capabilities]
            if snapshot.probe_stale
            else []
        ),
        "effective_cpu_capacity": probe.effective_cpu_capacity if probe is not None else None,
        "enforceable_memory_limit_bytes": (
            probe.enforceable_memory_limit_bytes if probe is not None else None
        ),
        "cycle_latency_sample_count": snapshot.completed_cycle_count,
        "cycle_latency_distribution_ns": list(snapshot.recent_cycle_latencies_ns),
        "last_probe_failure": snapshot.last_probe_failure,
        "retry_queue_budget": asdict(budget.latest),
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
        ("producer_diagnostics", lambda: _producer_diagnostics(hass)),
        ("divergence_holds", lambda: _divergence_holds(hass)),
        ("timing", lambda: _timing(hass)),
        ("clock", lambda: _clock(hass)),
        ("committed_state_observers", lambda: _committed_state_observers(hass)),
        ("retry_queue", lambda: _retry_queue(hass)),
        ("runtime_health", lambda: _runtime_health(hass)),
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
        durable = await runtime.read_durable_diagnostics()
    except Exception as error:
        for name in (
            "notification_outbox",
            "observation_continuity",
            "durable_queue_losses",
        ):
            result[name] = {"section_error": type(error).__name__}
    else:
        for name, builder in (
            (
                "notification_outbox",
                lambda: _notification_outbox(hass, durable, generated_at),
            ),
            ("observation_continuity", lambda: _observation_continuity(hass, durable)),
            ("durable_queue_losses", lambda: _durable_queue_losses(durable)),
        ):
            try:
                result[name] = builder()
            except Exception as error:
                result[name] = {"section_error": type(error).__name__}
    try:
        mapping, person_ids = _pseudonyms(active)
    except Exception as error:
        for name in (
            "generation",
            "producer_diagnostics",
            "divergence_holds",
            "timing",
            "clock",
            "committed_state_observers",
            "retry_queue",
            "runtime_health",
            "notification_outbox",
            "observation_continuity",
            "durable_queue_losses",
            *WINDOWED_SECTIONS,
        ):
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
