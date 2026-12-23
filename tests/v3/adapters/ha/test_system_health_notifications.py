"""Fallback delivery for unconfigured system.health notifications."""

import asyncio
from dataclasses import replace
from functools import partial
from sqlite3 import connect
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.system_health_notifications import (
    HASystemHealthNotifications,
    load_notification_fallback_texts,
    load_notification_templates,
    render_system_health,
)
from custom_components.heima.v3.contracts.configuration_reconciliation import (
    ConfigurationReconciliationOccurrence,
    ReconciliationChangeCount,
)
from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.runtime_health import RuntimeHealthOccurrence
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.clock import CycleClock, ExecutionClockReading
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from custom_components.heima.v3.runtime.event_cycle_ingress import EventCycleIngress
from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.layer6_recipient_staging import (
    NotificationEndpoint,
    NotificationRecipient,
)
from custom_components.heima.v3.runtime.notification_delivery import (
    DeliveryAttempt,
    NotificationDelivery,
    ReadyNotification,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.retry_queue_policy import queued_fact_bytes
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import prepare_state_producer_generation
from custom_components.heima.v3.runtime.system_health_notification import (
    CONFIGURATION_RECONCILED,
    SYSTEM_HEALTH_TAG,
    system_health_fact,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

NOW = EvidenceInstant("2026-12-01T10:00:00.000000+00:00")
_TASKS: set[asyncio.Task[None]] = set()


def track_task(coro):
    _TASKS.add(asyncio.create_task(coro))


async def finish_tasks():
    if _TASKS:
        await asyncio.gather(*tuple(_TASKS), return_exceptions=True)
        _TASKS.clear()


@pytest.fixture(autouse=True)
def clear_tasks():
    _TASKS.clear()


class Services:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, str, dict[str, str]]] = []
        self.fail = fail
        self.fail_services: set[str] = set()

    async def async_call(self, domain, service, data, **kwargs):
        assert kwargs == {"blocking": True, "return_response": False}
        self.calls.append((domain, service, data))
        if self.fail or service in self.fail_services:
            raise RuntimeError("fallback unavailable")


class PausingServices(Services):
    def __init__(self):
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def async_call(self, domain, service, data, **kwargs):
        self.started.set()
        await self.release.wait()
        await super().async_call(domain, service, data, **kwargs)


class FakeTimer:
    def __init__(self):
        self.now = 0.0
        self.pending = []

    def call_later(self, seconds, callback):
        handle = SimpleNamespace(due=self.now + seconds, callback=callback, cancelled=False)
        handle.cancel = lambda: setattr(handle, "cancelled", True)
        self.pending.append(handle)
        return handle

    async def advance(self, seconds):
        target = self.now + seconds
        while True:
            due = [
                handle for handle in self.pending if not handle.cancelled and handle.due <= target
            ]
            if not due:
                break
            handle = min(due, key=lambda item: item.due)
            self.pending.remove(handle)
            self.now = handle.due
            handle.callback()
            await finish_tasks()
        self.now = target


def owner(locale="en", *, fail=False, active=False):
    services = Services(fail=fail)
    hass = SimpleNamespace(config=SimpleNamespace(language=locale), services=services)
    # A missing manifest never reaches the writer or clock.
    notifications = HASystemHealthNotifications(
        hass,
        None,
        None,
        load_notification_fallback_texts(),
        manifest_active=active if callable(active) else lambda: active,
        schedule=track_task,
    )
    assert notifications.pending_jobs == ()
    return notifications, services


def occurrence(operation_id="a" * 64, phase="error_opened", sequence=1):
    return RuntimeHealthOccurrence(operation_id, sequence, phase, ("no_active_manifest",), NOW)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S3")
@pytest.mark.spec("CA4-225/S1")
@pytest.mark.parametrize("locale", ["en", "it", "missing"])
async def test_no_manifest_delivers_once_with_only_core_text_and_link(locale):
    notifications, services = owner(locale)
    notifications.on_runtime_health(occurrence())
    notifications.on_runtime_health(occurrence())
    await finish_tasks()
    assert len(services.calls) == 1
    domain, service, data = services.calls[0]
    assert (domain, service) == ("persistent_notification", "create")
    assert set(data) == {"notification_id", "message"}
    assert data["notification_id"] == SYSTEM_HEALTH_TAG
    expected = load_notification_fallback_texts().get(
        locale, load_notification_fallback_texts()["en"]
    )
    assert data["message"] == (expected + "\n\n[/heima/system/health](/heima/system/health)")
    assert "no_active_manifest" not in data["message"]
    assert notifications.diagnostics["system.health.deliveries_from_memory"] == 1
    assert notifications.diagnostics["system.health.fallback_deliveries"] == 1
    assert notifications.diagnostics.get("system.health.records_delivered", 0) == 0


@pytest.mark.asyncio
async def test_restored_replaces_error_at_the_same_notification_id():
    notifications, services = owner()
    notifications.on_runtime_health(occurrence())
    await finish_tasks()
    notifications.on_runtime_health(occurrence("b" * 64, "restored", 2))
    await finish_tasks()
    assert len(services.calls) == 2
    assert {call[2]["notification_id"] for call in services.calls} == {SYSTEM_HEALTH_TAG}


@pytest.mark.asyncio
async def test_failed_memory_fallback_gets_no_retry_before_commit():
    notifications, services = owner(fail=True)
    notifications.on_runtime_health(occurrence())
    await finish_tasks()
    notifications.deliver_uncommitted()
    await finish_tasks()
    assert len(services.calls) == 1
    assert notifications.diagnostics["system.health.failed_fallbacks"] == 1


@pytest.mark.asyncio
async def test_failed_batch_fallback_does_not_start_before_pair_admission():
    notifications, services = owner(active=True)
    notifications.on_runtime_health(occurrence())
    notifications.deliver_uncommitted()
    await finish_tasks()
    assert services.calls == []


@pytest.mark.asyncio
async def test_causes_changed_is_audit_only_even_before_activation():
    notifications, services = owner()
    notifications.on_runtime_health(occurrence(phase="causes_changed"))
    await finish_tasks()
    assert services.calls == []
    assert not any(not task.done() for task in _TASKS)


@pytest.mark.asyncio
async def test_conflicting_occurrence_is_rejected_without_second_delivery():
    notifications, services = owner()
    notifications.on_runtime_health(occurrence())
    with pytest.raises(ValueError, match="conflicting content"):
        notifications.on_runtime_health(occurrence(phase="restored"))
    await finish_tasks()
    assert len(services.calls) == 1


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S4")
async def test_process_end_before_activation_emits_new_error_on_restart():
    first, first_services = owner()
    first_projection = HealthProjection(first)
    first_projection.rebuild(manifest_active=False)
    await finish_tasks()
    second, second_services = owner()
    second_projection = HealthProjection(second)
    second_projection.rebuild(manifest_active=False)
    await finish_tasks()
    assert first_projection.runtime.last_occurrence.operation_id != (
        second_projection.runtime.last_occurrence.operation_id
    )
    assert len(first_services.calls) == len(second_services.calls) == 1


@pytest.mark.asyncio
async def test_invalid_occurrence_produces_one_diagnostic_and_no_pair(caplog):
    notifications, services = owner()
    invalid = object.__new__(RuntimeHealthOccurrence)
    object.__setattr__(invalid, "operation_id", "a" * 64)
    object.__setattr__(invalid, "transition_sequence", 1)
    object.__setattr__(invalid, "phase", "invalid")
    object.__setattr__(invalid, "causes", ("no_active_manifest",))
    object.__setattr__(invalid, "detected_at", NOW)
    notifications.on_runtime_health(invalid)
    await finish_tasks()
    assert services.calls == []
    assert caplog.text.count("invalid system.health occurrence") == 1
    assert notifications.diagnostics["system.health.invalid"] == 1


def _admission_port(
    instant=EvidenceInstant("2026-12-01T10:00:02.000000+00:00"),
    kind="system.health",
    producer="layer6.system_health",
):
    stream = EventBufferStream(kind, Location("casa"))
    composition = compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(EventProducerDeclaration(kind, Location("casa"), producer),),
        room_ids=frozenset(),
        zone_ids=frozenset(),
    )
    manifest = ComposedGenerationManifest(
        "g1",
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        NOW,
    )
    generation = prepare_state_producer_generation(manifest, composition, ())
    coordinator = StateAcceptanceCoordinator(
        lambda: generation, lambda _: None, last_cycle_when=NOW
    )
    cycle = coordinator.begin_cycle(instant, "origin")
    delivered = []
    port = EventCycleIngress(
        cycle=cycle,
        coordinator=coordinator,
        claims=EventClaimAdmission(composition, ProducerDiagnosticLedger()),
        buffer=EventOccurrenceBuffer({stream: Window(900)}),
        producer_id=producer,
        deliver=delivered.append,
    )
    return coordinator, cycle, port, delivered


@pytest.mark.spec("CA4-224/S8")
@pytest.mark.spec("CA4-224/S9")
def test_pending_pairs_keep_admission_order_and_raise_old_instant():
    notifications, _ = owner(active=True)
    notifications.attach_cycle(lambda: None)
    older = EvidenceInstant("2026-12-01T09:59:59.000000+00:00")
    later = EvidenceInstant("2026-12-01T10:00:02.000000+00:00")
    notifications.on_runtime_health(
        RuntimeHealthOccurrence("a" * 64, 1, "error_opened", ("no_active_manifest",), older)
    )
    notifications.on_runtime_health(
        RuntimeHealthOccurrence(
            "c" * 64,
            3,
            "error_opened",
            ("no_active_manifest",),
            EvidenceInstant("2026-12-01T10:00:03.000000+00:00"),
        )
    )
    notifications.on_runtime_health(
        RuntimeHealthOccurrence("b" * 64, 2, "restored", ("no_active_manifest",), later)
    )
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    assert [item.candidate.order for item in delivered] == [AppendOrder(1, 1), AppendOrder(1, 2)]
    assert [item.fact.when for item in delivered] == [
        EvidenceInstant("2026-12-01T10:00:00.000001+00:00"),
        later,
    ]
    assert notifications.diagnostics["system.health.facts_appended"] == 2


@pytest.mark.asyncio
async def test_memory_delivery_finishes_before_pair_admission_without_blocking_cycle():
    class PausingServices(Services):
        def __init__(self):
            super().__init__()
            self.started = asyncio.Event()
            self.release = asyncio.Event()

        async def async_call(self, domain, service, data, **kwargs):
            self.started.set()
            await self.release.wait()
            await super().async_call(domain, service, data, **kwargs)

    services = PausingServices()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass, None, None, load_notification_fallback_texts(), schedule=track_task
    )
    notifications.on_runtime_health(occurrence())
    requests = []
    notifications.attach_cycle(lambda: requests.append("cycle"))
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    assert delivered == []
    await services.started.wait()
    assert any(not task.done() for task in _TASKS)
    services.release.set()
    await finish_tasks()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    assert len(delivered) == 1
    assert delivered[0].notification.memory_delivered
    assert requests == ["cycle", "cycle"]


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S10")
@pytest.mark.parametrize("fact_case", ["valid", "missing", "corrupt"])
@pytest.mark.parametrize("recipient_active", [True, False])
async def test_restart_rebuilds_ready_record_and_delivers_same_tag(
    tmp_path, fact_case, recipient_active
):
    path = tmp_path / "health.sqlite"

    def prepare():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(
            lambda connection: connection.execute(
                """INSERT INTO notification_outbox_v1 VALUES
                   ('system.health', ?, 'ready', NULL, ?, ?, ?)""",
                ("a" * 64, "system.health:" + "a" * 64, NOW, NOW),
            ).close()
        )
        if fact_case != "missing":
            db.run(
                lambda connection: (
                    connection.execute(
                        "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
                        (
                            "run-1",
                            1,
                            1,
                            "event",
                            (
                                queued_fact_bytes(
                                    system_health_fact(occurrence()), AppendOrder(1, 1)
                                )
                                if fact_case == "valid"
                                else b"not-json"
                            ),
                        ),
                    ),
                    connection.execute(
                        "INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)",
                        ("run-1", 1, NOW),
                    ),
                    connection.execute(
                        "INSERT INTO cycle_event_operations_v1 VALUES (?, ?, ?, ?, ?)",
                        ("system.health", "a" * 64, b"audit", "run-1", 1),
                    ),
                )
            )
        db.close()

    await asyncio.to_thread(prepare)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=lambda: (
            (_recipient("admin", "notify.desktop"),) if recipient_active else ()
        ),
        templates=load_notification_templates(),
        schedule=track_task,
    )
    try:
        await notifications.rebuild_ready()
        assert len(services.calls) == int(fact_case == "valid")
        if fact_case == "valid":
            if recipient_active:
                assert services.calls[0][0:2] == ("notify", "desktop")
                assert services.calls[0][2]["data"]["tag"] == SYSTEM_HEALTH_TAG
            else:
                assert services.calls[0][2]["notification_id"] == SYSTEM_HEALTH_TAG
        else:
            assert notifications.diagnostics["system.health.missing_fact"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered" if fact_case == "valid" else "ready",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_restart_reports_unregistered_ready_kind_without_delivery(tmp_path, caplog):
    path = tmp_path / "unregistered.sqlite"

    def prepare():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(
            lambda connection: connection.execute(
                "INSERT INTO notification_outbox_v1 VALUES (?, ?, 'ready', NULL, ?, ?, ?)",
                ("test.unregistered", "a" * 64, "test.unregistered:" + "a" * 64, NOW, NOW),
            ).close()
        )
        db.close()

    await asyncio.to_thread(prepare)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: False,
        schedule=track_task,
    )
    try:
        await notifications.rebuild_ready()
        assert services.calls == []
        assert notifications.diagnostics["notification.unregistered_kind"] == 1
        assert "unregistered kind test.unregistered" in caplog.text
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S2")
async def test_committed_ready_pair_delivers_and_transitions(tmp_path):
    path = tmp_path / "committed.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        reads = []
        original_read = notifications._delivery._read_ready

        async def scoped_read(kind, operation_ids, include_delivered):
            reads.append((kind, operation_ids, include_delivered))
            return await original_read(kind, operation_ids, include_delivered)

        notifications._delivery._read_ready = scoped_read
        await notifications.after_batch_committed(cycle.cycle_id)
        assert reads == [
            ("system.health", ("a" * 64,), False),
            ("system.health", None, False),
        ]
        assert len(services.calls) == 1
        assert services.calls[0][2]["notification_id"] == SYSTEM_HEALTH_TAG
        assert notifications.diagnostics["system.health.records_delivered"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S2")
async def test_restored_waits_for_first_commit_when_manifest_precedes_cycle_attachment(tmp_path):
    path = tmp_path / "restored-before-cycle.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    requests = []
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
    )
    try:
        notifications.on_runtime_health(occurrence(phase="restored"))
        await finish_tasks()
        assert services.calls == []
        notifications.attach_cycle(lambda: requests.append("cycle"))
        assert requests == ["cycle"]
        coordinator, cycle, port, delivered = _admission_port()
        notifications.admit_pending(cycle, coordinator, lambda _owner: port)
        assert len(delivered) == 1
        assert services.calls == []

        def commit():
            db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
            db.run(prepare_cycle_batch_schema)
            db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
            db.close()

        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert len(services.calls) == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_causes_changed_is_retired_by_layer6_descriptor_without_delivery(tmp_path):
    path = tmp_path / "audit-only.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence(phase="causes_changed"))
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    assert delivered[0].notification.terminal_phase == "retired"

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert services.calls == []
        assert notifications.diagnostics["system.health.records_retired.audit_only"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "retired",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_fallback_stays_ready_until_thirty_minute_retry(tmp_path):
    path = tmp_path / "failed-fallback.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services(fail=True)
    timer = FakeTimer()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
        timer=timer,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        notifications.deliver_uncommitted()
        await finish_tasks()
        assert len(services.calls) == 1
        assert notifications.diagnostics["system.health.failed_fallbacks"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
        services.fail = False
        await timer.advance(1800)
        assert len(services.calls) == 2
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S5")
@pytest.mark.parametrize("notify", [False, True])
async def test_failed_batch_memory_delivery_is_not_repeated_after_retry(tmp_path, notify):
    path = tmp_path / "retry.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=lambda: (_recipient("admin", "notify.desktop"),) if notify else (),
        templates=load_notification_templates(),
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    notifications.deliver_uncommitted()
    await finish_tasks()
    assert len(services.calls) == 1
    assert services.calls[0][0] == ("notify" if notify else "persistent_notification")
    assert delivered[0].notification.memory_delivered

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert len(services.calls) == 1
        assert notifications.diagnostics["system.health.records_delivered"] == 1
        assert (
            notifications.diagnostics[
                "system.health.notify_deliveries" if notify else "system.health.fallback_deliveries"
            ]
            == 1
        )
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_memory_delivery_finishing_after_ready_commit_transitions_once(tmp_path):
    path = tmp_path / "ready-race.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = PausingServices()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    notifications.deliver_uncommitted()
    await services.started.wait()

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
        services.release.set()
        await finish_tasks()
        await notifications.after_batch_committed(cycle.cycle_id)
        assert len(services.calls) == 1
        assert notifications.diagnostics["system.health.records_delivered"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_ready_commit_finishing_while_memory_delivery_inflight_transitions_once(tmp_path):
    path = tmp_path / "ready-race-commit-first.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = PausingServices()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    notifications.deliver_uncommitted()
    await services.started.wait()

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
        await asyncio.wait_for(
            asyncio.create_task(notifications.after_batch_committed(cycle.cycle_id)),
            timeout=2,
        )
        services.release.set()
        await finish_tasks()
        assert len(services.calls) == 1
        assert notifications.diagnostics["system.health.records_delivered"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        services.release.set()
        await finish_tasks()
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-224/S3")
async def test_no_manifest_delivery_commits_with_first_ordered_pair_batch(tmp_path):
    active = [False]
    notifications, services = owner(active=lambda: active[0])
    notifications.on_runtime_health(occurrence())
    await finish_tasks()
    notifications.attach_cycle(lambda: None)
    active[0] = True
    restored_at = EvidenceInstant("2026-12-01T10:00:01.000000+00:00")
    notifications.on_runtime_health(
        RuntimeHealthOccurrence("b" * 64, 2, "restored", ("no_active_manifest",), restored_at)
    )
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    assert [item.candidate.order for item in delivered] == [AppendOrder(1, 1), AppendOrder(1, 2)]

    path = tmp_path / "first-cycle.sqlite"

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    await asyncio.to_thread(commit)
    with connect(path) as connection:
        assert connection.execute(
            "SELECT phase FROM notification_outbox_v1 ORDER BY operation_id"
        ).fetchall() == [("delivered",), ("ready",)]
        assert connection.execute(
            "SELECT ordinal FROM cycle_facts_v1 ORDER BY ordinal"
        ).fetchall() == [(1,), (2,)]
    assert len(services.calls) == 1


def _recipient(name, *services, administrator=True, person=None):
    return NotificationRecipient(
        name,
        person,
        tuple(NotificationEndpoint(service, False) for service in services),
        administrator,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("administrator", "has_endpoint", "has_audience", "expected"),
    [
        (True, True, True, "notify"),
        (False, True, True, "failed_fallback"),
        (True, False, True, "failed_fallback"),
        (True, True, False, "failed_fallback"),
    ],
)
async def test_delivery_recipient_eligibility_conditions(
    monkeypatch, administrator, has_endpoint, has_audience, expected
):
    from custom_components.heima.v3.adapters.ha import system_health_notifications as module
    from custom_components.heima.v3.runtime.system_health_notification import SYSTEM_HEALTH

    recipients = (
        _recipient(
            "admin", *("notify.desktop",) if has_endpoint else (), administrator=administrator
        ),
    )
    descriptor = replace(
        SYSTEM_HEALTH, audiences=frozenset({"administrators"}) if has_audience else frozenset()
    )
    monkeypatch.setattr(module, "NOTIFICATION_KINDS", {"system.health": descriptor})
    services = Services()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        None,
        None,
        load_notification_fallback_texts(),
        active_recipients=lambda: recipients,
        templates=load_notification_templates(),
    )

    async def unavailable(_tag, _address):
        return False

    monkeypatch.setattr(notifications, "_fallback", unavailable)
    result = await notifications._deliver(
        system_health_fact(occurrence()),
        SYSTEM_HEALTH_TAG,
        "/heima/system/health",
        frozenset(),
        False,
    )
    assert result.channel == expected


async def _committed_retry_owner(tmp_path, recipients, services=None, clock=None):
    path = tmp_path / "retry-delivery.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = services or Services()
    timer = FakeTimer()
    events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="en"),
        services=services,
        bus=SimpleNamespace(async_fire=lambda kind, data: events.append((kind, data))),
    )
    notifications = HASystemHealthNotifications(
        hass,
        host,
        clock or CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=recipients,
        templates=load_notification_templates(),
        schedule=track_task,
        timer=timer,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    await asyncio.to_thread(commit)
    await notifications.after_batch_committed(cycle.cycle_id)
    return notifications, services, timer, events, host, path


@pytest.mark.asyncio
@pytest.mark.spec("CA4-227/S5")
async def test_failed_endpoint_retries_at_core_delays_then_falls_back(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: (_recipient("admin", "notify.missing"),), services
    )
    try:
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "missing")
        ]
        for delay, prior_calls in ((30, 1), (120, 2), (600, 3)):
            await timer.advance(delay - 0.001)
            assert len(services.calls) == prior_calls
            await timer.advance(0.001)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "missing")
        ] * 4 + [("persistent_notification", "create")]
        assert timer.now == 750
        assert services.calls[-1][2]["notification_id"] == SYSTEM_HEALTH_TAG
        assert [event[1]["channel"] for event in events] == ["persistent_notification"]
        assert notifications.diagnostics["system.health.fallbacks_after_last_retry"] == 1
        assert notifications.diagnostics["system.health.retries_armed"] == 3
        assert notifications.diagnostics["system.health.retry_attempts"] == 3
        assert notifications.diagnostics["system.health.failed_deliveries"] == 3
        assert notifications._delivery._retries == {}
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_retry_calls_only_unreached_recipient(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path,
        lambda: (_recipient("a", "notify.desktop"), _recipient("b", "notify.missing")),
        services,
    )
    try:
        services.fail_services.clear()
        await timer.advance(30)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "desktop"),
            ("notify", "missing"),
            ("notify", "missing"),
        ]
        assert [event[1]["channel"] for event in events] == ["notify"]
        assert notifications._delivery._retries == {}
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_notification_close_cancels_pending_job(tmp_path):
    services = Services(fail=True)
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, tuple, services
    )
    try:
        assert any(not handle.cancelled for handle in timer.pending)
        callback = next(handle.callback for handle in timer.pending if not handle.cancelled)
        notifications.close()
        assert notifications._delivery._retries == {}
        assert all(handle.cancelled for handle in timer.pending)
        callback()
        await finish_tasks()
        await timer.advance(1800)
        assert len(services.calls) == 1
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_removed_recipient_is_not_called_and_empty_retry_uses_fallback(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    recipients = [_recipient("admin", "notify.missing")]
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: tuple(recipients), services
    )
    try:
        recipients.clear()
        await timer.advance(30)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "missing"),
            ("persistent_notification", "create"),
        ]
        assert [event[1]["channel"] for event in events] == ["persistent_notification"]
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_removed_unreached_recipient_is_skipped_when_another_remains(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    recipients = [_recipient("a", "notify.desktop"), _recipient("b", "notify.missing")]
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: tuple(recipients), services
    )
    try:
        recipients.pop()
        await timer.advance(30)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "desktop"),
            ("notify", "missing"),
        ]
        assert [event[1]["channel"] for event in events] == ["notify"]
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_fallback_retries_every_thirty_minutes_until_accepted(tmp_path):
    services = Services(fail=True)
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, tuple, services
    )
    try:
        assert len(services.calls) == 1
        await timer.advance(1800)
        assert len(services.calls) == 2
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
        services.fail = False
        await timer.advance(1800)
        assert len(services.calls) == 3
        assert notifications.diagnostics["system.health.fallback_retries"] == 2
        assert notifications.diagnostics["system.health.failed_fallbacks"] == 2
        assert [event[1]["channel"] for event in events] == ["persistent_notification"]
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_unrepresentable_retry_due_arms_no_job(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    maximum = EvidenceInstant("9999-12-31T23:59:59.999999+00:00")
    clock = SimpleNamespace(read_execution=lambda wall: ExecutionClockReading(wall, maximum))
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: (_recipient("admin", "notify.missing"),), services, clock
    )
    try:
        assert notifications.diagnostics["system.health.unrepresentable_dues"] == 1
        assert timer.pending == []
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_last_retry_fallback_retries_only_fallback(tmp_path):
    services = Services()
    services.fail_services.update(("missing", "create"))
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: (_recipient("admin", "notify.missing"),), services
    )
    try:
        await timer.advance(750)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "missing")
        ] * 4 + [("persistent_notification", "create")]
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
        services.fail_services.remove("create")
        await timer.advance(1800)
        assert [(domain, service) for domain, service, _ in services.calls][-2:] == [
            ("persistent_notification", "create"),
            ("persistent_notification", "create"),
        ]
        assert notifications.diagnostics["system.health.fallback_retries"] == 1
        assert [event[1]["channel"] for event in events] == ["persistent_notification"]
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_memory_delivery_waits_for_commit_then_retries(tmp_path):
    path = tmp_path / "memory-failed.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services(fail=True)
    timer = FakeTimer()
    hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=services)
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
        timer=timer,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    notifications.deliver_uncommitted()
    await finish_tasks()
    assert len(services.calls) == 1
    notifications.deliver_uncommitted()
    await finish_tasks()
    assert len(services.calls) == 1
    await timer.advance(1800)
    assert len(services.calls) == 1

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert len(services.calls) == 2
        services.fail = False
        await timer.advance(1800)
        assert len(services.calls) == 3
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        notifications.close()
        await host.aclose()


async def _commit_restored(notifications, path):
    restored_at = EvidenceInstant("2026-12-01T10:00:03.000000+00:00")
    notifications.on_runtime_health(
        RuntimeHealthOccurrence("b" * 64, 2, "restored", ("no_active_manifest",), restored_at)
    )
    coordinator, cycle, port, delivered = _admission_port(
        EvidenceInstant("2026-12-01T10:00:04.000000+00:00")
    )
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(CycleFactBatchWrite("run-2", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    await asyncio.to_thread(commit)
    await notifications.after_batch_committed(cycle.cycle_id)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-228/S1")
@pytest.mark.spec("CA4-228/S4")
@pytest.mark.spec("CA4-228/S7")
async def test_restored_retires_earlier_retry_and_raced_callback_calls_nothing(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    recipients = [_recipient("admin", "notify.missing")]
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: tuple(recipients), services
    )
    try:
        await timer.advance(30)
        pending = next(handle for handle in timer.pending if not handle.cancelled)
        callback = pending.callback
        recipients.clear()
        await _commit_restored(notifications, path)
        assert pending.cancelled
        assert ("system.health", "a" * 64) not in notifications._delivery._retries
        callback()
        await finish_tasks()
        await timer.advance(30)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "missing"),
            ("notify", "missing"),
            ("persistent_notification", "create"),
        ]
        assert [event[1]["phase"] for event in events] == ["restored"]
        assert (
            notifications.diagnostics["system.health.records_retired.superseded_by_later_phase"]
            == 1
        )
        with connect(path) as connection:
            assert connection.execute(
                "SELECT phase FROM notification_outbox_v1 WHERE operation_id = ?", ("a" * 64,)
            ).fetchone() == ("retired",)
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_handed_retry_is_rejected_before_retirement_read_finishes(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    recipients = [_recipient("admin", "notify.missing")]
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: tuple(recipients), services
    )
    callback = next(handle.callback for handle in timer.pending if not handle.cancelled)
    original_read = notifications._delivery._read_ready
    started = asyncio.Event()
    release = asyncio.Event()
    reads = 0

    async def paused_read(kind, operation_ids, include_delivered):
        nonlocal reads
        reads += 1
        if reads == 2:
            started.set()
            await release.wait()
        return await original_read(kind, operation_ids, include_delivered)

    notifications._delivery._read_ready = paused_read
    recipients.clear()
    task = asyncio.create_task(_commit_restored(notifications, path))
    try:
        await asyncio.wait_for(started.wait(), 1)
        assert ("system.health", "a" * 64) not in notifications._delivery._retries
        callback()
        await finish_tasks()
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "missing"),
            ("persistent_notification", "create"),
        ]
    finally:
        release.set()
        await task
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-228/S5")
async def test_restart_delivers_ready_phases_in_audit_order(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: (_recipient("admin", "notify.missing"),), services
    )
    await _commit_restored(notifications, path)
    notifications.close()
    await host.aclose()

    class FirstCallFails(Services):
        async def async_call(self, domain, service, data, **kwargs):
            if not self.calls:
                self.fail = True
            else:
                self.fail = False
            await super().async_call(domain, service, data, **kwargs)

    restarted_host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    restarted_services = FirstCallFails()
    restarted_timer = FakeTimer()
    restarted_events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="en"),
        services=restarted_services,
        bus=SimpleNamespace(async_fire=lambda kind, data: restarted_events.append((kind, data))),
    )
    restarted = HASystemHealthNotifications(
        hass,
        restarted_host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=lambda: (_recipient("admin", "notify.desktop"),),
        templates=load_notification_templates(),
        schedule=track_task,
        timer=restarted_timer,
    )
    try:
        await restarted.rebuild_ready()
        assert len(restarted_services.calls) == 2
        assert [event[1]["phase"] for event in restarted_events] == ["restored"]
        await restarted_timer.advance(30)
        assert len(restarted_services.calls) == 2
        with connect(path) as connection:
            assert connection.execute(
                "SELECT operation_id, phase FROM notification_outbox_v1 ORDER BY operation_id"
            ).fetchall() == [("a" * 64, "retired"), ("b" * 64, "delivered")]
    finally:
        restarted.close()
        await restarted_host.aclose()

    # A failed retirement can leave the older row ready beside a delivered later phase.
    with connect(path) as connection:
        connection.execute(
            "UPDATE notification_outbox_v1 SET phase = 'ready' WHERE operation_id = ?",
            ("a" * 64,),
        )
    final_host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    final_services = Services()
    final_hass = SimpleNamespace(config=SimpleNamespace(language="en"), services=final_services)
    final_owner = HASystemHealthNotifications(
        final_hass,
        final_host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=lambda: (_recipient("admin", "notify.desktop"),),
        templates=load_notification_templates(),
        schedule=track_task,
        timer=FakeTimer(),
    )
    try:
        await final_owner.rebuild_ready()
        assert final_services.calls == []
        with connect(path) as connection:
            assert connection.execute(
                "SELECT phase FROM notification_outbox_v1 WHERE operation_id = ?", ("a" * 64,)
            ).fetchone() == ("retired",)
    finally:
        final_owner.close()
        await final_host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-228/S8")
async def test_memory_restored_cancels_retry_even_when_retirement_write_fails(tmp_path):
    services = Services()
    services.fail_services.add("missing")
    recipients = [_recipient("admin", "notify.missing")]
    notifications, services, timer, events, host, path = await _committed_retry_owner(
        tmp_path, lambda: tuple(recipients), services
    )
    original_transition = notifications._delivery._transition

    async def fail_retirement(kind, operation_id, phase, when):
        if phase == "retired":
            raise RuntimeError("write failed")
        return await original_transition(kind, operation_id, phase, when)

    notifications._delivery._transition = fail_retirement
    try:
        recipients.clear()
        restored_at = EvidenceInstant("2026-12-01T10:00:03.000000+00:00")
        notifications.on_runtime_health(
            RuntimeHealthOccurrence("b" * 64, 2, "restored", ("no_active_manifest",), restored_at)
        )
        coordinator, cycle, port, delivered = _admission_port(
            EvidenceInstant("2026-12-01T10:00:04.000000+00:00")
        )
        notifications.admit_pending(cycle, coordinator, lambda _owner: port)
        notifications.deliver_uncommitted()
        await finish_tasks()
        await timer.advance(30)
        assert len(services.calls) == 2
        assert [event[1]["phase"] for event in events] == ["restored"]
        assert notifications.diagnostics["system.health.failed_retirements"] == 1
        assert ("system.health", "a" * 64) not in notifications._delivery._retries
        with connect(path) as connection:
            assert connection.execute(
                "SELECT phase FROM notification_outbox_v1 WHERE operation_id = ?", ("a" * 64,)
            ).fetchone() == ("ready",)
    finally:
        notifications.close()
        await host.aclose()


@pytest.mark.asyncio
async def test_rebuild_retires_every_earlier_ready_phase_of_delivered_item():
    first = ReadyNotification(
        "system.health", "a" * 64, system_health_fact(occurrence()), (NOW, 1, 1)
    )
    second = ReadyNotification(
        "system.health",
        "b" * 64,
        system_health_fact(occurrence("b" * 64, "error_opened", 2)),
        (NOW, 1, 2),
    )
    later = ReadyNotification(
        "system.health",
        "c" * 64,
        system_health_fact(occurrence("c" * 64, "restored", 3)),
        (NOW, 1, 3),
        "delivered",
    )
    retired = []
    delivered = []

    async def transition(kind, operation_id, phase, when):
        retired.append((kind, operation_id, phase))
        return True

    async def deliver(fact, tag, address, reached, fallback_only):
        delivered.append(fact)
        return DeliveryAttempt("notify", reached)

    delivery = NotificationDelivery(
        manifest_active=lambda: True,
        deliver=deliver,
        read_ready=lambda _kind, _ids, _delivered: asyncio.sleep(0, result=(first, second, later)),
        read_phases=lambda _kind, _ids: asyncio.sleep(0, result={}),
        transition=transition,
        current_instant=lambda: NOW,
        schedule=track_task,
    )
    await delivery.rebuild_ready()
    assert retired == [
        ("system.health", "a" * 64, "retired"),
        ("system.health", "b" * 64, "retired"),
    ]
    assert delivered == []
    assert delivery.diagnostics["system.health.records_retired.superseded_by_later_phase"] == 2


@pytest.mark.asyncio
async def test_batch_without_pair_skips_outbox_reads():
    reads = []

    async def read_ready(kind, operation_ids, include_delivered):
        reads.append("ready")
        return ()

    async def read_phases(kind, operation_ids):
        reads.append("phases")
        return {}

    delivery = NotificationDelivery(
        manifest_active=lambda: True,
        deliver=lambda *args: asyncio.sleep(0, result=DeliveryAttempt("notify", frozenset())),
        read_ready=read_ready,
        read_phases=read_phases,
        transition=lambda *args: asyncio.sleep(0, result=True),
        current_instant=lambda: NOW,
        schedule=track_task,
    )
    await delivery.after_batch_committed(1)
    assert reads == []


@pytest.mark.asyncio
async def test_retirement_reads_only_ready_records_of_delivered_kind():
    reads = []

    async def read_ready(kind, operation_ids, include_delivered):
        reads.append((kind, operation_ids, include_delivered))
        return ()

    delivery = NotificationDelivery(
        manifest_active=lambda: True,
        deliver=lambda *args: asyncio.sleep(0, result=DeliveryAttempt("notify", frozenset())),
        read_ready=read_ready,
        read_phases=lambda *args: asyncio.sleep(0, result={}),
        transition=lambda *args: asyncio.sleep(0, result=True),
        current_instant=lambda: NOW,
        schedule=track_task,
    )
    await delivery._retire_earlier("system.health", "a" * 64, (NOW, 1, 1))
    assert reads == [("system.health", None, False)]


@pytest.mark.asyncio
@pytest.mark.parametrize("transition_fails", [False, True])
async def test_retirement_removes_existing_retry_state_even_when_write_fails(transition_fails):
    record = ReadyNotification(
        "system.health", "a" * 64, system_health_fact(occurrence()), (NOW, 1, 1)
    )

    async def transition(*args):
        if transition_fails:
            raise RuntimeError("write failed")
        return True

    delivery = NotificationDelivery(
        manifest_active=lambda: True,
        deliver=lambda *args: asyncio.sleep(0, result=DeliveryAttempt(None, frozenset())),
        read_ready=lambda *args: asyncio.sleep(0, result=()),
        read_phases=lambda *args: asyncio.sleep(0, result={}),
        transition=transition,
        current_instant=lambda: NOW,
        schedule=track_task,
    )
    await delivery._deliver_record(record)
    state = delivery._retries[("system.health", "a" * 64)]
    await delivery._retire_record(record)
    assert state.ready is False
    assert delivery._retries == {}
    assert delivery.diagnostics.get("system.health.failed_retirements", 0) == int(transition_fails)


@pytest.mark.asyncio
async def test_delivered_middle_phase_retires_only_earlier_ready_phase():
    earlier = ReadyNotification(
        "system.health", "a" * 64, system_health_fact(occurrence()), (NOW, 1, 1)
    )
    later = ReadyNotification(
        "system.health",
        "c" * 64,
        system_health_fact(occurrence("c" * 64, "restored", 3)),
        (NOW, 1, 3),
    )
    transitions = []

    async def transition(kind, operation_id, phase, when):
        transitions.append((operation_id, phase))
        return True

    delivery = NotificationDelivery(
        manifest_active=lambda: True,
        deliver=lambda *args: asyncio.sleep(0, result=DeliveryAttempt("notify", frozenset())),
        read_ready=lambda _kind, _ids, _delivered: asyncio.sleep(0, result=(earlier, later)),
        read_phases=lambda _kind, _ids: asyncio.sleep(0, result={}),
        transition=transition,
        current_instant=lambda: NOW,
        schedule=track_task,
    )
    await delivery._accept_delivery("system.health", "b" * 64, None, (NOW, 1, 2), "notify")
    assert transitions == [("b" * 64, "delivered"), ("a" * 64, "retired")]


@pytest.mark.asyncio
@pytest.mark.spec("CA4-227/S7")
async def test_administrator_notify_delivery_uses_each_endpoint_and_closed_event(tmp_path):
    path = tmp_path / "administrators.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="en"),
        services=services,
        bus=SimpleNamespace(async_fire=lambda kind, data: events.append((kind, data))),
    )
    recipients = (
        _recipient(
            "admin", "notify.mobile_app_phone", "notify.desktop", person="invalidated-person"
        ),
        _recipient("resident", "notify.resident", administrator=False),
    )
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=lambda: recipients,
        templates=load_notification_templates(),
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert [(domain, service) for domain, service, _ in services.calls] == [
            ("notify", "mobile_app_phone"),
            ("notify", "desktop"),
        ]
        mobile, desktop = (call[2] for call in services.calls)
        assert mobile["title"] == desktop["title"] == "Heima needs attention"
        assert (
            mobile["message"]
            == desktop["message"]
            == "System health issue: No active configuration."
        )
        assert mobile["data"] == {
            "tag": SYSTEM_HEALTH_TAG,
            "url": "/heima/system/health",
            "clickAction": "/heima/system/health",
        }
        assert desktop["data"] == {"tag": SYSTEM_HEALTH_TAG, "url": "/heima/system/health"}
        assert events == [
            (
                "heima_notification",
                {
                    "notification_kind": "system.health",
                    "family": "attention",
                    "audiences": ["administrators"],
                    "phase": "error_opened",
                    "operation_id": "a" * 64,
                    "channel": "notify",
                },
            )
        ]
        assert notifications.diagnostics["system.health.notify_deliveries"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "delivered",
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-227/S5")
@pytest.mark.parametrize("failed_first", [False, True])
async def test_unreached_administrator_keeps_ready_record_without_event(tmp_path, failed_first):
    path = tmp_path / "failed-admin.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    services.fail_services.add("missing")
    events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="it"),
        services=services,
        bus=SimpleNamespace(async_fire=lambda kind, data: events.append((kind, data))),
    )
    recipients = (_recipient("a", "notify.desktop"), _recipient("b", "notify.missing"))
    if failed_first:
        recipients = tuple(reversed(recipients))
    notifications = HASystemHealthNotifications(
        hass,
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        active_recipients=lambda: recipients,
        templates=load_notification_templates(),
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_runtime_health(occurrence())
    coordinator, cycle, port, delivered = _admission_port()
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert len(services.calls) == 2
        assert all(call[2]["title"] == "Heima richiede attenzione" for call in services.calls)
        assert all("Nessuna configurazione attiva" in call[2]["message"] for call in services.calls)
        assert events == []
        assert notifications.diagnostics["system.health.failed_deliveries"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "ready",
            )
    finally:
        await host.aclose()


@pytest.mark.parametrize("locale", ["en", "it"])
@pytest.mark.parametrize("phase", ["error_opened", "restored"])
def test_system_health_templates_are_complete_and_bounded(locale, phase):
    from itertools import combinations

    templates = load_notification_templates()
    causes = (
        "no_active_manifest",
        "persistence_write_failing",
        "stored_composition_restage_mismatch",
    )
    for count in range(1, 4):
        for subset in combinations(causes, count):
            item = RuntimeHealthOccurrence("a" * 64, 1, phase, subset, NOW)
            title, message = render_system_health(system_health_fact(item), locale, templates)
            assert len(title.encode("utf-8")) <= 120
            assert len(message.encode("utf-8")) <= 600
    for cause in causes:
        assert "notification.system.health.cause." + cause in templates[locale]
    for field in ("title", "message"):
        assert f"notification.system.health.v1.{phase}.{field}" in templates[locale]


def test_missing_italian_template_key_uses_english():
    templates = {locale: dict(values) for locale, values in load_notification_templates().items()}
    del templates["it"]["notification.system.health.v1.restored.title"]
    title, _ = render_system_health(
        system_health_fact(occurrence(phase="restored")), "it", templates
    )
    assert title == templates["en"]["notification.system.health.v1.restored.title"]


def test_missing_locale_and_multiple_causes_keep_english_context_order():
    templates = load_notification_templates()
    item = RuntimeHealthOccurrence(
        "a" * 64,
        1,
        "error_opened",
        ("no_active_manifest", "persistence_write_failing"),
        NOW,
    )
    assert render_system_health(system_health_fact(item), "fr", templates) == (
        "Heima needs attention",
        "System health issue: No active configuration, Storage write failure.",
    )


@pytest.mark.asyncio
async def test_delivery_callback_exception_keeps_record_ready_with_diagnostic():
    transitions = []

    async def fail_delivery(_fact, _tag, _address):
        raise RuntimeError("delivery unavailable")

    async def transition(*args):
        transitions.append(args)
        return True

    async def read_ready(_kind, _ids, _delivered):
        return ()

    async def read_phases(_kind, _operation_ids):
        return {}

    delivery = NotificationDelivery(
        manifest_active=lambda: True,
        deliver=fail_delivery,
        read_ready=read_ready,
        read_phases=read_phases,
        transition=transition,
        current_instant=lambda: NOW,
        schedule=track_task,
    )
    await delivery._deliver_fact(system_health_fact(occurrence()), "system.health", "a" * 64, None)
    assert transitions == []
    assert delivery.diagnostics["system.health.failed_deliveries"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "recipients",
    [(), (_recipient("resident", "notify.resident", administrator=False),), (_recipient("admin"),)],
)
async def test_empty_administrator_audience_uses_fallback_and_emits_event(recipients):
    services = Services()
    events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="en"),
        services=services,
        bus=SimpleNamespace(async_fire=lambda kind, data: events.append((kind, data))),
    )
    notifications = HASystemHealthNotifications(
        hass,
        None,
        None,
        load_notification_fallback_texts(),
        active_recipients=lambda: recipients,
    )
    result = await notifications._deliver(
        system_health_fact(occurrence()),
        SYSTEM_HEALTH_TAG,
        "/heima/system/health",
        frozenset(),
        False,
    )
    assert result.channel == "persistent_notification"
    assert len(services.calls) == 1
    assert services.calls[0][2]["notification_id"] == SYSTEM_HEALTH_TAG
    assert events[0][1]["channel"] == "persistent_notification"
    assert len(events) == 1


@pytest.mark.asyncio
async def test_one_accepted_endpoint_reaches_recipient_after_another_fails():
    services = Services()
    services.fail_services.add("missing")
    events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="en"),
        services=services,
        bus=SimpleNamespace(async_fire=lambda kind, data: events.append((kind, data))),
    )
    notifications = HASystemHealthNotifications(
        hass,
        None,
        None,
        load_notification_fallback_texts(),
        active_recipients=lambda: (_recipient("admin", "notify.missing", "notify.desktop"),),
        templates=load_notification_templates(),
    )
    result = await notifications._deliver(
        system_health_fact(occurrence()),
        SYSTEM_HEALTH_TAG,
        "/heima/system/health",
        frozenset(),
        False,
    )
    assert result.channel == "notify"
    assert [(domain, service) for domain, service, _ in services.calls] == [
        ("notify", "missing"),
        ("notify", "desktop"),
    ]
    assert len(events) == 1
    assert events[0][1]["channel"] == "notify"


@pytest.mark.spec("CA4-254/S13")
@pytest.mark.asyncio
async def test_reconciliation_fact_and_exact_retry_deliver_each_administrator_once(monkeypatch):
    from hashlib import sha256

    from custom_components.heima.v3.adapters.ha import room_effective_names as module

    generation = "composed-s13"
    operation_id = sha256(
        ("configuration.reconciled.operation.v1:" + generation).encode()
    ).hexdigest()
    event = ConfigurationReconciliationOccurrence(
        operation_id,
        generation,
        (ReconciliationChangeCount("actuator", "added", "cucina", 2),),
        NOW,
    )
    fact = CONFIGURATION_RECONCILED.core_adapter(event, None)
    assert fact.fact_type == "configuration.reconciled"
    assert fact.where == Location("casa") and fact.when == NOW
    assert fact.how.source.source_id == "layer6.configuration_reconciliation"
    assert fact.value.context["changes"] == (
        '[{"change":"added","count":2,"object_kind":"actuator","room_id":"cucina"}]'
    )
    services = Services()
    events = []
    hass = SimpleNamespace(
        config=SimpleNamespace(language="en"),
        services=services,
        bus=SimpleNamespace(async_fire=lambda kind, data: events.append((kind, data))),
    )
    monkeypatch.setattr(
        module,
        "import_module",
        lambda _name: SimpleNamespace(
            async_get=lambda _hass: SimpleNamespace(async_get_area=lambda _id: None)
        ),
    )
    notifications = HASystemHealthNotifications(
        hass,
        None,
        None,
        load_notification_fallback_texts(),
        manifest_active=lambda: False,
        schedule=track_task,
        active_recipients=lambda: (
            _recipient("admin-a", "notify.a"),
            _recipient("admin-b", "notify.b"),
            _recipient("resident", "notify.c", administrator=False),
        ),
        templates=load_notification_templates(),
    )
    record = notifications.on_configuration_reconciliation(event)
    assert notifications.on_configuration_reconciliation(event) is record
    await finish_tasks()
    assert [call[1] for call in services.calls] == ["a", "b"]
    assert all(
        call[2]["data"]["url"] == "/heima/system/history/composed-s13" for call in services.calls
    )
    assert events[0][1]["family"] == "governance"
    assert events[0][1]["phase"] == "committed"
    assert notifications.diagnostics["configuration.reconciled.deliveries_from_memory"] == 1


@pytest.mark.spec("CA4-254/S22")
@pytest.mark.asyncio
async def test_reconciliation_release_only_appends_fact_and_retires_without_delivery(tmp_path):
    from hashlib import sha256

    generation = "composed-release"
    event = ConfigurationReconciliationOccurrence(
        sha256(("configuration.reconciled.operation.v1:" + generation).encode()).hexdigest(),
        generation,
        (ReconciliationChangeCount("room", "released", "living", 1),),
        NOW,
    )
    path = tmp_path / "release-only.sqlite"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    services = Services()
    notifications = HASystemHealthNotifications(
        SimpleNamespace(config=SimpleNamespace(language="en"), services=services),
        host,
        CycleClock(None),
        load_notification_fallback_texts(),
        manifest_active=lambda: True,
        schedule=track_task,
    )
    notifications.attach_cycle(lambda: None)
    notifications.on_configuration_reconciliation(event)
    coordinator, cycle, port, delivered = _admission_port(
        kind="configuration.reconciled", producer="layer6.configuration_reconciliation"
    )
    notifications.admit_pending(cycle, coordinator, lambda _owner: port)
    assert len(delivered) == 1
    assert delivered[0].notification.terminal_phase == "retired"
    assert delivered[0].fact.value.context["phase"] == "holds_released"

    def commit():
        db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        db.run(prepare_cycle_batch_schema)
        db.run(CycleFactBatchWrite("run-1", CycleCommitMarker(1, cycle.when), tuple(delivered)))
        db.close()

    try:
        await asyncio.to_thread(commit)
        await notifications.after_batch_committed(cycle.cycle_id)
        assert services.calls == []
        assert notifications.diagnostics["configuration.reconciled.records_retired.audit_only"] == 1
        with connect(path) as connection:
            assert connection.execute("SELECT phase FROM notification_outbox_v1").fetchone() == (
                "retired",
            )
    finally:
        await host.aclose()
