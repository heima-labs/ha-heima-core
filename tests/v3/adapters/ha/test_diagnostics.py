"""DIAG-1 shared export and administrator boundary."""

import asyncio
import platform
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.diagnostics import async_get_config_entry_diagnostics
from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.build_info import load_build_identity
from custom_components.heima.v3.adapters.ha.diagnostics import (
    _bound_lists,
    _encoded_size,
    _pseudonyms,
    _redact,
    register_diagnostics_websocket,
)
from custom_components.heima.v3.adapters.ha.info_websocket import (
    build_versions,
    register_info_websocket,
)
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.location import Location, location_key_json
from custom_components.heima.v3.contracts.timing import AtJob, CronEntry, IntervalRecurrence, Window
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    NormalizedActuatorObservationEdge,
)
from custom_components.heima.v3.runtime.clock import ClockComparison, ClockGap
from custom_components.heima.v3.runtime.committed_state_observers import (
    CommittedStateObservers,
    CommittedStateSubscription,
)
from custom_components.heima.v3.runtime.divergence_hold import (
    ConfirmedChannelTarget,
    DivergenceHoldManager,
    facet_fingerprint,
)
from custom_components.heima.v3.runtime.event_claim_admission import ProducerDiagnostic
from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.layer6_recipient_staging import NotificationRecipient
from custom_components.heima.v3.runtime.persistence_health import DurableWriteOutcome
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.queue_loss import GlobalQueueLoss
from custom_components.heima.v3.runtime.retry_queue_policy import retry_queue_budget
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.clock_gap_owner import ClockGapDiagnostic
from custom_components.heima.v3.storage.clock_gaps import ClockGapDurability
from custom_components.heima.v3.storage.read_durable_diagnostics import (
    BoundStreamLoss,
    DurableDiagnosticsRead,
    GlobalLossEpoch,
    OpenSourceAgeGap,
    OutboxCount,
    ProcessInterruption,
    read_durable_diagnostics,
)
from tests.v3.support.recipient_builders import recipient_candidate


class _Api:
    def __init__(self):
        self.handlers = {}
        self.schemas = {}

    def websocket_command(self, schema):
        def bind(handler):
            self.schemas[schema["type"]] = schema
            self.handlers[schema["type"]] = handler
            return handler

        return bind

    def async_response(self, handler):
        return handler

    def async_register_command(self, _hass, _handler):
        assert _hass is self.hass


class _Connection:
    def __init__(self, admin):
        self.user = SimpleNamespace(is_admin=admin)
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


@pytest.fixture
def setup(monkeypatch, tmp_path: Path):
    from custom_components.heima.v3.adapters.ha import diagnostics, info_websocket

    started = datetime(2026, 12, 3, 10, tzinfo=UTC)
    monkeypatch.setattr(diagnostics, "process_start", lambda: started)
    monkeypatch.setattr(info_websocket, "process_start", lambda: started)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 3, 11, tzinfo=tz)

    monkeypatch.setattr(info_websocket, "datetime", FrozenDateTime)
    voluptuous = ModuleType("voluptuous")

    class Optional:
        def __init__(self, key, default):
            self.key = key
            self.default = default

    class In:
        def __init__(self, values):
            self.values = values

    voluptuous.Optional = Optional
    voluptuous.In = In
    monkeypatch.setitem(sys.modules, "voluptuous", voluptuous)
    package = tmp_path / "heima"
    package.mkdir()
    (package / "manifest.json").write_text('{"version": "3.0.0-dev"}')
    identity = load_build_identity(package)
    api = _Api()
    websocket = ModuleType("homeassistant.components.websocket_api")
    websocket.websocket_command = api.websocket_command
    websocket.async_response = api.async_response
    websocket.async_register_command = api.async_register_command
    const = ModuleType("homeassistant.const")
    const.__version__ = "2026.11.0"
    monkeypatch.setitem(sys.modules, "homeassistant.components.websocket_api", websocket)
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)

    async def executor(target):
        return target()

    async def records():
        return None, {}

    async def windowed(_start, _end):
        return {name: [] for name in ("decisions", "apply_outcomes", "holds", "runtime_errors")}

    async def durable():
        return DurableDiagnosticsRead((), None, None, (), (), ())

    health = HealthProjection()
    health.rebuild(manifest_active=False)
    runtime = SimpleNamespace(
        active_composition=None,
        read_info_records=records,
        read_diagnostics_records=windowed,
        read_durable_diagnostics=durable,
    )
    hass = SimpleNamespace(
        data={
            "heima": runtime,
            "heima_build_identity": identity,
            "heima_health": health,
            "heima_system_health_notifications": SimpleNamespace(pending_jobs=(), diagnostics={}),
        },
        async_add_executor_job=executor,
    )
    api.hass = hass
    register_info_websocket(hass, runtime, identity)
    register_diagnostics_websocket(hass, runtime, identity)
    return api, hass, runtime


def _query(api, hass, kind, admin=True, **fields):
    connection = _Connection(admin)
    message = {"type": kind, "id": 1, **fields}
    if kind == "heima/v3/diagnostics":
        optional = next(key for key in api.schemas[kind] if hasattr(key, "default"))
        allowed = api.schemas[kind][optional].values
        message["window"] = fields.get("window", optional.default)
        if message["window"] not in allowed:
            raise ValueError("Invalid window")
    asyncio.run(api.handlers[kind](hass, connection, message))
    return connection


@pytest.mark.spec("CA4-240/S1")
@pytest.mark.spec("CA4-240/S2")
@pytest.mark.spec("CA4-240/S3")
@pytest.mark.spec("CA4-240/S4")
@pytest.mark.spec("CA4-240/S6")
def test_system_health_query_shares_diagnostics_section_and_rejects_guest(setup):
    api, hass, _runtime = setup
    health = hass.data["heima_health"]
    health.set_manifest_active(True)
    assert _query(api, hass, "heima/v3/system/health").results[0][1] == {
        "state": "ok",
        "runtime_error_causes": [],
        "persistence": {"write_failing": False},
        "degradation_codes": [],
    }
    health.set_degradation("clock_discontinuity", True)
    health.set_degradation("probe_stale", True)
    queried = _query(api, hass, "heima/v3/system/health").results[0][1]
    assert queried["state"] == "degraded"
    assert queried["degradation_codes"] == ["clock_discontinuity", "probe_stale"]
    assert queried == _query(api, hass, "heima/v3/diagnostics").results[0][1]["health"]
    health.set_manifest_active(False)
    queried = _query(api, hass, "heima/v3/system/health").results[0][1]
    assert queried["state"] == "error"
    assert queried["runtime_error_causes"] == ["no_active_manifest"]
    guest = _query(api, hass, "heima/v3/system/health", admin=False)
    assert guest.results == []
    assert guest.errors[0][1] == "unauthorized"


@pytest.mark.parametrize(
    ("user", "allowed"),
    [
        (None, False),
        (SimpleNamespace(is_admin=False), False),
        (SimpleNamespace(is_admin=True), True),
    ],
)
def test_system_health_query_admin_conditions(setup, user, allowed):
    api, hass, _runtime = setup
    connection = _Connection(False)
    connection.user = user
    asyncio.run(api.handlers["heima/v3/system/health"](hass, connection, {"id": 1}))
    assert bool(connection.results) is allowed
    assert bool(connection.errors) is not allowed


def test_entry_points_share_sections_and_versions_with_no_active_manifest(setup):
    api, hass, _runtime = setup
    queried = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    downloaded = asyncio.run(async_get_config_entry_diagnostics(hass, object()))
    info = _query(api, hass, "heima/v3/system/info").results[0][1]
    assert (
        set(queried)
        == set(downloaded)
        == {
            "schema",
            "generated_at",
            "window",
            "versions",
            "generation",
            "health",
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
            "decisions",
            "apply_outcomes",
            "holds",
            "runtime_errors",
        }
    )
    assert queried["schema"] == downloaded["schema"] == "heima_diagnostics_v1"
    assert datetime.fromisoformat(queried["generated_at"]).tzinfo == UTC
    assert (
        queried["generation"]
        == downloaded["generation"]
        == {
            "composed_generation_id": None,
            "manifest": None,
            "configuration": {},
        }
    )
    assert queried["health"] == downloaded["health"]
    for name in (
        "producer_diagnostics",
        "divergence_holds",
        "clock",
        "committed_state_observers",
        "retry_queue",
        "runtime_health",
    ):
        assert queried[name] == {"section_error": "LookupError"}
    assert queried["timing"] == {
        "active_cycle": {"section_error": "LookupError"},
        "system_health_notifications": {"pending_jobs": []},
    }
    assert queried["versions"] == downloaded["versions"]
    assert queried["health"]["state"] == "error"
    assert queried["health"]["runtime_error_causes"] == ["no_active_manifest"]
    assert queried["versions"] == info["versions"]
    assert queried["versions"] == {
        "core_version": "3.0.0-dev",
        "build_fingerprint": hass.data["heima_build_identity"].build_fingerprint,
        "source_revision": None,
        "home_assistant_version": "2026.11.0",
        "python_version": platform.python_version(),
        "panel_bundle_id": None,
        "process_start": "2026-12-03T10:00:00+00:00",
        "uptime_seconds": 3600.0,
        "restart_required": False,
        "last_system_commit": None,
        "active_generation": None,
        "persisted_schemas": {},
        "code_upgrade_versions": info["versions"]["code_upgrade_versions"],
        "errors": {},
    }


def test_resident_rejected_and_window_schema(setup):
    api, hass, _runtime = setup
    denied = _query(api, hass, "heima/v3/diagnostics", admin=False)
    assert denied.errors == [(1, "unauthorized", "Administrator role is required")]
    assert denied.results == []
    accepted = _query(api, hass, "heima/v3/diagnostics", window="7d")
    assert accepted.results[0][0] == 1
    assert accepted.results[0][1]["schema"] == "heima_diagnostics_v1"
    optional = next(key for key in api.schemas["heima/v3/diagnostics"] if hasattr(key, "default"))
    assert (optional.key, optional.default) == ("window", "24h")
    with pytest.raises(ValueError, match="Invalid window"):
        _query(api, hass, "heima/v3/diagnostics", window="30d")


def test_windowed_builder_and_ha_default(setup):
    api, hass, runtime = setup

    async def windowed(start, end):
        assert end > start
        record = {"when": start, "value": "older" if end[:10] != start[:10] else "same"}
        return {
            "decisions": [record]
            if (datetime.fromisoformat(end) - datetime.fromisoformat(start)).days == 7
            else [],
            "apply_outcomes": [],
            "holds": [],
            "runtime_errors": [],
        }

    runtime.read_diagnostics_records = windowed
    one_day = asyncio.run(async_get_config_entry_diagnostics(hass, object()))
    seven_days = _query(api, hass, "heima/v3/diagnostics", window="7d").results[0][1]
    assert one_day["window"]["name"] == "24h"
    assert seven_days["window"]["name"] == "7d"
    assert one_day["decisions"] == {"records": []}
    assert len(seven_days["decisions"]["records"]) == 1
    assert (
        datetime.fromisoformat(one_day["window"]["end"])
        - datetime.fromisoformat(one_day["window"]["start"])
    ) == timedelta(days=1)


def test_windowed_read_failure_isolated(setup):
    api, hass, runtime = setup

    async def broken(_start, _end):
        raise OSError("private database path")

    runtime.read_diagnostics_records = broken
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    for name in ("decisions", "apply_outcomes", "holds", "runtime_errors"):
        assert result[name] == {"section_error": "OSError"}
    assert result["generation"]["configuration"] == {}
    assert result["health"]["state"] == "error"
    assert "private database path" not in str(result)


def test_live_owner_sections_and_hold_durability(setup):
    api, hass, _runtime = setup
    when = "2026-12-03T11:00:00.000000+00:00"
    key = ("lamp", "on_off")
    holds = DivergenceHoldManager(frozenset({key}), "actuator-generation")
    holds.confirm(
        ConfirmedChannelTarget(
            *key,
            "reaction-1",
            "generation-1",
            "activation-1",
            "target-1",
            (("power", "false"),),
            "epoch-1",
            1,
            Window(30),
        )
    )
    transition = holds.observe(
        NormalizedActuatorObservationEdge(
            *key,
            "edge-2",
            "epoch-1",
            2,
            (("power", "true"),),
            ("power",),
            when,
            "unknown",
            "none",
        )
    )
    assert transition is not None
    queue = SimpleNamespace(
        queued_facts=(
            SimpleNamespace(
                fact=SimpleNamespace(
                    fact_type="manual_hold.lifecycle",
                    value={"operation_id": transition.operation_id},
                )
            ),
        ),
        queued_bytes=123,
        capacity_bytes=33554432,
        stream_losses=(),
        global_loss=None,
        pending_global_loss=None,
        closing_global_loss=None,
        discarded_by_stream={"manual_hold.lifecycle": 1},
        global_discarded_counts=(2, 1),
        closure_new_epoch_count=1,
    )
    observers = CommittedStateObservers()
    observers.redeclare(
        (
            (
                CommittedStateSubscription(
                    "subscriber-1",
                    state_identity_key("room.signal", Location("room", room_id="lab")),
                ),
                lambda _change: None,
            ),
        )
    )
    active = SimpleNamespace(
        producer_diagnostics=(
            ProducerDiagnostic("producer-1", "bad_shape", "room.signal", 2, when),
        ),
        divergence_holds=holds.live_holds,
        hold_audit_failures={},
        hold_audit_discards={},
        retry_queue=queue,
        retry_queue_budget=retry_queue_budget(None),
        pending_jobs=(AtJob("job-1", "owner-1", when, "test", "elapsed"),),
        cron_entries=(CronEntry("cron-1", "owner-1", IntervalRecurrence(Window(60)), "tick"),),
        clock_gaps=(
            ClockGapDurability("gap-1", ClockGap(when, None, True), True, False, None, None),
        ),
        clock_gap_diagnostics=(
            ClockGapDiagnostic(
                "gap-1",
                "backward",
                2_000_000_000,
                "cycle_start",
                True,
                "wall_clock_exceeds_floor",
                (("owner-1", "job-1"),),
                (("owner-2", "job-2", "RuntimeError"),),
            ),
        ),
        last_clock_comparison=ClockComparison(
            when,
            -2_000_000_000,
            "backward",
            detection_point="cycle_start",
            wall_behind_floor=True,
        ),
        last_cycle_instant=when,
        execution_instant=when,
        committed_states=observers,
        epoch_id="epoch-1",
        baseline_epoch_id="baseline-1",
        baseline_loss=GlobalQueueLoss(when, when, when, AppendOrder(1, 1)),
        recovery_key_counts=(2, 1),
    )
    hass.data["heima_active_cycle"] = active
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    hold = result["divergence_holds"]["entries"][0]
    assert hold == {
        "actuator_id": "lamp",
        "controlled_channel": "on_off",
        "hold_id": transition.entry.hold_id,
        "divergent_facets": ["power"],
        "scope": "channel",
        "release_mode": "fixed_duration",
        "expires_at": "2026-12-03T11:00:30.000000+00:00",
        "remaining_seconds": 30,
        "next_step_identity": None,
        "reaction_id": "reaction-1",
        "reaction_generation_id": "generation-1",
        "reaction_activation_id": "activation-1",
        "origin": "unknown",
        "origin_proof": "none",
        "manual_actor": None,
        "expected_values": {"power": "false"},
        "observed_values": {"power": "true"},
        "expected_fingerprint": facet_fingerprint({"power": "false"}),
        "observed_fingerprint": facet_fingerprint({"power": "true"}),
        "last_operation_id": transition.operation_id,
        "audit_constructed": True,
        "audit_discarded": False,
        "durability_pending": True,
        "written": False,
    }
    other = replace(
        holds.live_holds[0],
        entry=replace(holds.live_holds[0].entry, actuator_id="other"),
        last_operation_id="other-operation",
    )
    active.divergence_holds = (*holds.live_holds, other)
    active.hold_audit_failures = {key: transition.operation_id}
    marked = _query(api, hass, "heima/v3/diagnostics").results[0][1]["divergence_holds"]["entries"]
    assert [item["audit_constructed"] for item in marked] == [False, True]
    assert [item["audit_discarded"] for item in marked] == [False, False]
    active.divergence_holds = holds.live_holds
    active.hold_audit_failures = {}
    assert result["timing"]["active_cycle"]["pending_jobs"][0]["job_id"] == "job-1"
    assert result["timing"]["active_cycle"]["cron_entries"][0]["job_id"] == "cron-1"
    assert result["clock"]["gaps"][0]["opening_receipt_present"] is False
    assert result["clock"]["last_cycle_instant"] == when
    assert result["clock"]["last_clock_comparison"]["adjustment_ns"] == -2_000_000_000
    assert result["clock"]["gaps"][0]["size_ns"] == 2_000_000_000
    assert result["clock"]["gaps"][0]["direction"] == "backward"
    assert result["clock"]["gaps"][0]["detection_point"] == "cycle_start"
    assert result["clock"]["gaps"][0]["wall_behind_floor"] is True
    assert result["clock"]["gaps"][0]["end_rule"] == "wall_clock_exceeds_floor"
    assert result["clock"]["gaps"][0]["rearm_failures"] == [
        {"owner": "owner-2", "job_id": "job-2", "error_type": "RuntimeError"}
    ]
    assert result["clock"]["gaps"][0]["rearmed_jobs"] == [{"owner": "owner-1", "job_id": "job-1"}]
    assert result["retry_queue"]["capacity_bytes"] == 33554432
    assert result["retry_queue"]["budget_source"] == "floor"
    assert result["retry_queue"]["pending_recovery_keys"] == 2
    assert result["retry_queue"]["acknowledged_recovery_keys"] == 1
    assert result["retry_queue"]["baseline_loss"]["first_lost_at"] == when
    assert result["retry_queue"]["discarded_by_stream"] == {"manual_hold.lifecycle": 1}
    assert result["retry_queue"]["global_discarded_facts"] == 2
    assert result["retry_queue"]["global_discarded_boundaries"] == 1
    assert result["retry_queue"]["closure_new_epoch_count"] == 1
    queue.global_loss = GlobalQueueLoss(when, when, when, AppendOrder(2, 1))
    assert (
        _query(api, hass, "heima/v3/diagnostics").results[0][1]["retry_queue"][
            "discarded_by_stream"
        ]
        == {}
    )
    queue.global_loss = None
    assert result["committed_state_observers"]["subscriptions"][0]["pending"] is False
    assert result["committed_state_observers"]["subscriptions"][0]["failure_count"] == 0
    assert (
        result["committed_state_observers"]["subscriptions"][0]["last_delivered_cycle_when"] is None
    )
    queue.queued_facts = ()
    active.hold_audit_discards = {key: transition.operation_id}
    discarded = _query(api, hass, "heima/v3/diagnostics").results[0][1]["divergence_holds"][
        "entries"
    ][0]
    assert discarded["audit_discarded"] is True
    assert discarded["durability_pending"] is False
    assert discarded["audit_constructed"] is True
    assert discarded["written"] is False
    active.divergence_holds = (*holds.live_holds, other)
    assert [
        item["audit_discarded"]
        for item in _query(api, hass, "heima/v3/diagnostics").results[0][1]["divergence_holds"][
            "entries"
        ]
    ] == [True, False]
    active.divergence_holds = holds.live_holds
    assert (
        _query(api, hass, "heima/v3/diagnostics").results[0][1]["divergence_holds"]["entries"][0][
            "durability_pending"
        ]
        is False
    )
    active.execution_instant = "2026-12-03T11:00:31.000000+00:00"
    assert (
        _query(api, hass, "heima/v3/diagnostics").results[0][1]["divergence_holds"]["entries"][0][
            "remaining_seconds"
        ]
        == 0
    )


def test_new_section_failure_is_isolated(setup):
    api, hass, _runtime = setup

    class BrokenProducer:
        @property
        def producer_diagnostics(self):
            raise RuntimeError("private producer detail")

        pending_jobs = ()
        cron_entries = ()

    hass.data["heima_active_cycle"] = BrokenProducer()
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["producer_diagnostics"] == {"section_error": "RuntimeError"}
    assert result["timing"] == {
        "active_cycle": {"pending_jobs": [], "cron_entries": []},
        "system_health_notifications": {"pending_jobs": []},
    }
    assert result["health"]["state"] == "error"
    assert "private producer detail" not in str(result)


def test_new_sections_redact_person_references(setup):
    api, hass, runtime = setup
    preview = _preview(person=True)
    runtime.active_composition = SimpleNamespace(
        registry=preview.registry,
        layer6=preview.layer6,
        producers=SimpleNamespace(manifest=SimpleNamespace(actor_ref="system")),
    )
    observers = CommittedStateObservers()
    observers.redeclare(
        (
            (
                CommittedStateSubscription(
                    "person-observer",
                    state_identity_key("person.signal", Location("room", room_id="p")),
                ),
                lambda _change: None,
            ),
        )
    )
    hass.data["heima_active_cycle"] = SimpleNamespace(
        producer_diagnostics=(
            ProducerDiagnostic(
                "producer-p", "bad_shape", "person.p", 1, "2026-12-03T11:00:00.000000+00:00"
            ),
        ),
        committed_states=observers,
    )
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["producer_diagnostics"]["entries"][0]["offending_ref"] == "person.person_1"
    assert (
        result["committed_state_observers"]["subscriptions"][0]["fact_key"]["where"]["room_id"]
        == "person_1"
    )


def test_builder_caps_redacted_records(setup, monkeypatch):
    api, hass, runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    async def windowed(_start, _end):
        return {
            "decisions": [{"value": "private" * 50, "n": index} for index in range(10)],
            "apply_outcomes": [],
            "holds": [],
            "runtime_errors": [],
        }

    runtime.read_diagnostics_records = windowed
    monkeypatch.setattr(diagnostics, "DIAGNOSTICS_MAX_BYTES", 3000)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert _encoded_size(result) <= 3000
    kept = result["decisions"]["records"]
    assert 0 < len(kept) < 10
    assert [record["n"] for record in kept] == list(range(10 - len(kept), 10))


def _bounded_example(monkeypatch, counts, cap):
    from custom_components.heima.v3.adapters.ha import diagnostics

    names = ("decisions", "apply_outcomes", "holds", "runtime_errors")
    result = {"configuration": {"complete": "c" * 40}}
    for name, count in zip(names, counts, strict=True):
        result[name] = {"records": [{"n": index, "text": "é" * 30} for index in range(count)]}
    monkeypatch.setattr(diagnostics, "DIAGNOSTICS_MAX_BYTES", cap)
    _bound_lists(result)
    return result


@pytest.mark.spec("CA4-233/S1")
@pytest.mark.spec("CA4-233/S7")
def test_no_truncation_while_file_fits(monkeypatch):
    full = _bounded_example(monkeypatch, (1, 5, 1, 1), 100_000)
    result = _bounded_example(monkeypatch, (1, 5, 1, 1), _encoded_size(full))
    assert result == full


@pytest.mark.spec("CA4-233/S2")
@pytest.mark.spec("CA4-233/S7")
def test_unused_small_list_shares_go_to_large_list(monkeypatch):
    full = _bounded_example(monkeypatch, (1, 8, 1, 1), 100_000)
    result = _bounded_example(monkeypatch, (1, 8, 1, 1), _encoded_size(full) - 70)
    assert _encoded_size(result) <= _encoded_size(full) - 70
    for name in ("decisions", "holds", "runtime_errors"):
        assert result[name] == full[name]
    kept = result["apply_outcomes"]["records"]
    assert kept == full["apply_outcomes"]["records"][-len(kept) :]
    assert result["apply_outcomes"]["truncated"] == {"kept": len(kept), "dropped": 8 - len(kept)}


@pytest.mark.spec("CA4-233/S3")
def test_two_large_lists_share_capacity(monkeypatch):
    full = _bounded_example(monkeypatch, (6, 6, 0, 0), 100_000)
    result = _bounded_example(monkeypatch, (6, 6, 0, 0), _encoded_size(full) - 220)
    left = result["decisions"]["records"]
    right = result["apply_outcomes"]["records"]
    assert len(left) == len(right) < 6
    assert left == full["decisions"]["records"][-len(left) :]
    assert right == full["apply_outcomes"]["records"][-len(right) :]
    for name in ("decisions", "apply_outcomes"):
        assert result[name]["truncated"] == {
            "kept": len(result[name]["records"]),
            "dropped": 6 - len(result[name]["records"]),
        }


@pytest.mark.spec("CA4-233/S7")
def test_leftover_share_fills_smaller_records(monkeypatch):
    from custom_components.heima.v3.adapters.ha import diagnostics

    result = {name: {"records": []} for name in diagnostics.WINDOWED_SECTIONS}
    result["decisions"] = {"records": [{"text": "a" * 589} for _ in range(10)]}
    result["apply_outcomes"] = {"records": [{"text": "b" * 88} for _ in range(10)]}
    empty = {name: {"records": []} for name in diagnostics.WINDOWED_SECTIONS}
    empty["decisions"]["truncated"] = {"kept": 0, "dropped": 10}
    empty["apply_outcomes"]["truncated"] = {"kept": 0, "dropped": 10}
    cap = _encoded_size(empty) + 1400
    monkeypatch.setattr(diagnostics, "DIAGNOSTICS_MAX_BYTES", cap)

    _bound_lists(result)

    assert len(result["decisions"]["records"]) == 1
    assert len(result["apply_outcomes"]["records"]) == 8
    assert _encoded_size(result) <= cap

    exact = {name: {"records": []} for name in diagnostics.WINDOWED_SECTIONS}
    exact["decisions"] = {"records": [{"text": "a" * 589} for _ in range(10)]}
    exact["apply_outcomes"] = {"records": [{"text": "b" * 88} for _ in range(10)]}
    exact_cap = _encoded_size(result)
    monkeypatch.setattr(diagnostics, "DIAGNOSTICS_MAX_BYTES", exact_cap)
    _bound_lists(exact)
    assert len(exact["apply_outcomes"]["records"]) == 8
    assert _encoded_size(exact) == exact_cap


@pytest.mark.parametrize("kept", [1, 2, 3, 4])
def test_exact_byte_boundary_keeps_newest_suffix(monkeypatch, kept):
    full = _bounded_example(monkeypatch, (5, 0, 0, 0), 100_000)
    records = full["decisions"]["records"]
    expected = dict(full)
    expected["decisions"] = {
        "records": records[-kept:],
        "truncated": {"kept": kept, "dropped": 5 - kept},
    }
    exact = _encoded_size(expected)
    at = _bounded_example(monkeypatch, (5, 0, 0, 0), exact)
    below = _bounded_example(monkeypatch, (5, 0, 0, 0), exact - 1)
    assert at == expected
    assert len(below["decisions"]["records"]) == kept - 1
    assert _encoded_size(below) <= exact - 1


def test_truncation_count_digit_boundary(monkeypatch):
    full = _bounded_example(monkeypatch, (12, 0, 0, 0), 100_000)
    records = full["decisions"]["records"]
    expected = dict(full)
    expected["decisions"] = {
        "records": records[-10:],
        "truncated": {"kept": 10, "dropped": 2},
    }
    result = _bounded_example(monkeypatch, (12, 0, 0, 0), _encoded_size(expected))
    assert result == expected


@pytest.mark.spec("CA4-233/S4")
def test_nonwindowed_over_cap_remains_complete(monkeypatch):
    result = _bounded_example(monkeypatch, (2, 1, 1, 1), 30)
    assert result["configuration"] == {"complete": "c" * 40}
    for name, count in (
        ("decisions", 2),
        ("apply_outcomes", 1),
        ("holds", 1),
        ("runtime_errors", 1),
    ):
        assert result[name] == {"records": [], "truncated": {"kept": 0, "dropped": count}}


def test_nonwindowed_over_cap_preserves_empty_lists(monkeypatch):
    result = _bounded_example(monkeypatch, (2, 0, 0, 0), 30)
    assert result["decisions"] == {"records": [], "truncated": {"kept": 0, "dropped": 2}}
    for name in ("apply_outcomes", "holds", "runtime_errors"):
        assert result[name] == {"records": []}


@seed(233)
@settings(max_examples=35, deadline=None)
@given(
    st.tuples(*(st.integers(min_value=0, max_value=12) for _ in range(4))),
    st.integers(min_value=0, max_value=1500),
    st.tuples(*(st.integers(min_value=0, max_value=80) for _ in range(4))),
)
def test_windowed_cap_property(counts, spare, sizes):
    from custom_components.heima.v3.adapters.ha import diagnostics

    names = ("decisions", "apply_outcomes", "holds", "runtime_errors")
    result = {"configuration": {"complete": "c" * 40}}
    for name, count, size in zip(names, counts, sizes, strict=True):
        result[name] = {"records": [{"n": index, "text": "é" * size} for index in range(count)]}
    original = {name: list(result[name]["records"]) for name in names}
    empty = {"configuration": result["configuration"]}
    for name, count in zip(names, counts, strict=True):
        empty[name] = {"records": [], "truncated": {"kept": 0, "dropped": count}}
    cap = _encoded_size(empty) + spare
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(diagnostics, "DIAGNOSTICS_MAX_BYTES", cap)
        _bound_lists(result)
    assert _encoded_size(result) <= cap
    assert result["configuration"] == {"complete": "c" * 40}
    for name, count in zip(names, counts, strict=True):
        records = result[name]["records"]
        expected = original[name]
        assert records == (expected[-len(records) :] if records else [])
        if "truncated" in result[name]:
            assert result[name]["truncated"] == {
                "kept": len(records),
                "dropped": count - len(records),
            }
            next_count = len(records) + 1
            expanded = dict(result)
            expanded[name] = {"records": expected[-next_count:]}
            if next_count < count:
                expanded[name]["truncated"] = {
                    "kept": next_count,
                    "dropped": count - next_count,
                }
            assert _encoded_size(expanded) > cap


@pytest.mark.spec("CA4-233/S6")
def test_raising_section_does_not_block_others(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken(_runtime):
        raise ValueError("private personal detail")

    monkeypatch.setattr(diagnostics, "_generation", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["generation"] == {"section_error": "ValueError"}
    assert "private personal detail" not in str(result)
    assert result["versions"]["core_version"] == "3.0.0-dev"
    assert result["health"]["state"] == "error"


def test_missing_health_projection_is_section_error(setup):
    api, hass, _runtime = setup
    del hass.data["heima_health"]
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["health"] == {"section_error": "LookupError"}
    assert result["generation"]["manifest"] is None


def test_runtime_health_builder_failure_is_section_error(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken(_hass):
        raise ValueError("private probe detail")

    monkeypatch.setattr(diagnostics, "_runtime_health", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["runtime_health"] == {"section_error": "ValueError"}
    assert "private probe detail" not in str(result)


def test_versions_section_failure_keeps_generation_and_health(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    async def broken(*_args):
        raise RuntimeError("private personal detail")

    monkeypatch.setattr(diagnostics, "build_versions", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["versions"] == {"section_error": "RuntimeError"}
    assert result["generation"]["manifest"] is None
    assert result["health"]["state"] == "error"
    assert "private personal detail" not in str(result)


def test_process_start_failure_is_a_versions_section_error(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken():
        raise ValueError("private personal detail")

    monkeypatch.setattr(diagnostics, "process_start", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["versions"] == {"section_error": "ValueError"}
    assert result["generation"]["manifest"] is None
    assert result["health"]["state"] == "error"
    assert "private personal detail" not in str(result)


def test_versions_partial_read_failures_are_kept(setup):
    _api, hass, _runtime = setup

    async def executor(_target):
        raise OSError("private file path")

    async def records():
        raise RuntimeError("private database path")

    identity = SimpleNamespace(
        core_version=None,
        build_fingerprint="fingerprint",
        source_revision=None,
        panel_bundle_id=None,
        restart_required=lambda: False,
    )
    hass.async_add_executor_job = executor
    runtime = SimpleNamespace(active_composition=None, read_info_records=records)
    versions = asyncio.run(
        build_versions(hass, runtime, identity, datetime(2026, 12, 3, 10, tzinfo=UTC), None)
    )
    assert versions["restart_required"] is None
    assert versions["persisted_schemas"] == {}
    assert versions["errors"] == {
        "restart_required": "package_unreadable",
        "last_system_commit": "history_unreadable",
        "persisted_schemas": "schema_unreadable",
        "core_version": "manifest_unreadable",
    }


def test_versions_missing_ha_version_and_zero_uptime(setup, monkeypatch):
    _api, hass, runtime = setup
    monkeypatch.delattr(sys.modules["homeassistant.const"], "__version__")
    started = datetime(2026, 12, 3, 11, tzinfo=UTC)
    versions = asyncio.run(
        build_versions(hass, runtime, hass.data["heima_build_identity"], started, None)
    )
    assert versions["home_assistant_version"] is None
    assert versions["uptime_seconds"] == 0


def _preview(*, person=False, entity_id="person.p", linked=True):
    edits = []
    if person:
        edits.append(
            {
                "owner_layer": "layer2",
                "object_kind": "person",
                "object_id": "p",
                "operation": "add",
                "expected_fingerprint": None,
                "payload": {"ha_person_id": "p", "household_role": "resident", "ha_user_id": "u"},
            }
        )
    edits.append(
        {
            "owner_layer": "layer6",
            "object_kind": "recipient",
            "object_id": "p" if linked else "recipient-original",
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {
                "recipient_id": "p" if linked else "recipient-original",
                "ha_person_id": "p" if linked else None,
                "endpoints": [{"service": "notify.mobile_app_phone", "supports_actions": False}],
                "administrator": True,
            },
        }
    )
    return recipient_candidate(
        {"base_composed_generation_id": None, "edits": edits},
        person_source=HAPersonSource("p", entity_id, 0) if person else None,
    )


def _strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield value


@pytest.mark.spec("CA4-232/S1")
@pytest.mark.spec("CA4-232/S4")
def test_active_configuration_and_person_redaction(setup):
    api, hass, runtime = setup
    preview = _preview(person=True)
    runtime.active_composition = SimpleNamespace(
        registry=preview.registry,
        records=preview.records,
        layer6=preview.layer6,
        producers=SimpleNamespace(
            manifest=replace(
                preview.producers.manifest,
                actor_ref="u",
                invalidated_dependents=("occupancy.evidence.person.p",),
            )
        ),
    )
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    downloaded = asyncio.run(async_get_config_entry_diagnostics(hass, object()))
    assert {
        key: value for key, value in result.items() if key not in ("generated_at", "window")
    } == {key: value for key, value in downloaded.items() if key not in ("generated_at", "window")}
    strings = set(_strings(result))
    assert not {"p", "u", "person.p", "notify.mobile_app_phone"} & strings
    assert not any(value.endswith(".p") for value in strings)
    assert "occupancy.evidence.person.person_1" in strings
    assert "person.person_1" in strings
    assert "person_1" in strings
    assert "ha_user_1" in strings
    assert "notify_target_1" in strings
    assert result["generation"]["composed_generation_id"] == (
        runtime.active_composition.producers.manifest.composed_generation_id
    )
    assert result["versions"]["active_generation"]["manifest_id"] == (
        runtime.active_composition.producers.manifest.composed_generation_id
    )
    assert _redact({"entity_id": "person.p"}, {}, frozenset()) == {"entity_id": "person.p"}
    configuration = result["generation"]["configuration"]
    assert set(configuration) == {record.ref.layer for record in runtime.active_composition.records}
    assert "guest_stay_defaults" in str(configuration["layer2"])
    layer2 = configuration["layer2"]
    person = next(
        item["definition"] for item in layer2["objects"] if item["object_kind"] == "person"
    )
    assert person["ha_person_id"] == "person_1"
    assert person["ha_user_id"] == "ha_user_1"
    assert layer2["inputs"]["person_sources"][0]["entity_id"] == "person.person_1"
    recipient_object = configuration["layer6"]["objects"][0]
    assert recipient_object["object_kind"] == "recipient"
    assert recipient_object["object_id"] == "person_1"
    recipient = recipient_object["definition"]
    assert recipient["recipient_id"] == recipient["ha_person_id"] == "person_1"
    assert recipient["endpoints"][0]["service"] == "notify_target_1"
    assert result["generation"]["manifest"]["actor_ref"] == "ha_user_1"


@pytest.mark.spec("CA4-232/S2")
def test_renamed_person_entity_follows_source(setup):
    api, _hass, runtime = setup
    runtime.active_composition = _preview(person=True, entity_id="person.renamed")
    strings = set(_strings(_query(api, _hass, "heima/v3/diagnostics").results[0][1]))
    assert "person.renamed" not in strings
    assert "person.person_1" in strings


@pytest.mark.spec("CA4-232/S5")
def test_no_person_preserves_other_entity_ids(setup):
    api, hass, runtime = setup
    runtime.active_composition = _preview(linked=False)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    strings = set(_strings(result))
    assert "recipient_1" in strings
    assert "notify_target_1" in strings
    assert result["generation"]["manifest"]["actor_ref"] == "ha_user_1"
    assert _redact({"entity_id": "device_tracker.p"}, {}, frozenset()) == {
        "entity_id": "device_tracker.p"
    }


@pytest.mark.spec("CA4-232/S3")
def test_tracker_entity_with_person_suffix_stays(setup):
    api, hass, runtime = setup
    runtime.active_composition = _preview(person=True)
    mapping, person_ids = _pseudonyms(runtime.active_composition)
    assert _redact({"entity_id": "device_tracker.p"}, mapping, person_ids) == {
        "entity_id": "device_tracker.p"
    }
    assert _redact({"source_entity_id": "device_tracker.p"}, mapping, person_ids) == {
        "source_entity_id": "device_tracker.p"
    }
    assert _redact({"entity_id": "light.lamp"}, mapping, person_ids) == {"entity_id": "light.lamp"}
    assert _redact({"p": "occupancy.evidence.person.p"}, mapping, person_ids) == {
        "person_1": "occupancy.evidence.person.person_1"
    }
    assert (
        _query(api, hass, "heima/v3/diagnostics").results[0][1]["generation"]["manifest"]
        is not None
    )


@pytest.mark.spec("CA4-232/S4")
def test_entity_id_list_only_replaces_exact_person_entity(setup):
    _api, _hass, runtime = setup
    runtime.active_composition = _preview(person=True)
    mapping, person_ids = _pseudonyms(runtime.active_composition)
    assert _redact(
        {
            "calendar_entity_ids": ["calendar.p", "person.p"],
            "fact_type": "occupancy.evidence.person.p",
        },
        mapping,
        person_ids,
    ) == {
        "calendar_entity_ids": ["calendar.p", "person.person_1"],
        "fact_type": "occupancy.evidence.person.person_1",
    }


def test_pseudonym_numbers_sort_original_values_and_cover_orphan_link():
    active = SimpleNamespace(
        registry=SimpleNamespace(
            persons=SimpleNamespace(
                persons=(Person("z", "resident", "u2"), Person("a", "guest", "u1"))
            ),
            person_producers=SimpleNamespace(sensors=()),
        ),
        layer6=SimpleNamespace(
            recipients=(
                NotificationRecipient("z-recipient", "z", (), True),
                NotificationRecipient("orphan", "gone", (), False),
                NotificationRecipient("unlinked", None, (), True),
            )
        ),
        producers=SimpleNamespace(manifest=SimpleNamespace(actor_ref="u0")),
    )
    mapping, person_ids = _pseudonyms(active)
    assert person_ids == frozenset({"a", "gone", "z"})
    assert {key: mapping[key] for key in ("a", "gone", "z")} == {
        "a": "person_1",
        "gone": "person_2",
        "z": "person_3",
    }
    assert mapping["z-recipient"] == "person_3"
    assert mapping["orphan"] == "person_2"
    assert mapping["unlinked"] == "recipient_1"
    assert [mapping[user] for user in ("u0", "u1", "u2")] == [
        "ha_user_1",
        "ha_user_2",
        "ha_user_3",
    ]


def test_system_actor_stays_when_same_text_is_a_user_id():
    active = SimpleNamespace(
        registry=SimpleNamespace(
            persons=SimpleNamespace(persons=()),
            person_producers=SimpleNamespace(sensors=()),
        ),
        layer6=SimpleNamespace(recipients=()),
        producers=SimpleNamespace(manifest=SimpleNamespace(actor_ref="system")),
    )
    mapping, _person_ids = _pseudonyms(active)
    assert "system" not in mapping


@pytest.mark.spec("CA4-233/S5")
def test_pseudonym_map_failure_suppresses_all_private_sections(setup, monkeypatch):
    api, hass, runtime = setup
    runtime.active_composition = _preview(person=True)
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken(_active):
        raise ValueError("private personal detail")

    monkeypatch.setattr(diagnostics, "_pseudonyms", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["generation"] == {"section_error": "ValueError"}
    for name in (
        "producer_diagnostics",
        "divergence_holds",
        "timing",
        "clock",
        "committed_state_observers",
        "retry_queue",
        "notification_outbox",
        "observation_continuity",
        "durable_queue_losses",
        "decisions",
        "apply_outcomes",
        "holds",
        "runtime_errors",
    ):
        assert result[name] == {"section_error": "ValueError"}
    assert result["versions"]["core_version"] == "3.0.0-dev"
    assert result["health"]["state"] == "error"
    assert "private personal detail" not in str(result)


@pytest.mark.spec("CA4-232/S1")
@pytest.mark.spec("CA4-236/S8")
@pytest.mark.spec("CA4-236/S9")
def test_durable_sections_and_person_stream_redaction(setup, monkeypatch):
    api, hass, runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 3, 11, tzinfo=tz)

    monkeypatch.setattr(diagnostics, "datetime", FrozenDateTime)
    runtime.active_composition = _preview(person=True)
    start = "2026-12-03T10:59:50.000000+00:00"
    blocked = "2026-12-03T10:59:55.000000+00:00"
    epoch = GlobalLossEpoch("epoch", start, blocked, blocked, True, None)
    fact_type = "occupancy.evidence.person.p"
    where_key = location_key_json(Location("casa"))

    async def durable():
        return DurableDiagnosticsRead(
            (
                OutboxCount("system.health", "ready", 2, start),
                OutboxCount("system.health", "prepared", 1, None),
                OutboxCount("person.notice", "prepared", 1, None),
            ),
            blocked,
            ProcessInterruption(9, None, None, None, True),
            (BoundStreamLoss("state", fact_type, where_key, start, blocked),),
            (epoch,),
            (OpenSourceAgeGap("state", fact_type, where_key, "gap", start),),
        )

    runtime.read_durable_diagnostics = durable
    hass.data["heima_active_cycle"] = SimpleNamespace(
        hold_audit_blocked_at=blocked,
        hold_audit_gap_streams=frozenset(
            {EventBufferStream("manual_hold.lifecycle", Location("casa"))}
        ),
        baseline_loss=GlobalQueueLoss(start, blocked, blocked, AppendOrder(1, 1)),
        unseeded_baseline_keys=frozenset({state_identity_key(fact_type, Location("casa"))}),
    )
    hass.data["heima_system_health_notifications"].diagnostics = {"delivery_retries": 3}
    hass.data["heima_health"].record_write_outcome(
        DurableWriteOutcome("continuity_watermark", "failed", True)
    )
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    outbox = result["notification_outbox"]
    assert outbox["write_outcomes"] == {"notification_outbox": None}
    watermark = result["observation_continuity"]["write_outcomes"]
    assert watermark["process_interruption"] is None and watermark["clock_boundary"] is None
    assert watermark["continuity_watermark"]["failure_count"] == 1
    assert watermark["continuity_watermark"]["last_failure_outcome"] == "failed"
    assert watermark["continuity_watermark"]["retained_failed_work"] is True
    assert outbox["counts"] == {
        "system.health": {"ready": 2, "prepared": 1},
        "person.notice": {"prepared": 1},
    }
    assert outbox["oldest_ready_age_seconds"] == {"system.health": 10.0, "person.notice": None}
    assert outbox["delivery_counters"] == {"delivery_retries": 3}
    continuity = result["observation_continuity"]
    assert continuity["watermark"] == blocked
    assert continuity["process_interruption"] == {
        "interruption_id": 9,
        "start_at": None,
        "closed_at": None,
        "closed_cycle_id": None,
        "open": True,
    }
    assert continuity["producer_blocked_at"] == blocked
    assert continuity["live_streams_error"] is None
    assert continuity["open_global_epoch"]["epoch_id"] == "epoch"
    assert continuity["streams"] == [
        {
            "kind": "event",
            "fact_type": "manual_hold.lifecycle",
            "where_key": where_key,
            "reasons": [
                {"reason": "required_stream_unavailable", "start": blocked, "source": "hold_audit"}
            ],
        },
        {
            "kind": "state",
            "fact_type": "occupancy.evidence.person.person_1",
            "where_key": where_key,
            "reasons": [
                {"reason": "queue_overflow", "start": blocked, "source": "unseeded_baseline"},
                {"reason": "required_stream_unavailable", "start": start, "source": "source_age"},
            ],
        },
    ]
    assert result["durable_queue_losses"]["streams"] == [
        {
            "kind": "state",
            "fact_type": "occupancy.evidence.person.person_1",
            "where_key": where_key,
            "first_lost_at": start,
            "last_lost_at": blocked,
        }
    ]


def test_continuity_keeps_durable_values_without_active_cycle(setup):
    api, hass, runtime = setup
    at = "2026-12-03T10:59:55.000000+00:00"
    where_key = location_key_json(Location("casa"))

    async def durable():
        return DurableDiagnosticsRead(
            (),
            at,
            ProcessInterruption(9, at, None, None, True),
            (),
            (GlobalLossEpoch("open", at, at, at, True, None),),
            (OpenSourceAgeGap("state", "room.signal", where_key, "gap", at),),
        )

    runtime.read_durable_diagnostics = durable
    assert "heima_active_cycle" not in hass.data
    continuity = _query(api, hass, "heima/v3/diagnostics").results[0][1]["observation_continuity"]
    assert continuity["watermark"] == at
    assert continuity["process_interruption"]["interruption_id"] == 9
    assert continuity["open_global_epoch"]["epoch_id"] == "open"
    assert continuity["producer_blocked_at"] == {"section_error": "LookupError"}
    assert continuity["live_streams_error"] == {"section_error": "LookupError"}
    assert continuity["streams"] == [
        {
            "kind": "state",
            "fact_type": "room.signal",
            "where_key": where_key,
            "reasons": [
                {"reason": "required_stream_unavailable", "start": at, "source": "source_age"}
            ],
        }
    ]


def test_unseeded_baseline_uses_live_loss_without_durable_epoch(setup):
    api, hass, runtime = setup
    at = "2026-12-03T10:59:55.000000+00:00"

    async def durable():
        return DurableDiagnosticsRead((), None, None, (), (), ())

    runtime.read_durable_diagnostics = durable
    hass.data["heima_active_cycle"] = SimpleNamespace(
        hold_audit_blocked_at=None,
        hold_audit_gap_streams=frozenset(),
        baseline_loss=GlobalQueueLoss(at, at, at, AppendOrder(1, 1)),
        unseeded_baseline_keys=frozenset({state_identity_key("room.signal", Location("casa"))}),
    )
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["observation_continuity"]["open_global_epoch"] is None
    assert result["observation_continuity"]["streams"][0]["reasons"] == [
        {"reason": "queue_overflow", "start": at, "source": "unseeded_baseline"}
    ]


def test_durable_and_live_failures_are_isolated(setup):
    api, hass, runtime = setup

    async def broken():
        raise OSError("private durable path")

    runtime.read_durable_diagnostics = broken
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    for name in ("notification_outbox", "observation_continuity", "durable_queue_losses"):
        assert result[name] == {"section_error": "OSError"}
    assert result["decisions"] == {"records": []}

    async def durable():
        return DurableDiagnosticsRead((), None, None, (), (), ())

    runtime.read_durable_diagnostics = durable
    hass.data["heima_active_cycle"] = SimpleNamespace(
        hold_audit_blocked_at=None,
        hold_audit_gap_streams=frozenset(),
        baseline_loss=None,
        unseeded_baseline_keys=frozenset(),
    )
    del hass.data["heima_system_health_notifications"]
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["notification_outbox"]["delivery_counters"] == {"section_error": "LookupError"}
    assert result["observation_continuity"]["streams"] == []
    assert result["observation_continuity"]["live_streams_error"] is None
    assert result["durable_queue_losses"] == {"streams": [], "global_epochs": []}
    hass.data["heima_active_cycle"].hold_audit_gap_streams = None
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["observation_continuity"]["live_streams_error"] == {"section_error": "TypeError"}
    assert result["observation_continuity"]["producer_blocked_at"] == {"section_error": "TypeError"}
    assert result["observation_continuity"]["streams"] == []
    assert result["notification_outbox"]["counts"] == {}
    assert result["durable_queue_losses"] == {"streams": [], "global_epochs": []}


def test_unseeded_baseline_keys_exist_only_during_baseline_loss():
    owner = object.__new__(HAActiveCycle)
    key = state_identity_key("room.signal", Location("casa"))
    owner._baseline_keys = (key,)
    owner._seeded_keys = set()
    owner._baseline_loss = None
    assert owner.unseeded_baseline_keys == frozenset()
    when = "2026-12-03T11:00:00.000000+00:00"
    owner._baseline_loss = GlobalQueueLoss(when, when, when, AppendOrder(1, 1))
    assert owner.unseeded_baseline_keys == frozenset({key})
    owner._seeded_keys.add(key)
    assert owner.unseeded_baseline_keys == frozenset()


def test_durable_diagnostics_closes_all_six_cursors():
    cursors = []

    class Cursor:
        closed = False

        def fetchall(self):
            return []

        def fetchone(self):
            return None

        def close(self):
            self.closed = True

    class Connection:
        def execute(self, _sql):
            cursor = Cursor()
            cursors.append(cursor)
            return cursor

    result = read_durable_diagnostics(Connection())
    assert result == DurableDiagnosticsRead((), None, None, (), (), ())
    assert len(cursors) == 6
    assert all(cursor.closed for cursor in cursors)


def test_durable_diagnostics_reads_open_interruption_from_sql():
    at = "2026-12-03T10:59:55.000000+00:00"

    class Cursor:
        def __init__(self, sql):
            self.sql = sql

        def fetchall(self):
            return []

        def fetchone(self):
            if "FROM process_interruptions_v1" in self.sql:
                return (9, at, None, None, 1)
            return None

        def close(self):
            pass

    class Connection:
        def execute(self, sql):
            assert isinstance(sql, str)
            return Cursor(sql)

    result = read_durable_diagnostics(Connection())
    assert result.process_interruption == ProcessInterruption(9, at, None, None, True)


@pytest.mark.parametrize("fail_on", ("fetchall", "fetchone"))
def test_durable_diagnostics_closes_cursor_after_read_failure(fail_on):
    cursors = []

    class Cursor:
        closed = False

        def fetchall(self):
            if fail_on == "fetchall":
                raise OSError("read failed")
            return []

        def fetchone(self):
            raise OSError("read failed")

        def close(self):
            self.closed = True

    class Connection:
        def execute(self, _sql):
            cursor = Cursor()
            cursors.append(cursor)
            return cursor

    with pytest.raises(OSError, match="read failed"):
        read_durable_diagnostics(Connection())
    assert cursors[-1].closed
