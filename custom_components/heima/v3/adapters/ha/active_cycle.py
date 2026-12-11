"""Run staged Sensor and Actuator reads in one HA cycle and durable batch."""

import asyncio
import logging
from collections.abc import Callable, Mapping
from importlib import import_module
from time import monotonic
from types import MappingProxyType
from typing import Any, cast

from ...contracts.fact_sources import FactSource, UserActor
from ...contracts.fact_state import FactIdentityKey, state_identity_key
from ...contracts.house_facts import HouseFact
from ...contracts.instants import EvidenceInstant
from ...contracts.runtime_health import DegradationCode
from ...contracts.timing import AtJob, CronEntry
from ...runtime.active_cycle_configuration import (
    build_active_cycle_configuration,
    terminal_loss_binding,
)
from ...runtime.active_cycle_execution import (
    ActiveCycleExecutionOwner,
    ActiveCycleReadBindings,
    PendingTerminal,
    _CycleContext,
    _IntakePhaseResult,
)
from ...runtime.actuator_channel_state_claims import (
    actuator_channel_state_claim,
)
from ...runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from ...runtime.actuator_observation_cycle_owner import ActuatorObservationCycleOwner
from ...runtime.actuator_observation_edge import (
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
    VerifiedObservationOrigin,
)
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.clock import ClockComparison
from ...runtime.cycle_runner import CycleLease
from ...runtime.divergence_hold import ChannelKey, LiveHoldSnapshot
from ...runtime.event_claim_admission import ProducerDiagnostic
from ...runtime.fact_retry_queue import FactRetryQueue
from ...runtime.fusion_cutover import apply_fusion_stability_cutover
from ...runtime.fusion_stability import FusionDeadline
from ...runtime.health_projection import HealthProjection
from ...runtime.interval_recurrences import IntervalRecurrences
from ...runtime.layer5_invalidations import layer5_invalidations
from ...runtime.manual_origin_classifier import Power, classify_manual_origin
from ...runtime.persistence_health import DurableWriteOutcome
from ...runtime.producer_staging import StaticStateClaim
from ...runtime.queue_loss import GlobalQueueLoss
from ...runtime.read_binding_inventory import (
    StagedReadBindingInventory,
    StagedSensorRead,
)
from ...runtime.registry_impact import Layer2CutoverPlan, plan_layer2_cutover
from ...runtime.resource_health import RuntimeResourceHealthOwner
from ...runtime.retention_maintenance_owner import (
    RetentionMaintenanceOwner,
    retention_transaction,
)
from ...runtime.retry_queue_policy import RetryQueueBudget
from ...runtime.routine_apply import (
    RoutineApplyStep,
)
from ...runtime.state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateCycleContext,
)
from ...runtime.timing import AtJobScheduler
from ...runtime.timing_clock import TimingClock
from ...storage.active_cycle_queue_owner import ActiveCycleQueueOwner
from ...storage.clock_gap_owner import ClockGapDiagnostic
from ...storage.clock_gaps import ClockGapDurability
from ...storage.continuity_watermark_owner import ContinuityWatermarkOwner
from .actuator_reader import (
    CoreObservedFacet,
    HAActuatorChannelReader,
    HAActuatorState,
    extract_light_state_v1,
)
from .clock_recurrence import HAClockGapRecurrence, ProducerAccountingState
from .clock_source import SystemClockSource
from .control_context_ingress import HAControlContextIngress
from .cycle_resource_timing import HACycleResourceTiming
from .light_apply_service import HALightApplyService
from .monotonic_timer import AsyncioMonotonicTimer
from .resource_probe import HAResourceHealthRefresh
from .sensor_admission import HASensorAdmission
from .sensor_reader import HASensorReader
from .startup import HAStartupRuntime
from .system_health_notifications import HASystemHealthNotifications

_LOGGER = logging.getLogger(__name__)
# L0 §9: continuity-metadata write kinds; the facts kind counts only with pending loss markers.
_CONTINUITY_METADATA_KINDS = frozenset(
    {
        "process_interruption",
        "clock_boundary",
        "global_opening",
        "global_closure",
        "continuity_watermark",
    }
)


class HAActiveCycle(ActiveCycleExecutionOwner):
    """Serialized, fail-closed HA cycle owner.

    The startup interruption remains open until the complete continuity owner
    introduced by I2d can acknowledge it. A failed batch blocks later cycles,
    preserving its queued facts and preventing a false loss-free claim.
    """

    @property
    def retry_queue(self) -> FactRetryQueue:
        return self._queue

    @property
    def retry_queue_budget(self) -> RetryQueueBudget:
        return self._retry_queue_budget

    @property
    def divergence_holds(self) -> tuple[LiveHoldSnapshot, ...]:
        return self._holds.live_holds

    @property
    def producer_diagnostics(self) -> tuple[ProducerDiagnostic, ...]:
        return tuple(self._event_diagnostics.snapshot().values())

    @property
    def hold_audit_failures(self) -> Mapping[ChannelKey, str]:
        return MappingProxyType(dict(self._hold_audit_failures))

    @property
    def hold_audit_discards(self) -> Mapping[ChannelKey, str]:
        return MappingProxyType(dict(self._hold_audit_discards))

    @property
    def clock_gaps(self) -> tuple[ClockGapDurability, ...]:
        return self._gaps.durabilities

    @property
    def clock_gap_diagnostics(self) -> tuple[ClockGapDiagnostic, ...]:
        return self._gaps.diagnostics

    @property
    def last_clock_comparison(self) -> ClockComparison | None:
        return self._last_clock_comparison

    @property
    def pending_jobs(self) -> tuple[AtJob, ...]:
        return self._scheduler.pending_jobs

    @property
    def cron_entries(self) -> tuple[CronEntry, ...]:
        return self._clock_recurrence.entries

    @property
    def last_cycle_instant(self) -> EvidenceInstant | None:
        return self._runtime.cycle_clock.previous_instant

    @property
    def execution_instant(self) -> EvidenceInstant:
        return self._clock.read_execution().cycle_instant

    @property
    def epoch_id(self) -> str:
        return self._epoch_id

    @property
    def baseline_epoch_id(self) -> str | None:
        return self._baseline_epoch_id

    @property
    def baseline_loss(self) -> GlobalQueueLoss | None:
        return self._baseline_loss

    @property
    def recovery_key_counts(self) -> tuple[int, int]:
        if self._baseline_loss is None:
            return (0, 0)
        return (
            sum(key not in self._seeded_keys for key in self._baseline_keys),
            sum(key in self._seeded_keys for key in self._baseline_keys),
        )

    @property
    def unseeded_baseline_keys(self) -> frozenset[FactIdentityKey]:
        if self._baseline_loss is None:
            return frozenset()
        return frozenset(key for key in self._baseline_keys if key not in self._seeded_keys)

    def __init__(
        self,
        hass: Any,
        runtime: HAStartupRuntime,
        preview: ChangeSetPreview,
        *,
        control: HAControlContextIngress,
        notifications: HASystemHealthNotifications | None = None,
        resource_health: RuntimeResourceHealthOwner | None = None,
        resource_refresh: HAResourceHealthRefresh | None = None,
        initial_resource_budget: RetryQueueBudget | None = None,
    ) -> None:
        # The process-scoped ingress outlives this active-cycle owner.
        self._hass = hass
        self._control = control
        self._health_notifications = notifications
        self._resource_timing = (
            HACycleResourceTiming(resource_health) if resource_health is not None else None
        )
        self._timed_cycle_id: int | None = None
        self._notification_pairs = notifications
        self._actuator_entities = {
            actuator.actuator_id: actuator.entity_id
            for actuator in preview.registry.actuators.actuators
        }
        control.configure_entities(frozenset(self._actuator_entities.values()), self.request_cycle)
        self._runtime = runtime
        self._authority_source = runtime
        self._writer_host = runtime.writer_host
        self._close_interruption = runtime.close_interruption
        self._preview = preview
        self._active_generation = preview
        self._pending_force_fusions: frozenset[str] = frozenset()
        self._pending_force_channels: frozenset[FactIdentityKey] = frozenset()
        self._pending_initial_unavailable_presence = True
        self._pending_initial_unavailable_casa = True
        active_keys = frozenset(
            state_identity_key(claim.fact_type, claim.where)
            for claim in preview.producers.composition.state_claims
        )
        self._pending_terminals = tuple(
            PendingTerminal(header.key, header.source, terminal_loss_binding(header.key))
            for header in runtime.latest_state_headers
            if header.available and header.key not in active_keys
        )
        self._pending_composition: (
            tuple[ChangeSetPreview, Layer2CutoverPlan, Callable[[], None] | None] | None
        ) = None
        config = build_active_cycle_configuration(preview)
        self._initialize_cycle_state(
            config,
            runtime.open_global_epoch,
            runtime.latest_global_epoch,
            runtime.current_baseline_identity_keys,
        )
        if initial_resource_budget is not None:
            self.publish_resource_budget(initial_resource_budget)
        if control.failure is not None:
            apply_step_id, when = control.failure
            super()._record_manual_ingress_failure(apply_step_id, when)
        # A composition swap retains the process interruption closure.
        self._interruption_closed = runtime.process_interruption_closed
        self._light_service = (
            HALightApplyService(hass.services, control) if hasattr(hass, "services") else None
        )
        self._write_lock = asyncio.Lock()
        self._scheduler = AtJobScheduler(AsyncioMonotonicTimer(hass.loop))
        self._last_clock_comparison: ClockComparison | None = None
        self._clock = TimingClock(
            runtime.cycle_clock,
            SystemClockSource(),
            self._scheduler,
            self._observe_clock,
            lambda fault: _LOGGER.error("Heima V3 clock rearm failed: %s", fault),
            self._gaps.record_rearm,
        )
        self._clock_recurrence = HAClockGapRecurrence(
            IntervalRecurrences(
                self._scheduler,
                self._clock.read_execution,
                lambda fault: _LOGGER.error("Heima V3 recurrence failed: %s", fault),
            ),
            self._clock,
            self._gaps,
            runtime.writer_host,
            ContinuityWatermarkOwner(self._accounting, runtime.writer_host),
            self._read_producer_accounting,
            lambda fault: _LOGGER.error("Heima V3 continuity clock failed: %s", fault),
            write_lock=self._write_lock,
            on_tick=resource_refresh.on_tick if resource_refresh is not None else None,
        )
        self._initialize_cycle_execution(
            config, runtime.durable_clock_floor, runtime.durable_cycle_id_floor
        )
        self._retention_maintenance = RetentionMaintenanceOwner(
            self._scheduler,
            self._clock.read_execution,
            self._request_writer,
            lambda: self._baseline_keys,
            lambda: runtime.interruption_id,
            self._settle_discarded_baseline_epochs,
        )
        self._retention_unsubscribe = self._writer_host.listen_outcome(self._on_writer_outcome)
        self._maintenance_retry_failed = False
        self._maintenance_suspended = False
        self._reader = HASensorReader(hass.states)
        self._task: asyncio.Task[None] | None = None
        self._started_unsubscribe: Callable[[], None] | None = None
        self._writer_task: asyncio.Task[None] | None = None
        self._writer_requested = False
        self._unsubscribe: Callable[[], None] | None = None
        self._authority_unsubscribe = (
            runtime.listen_reaction_authority(self.request_cycle) if self._routine_plans else None
        )
        self._retry_timer: asyncio.TimerHandle | None = None

    def _read_active(self):
        return self._active_generation.producers

    def _current_inventory(self) -> StagedReadBindingInventory:
        if self._active_generation is not self._preview:
            raise RuntimeError("Active Sensor inventory changed during intake")
        return self._inventory

    def _observe_clock(self, comparison: ClockComparison) -> None:
        self._last_clock_comparison = comparison
        self._gaps.observe(comparison)
        if comparison.requires_clock_regression:
            size = comparison.adjustment_ns
            if size is None:
                size = comparison.bootstrap_offset_ns
            assert size is not None
            behind = "behind" if comparison.wall_behind_floor else "ahead"
            self._event_diagnostics.record(
                producer_id="layer0.clock",
                code="clock_regression",
                offending_ref=f"{abs(size)}ns:{comparison.detection_point}:{behind}",
                when=comparison.wall,
            )

    def _finish_clock(self, tick) -> None:
        self._gaps.finish_at_cycle(tick)

    def _read_producer_accounting(self, _observed_at) -> ProducerAccountingState:
        return ProducerAccountingState(
            self._last_complete_intake is not None
            and self._active_generation is self._preview
            and self._hass.is_running
            and not self._blocked
            and not self._closed
            and not self._pending_writes,
            self._hold_audit_blocked_at,
        )

    def _schedule_retry(self) -> None:
        if not self._closed and self._retry_timer is None:
            self._retry_timer = self._hass.loop.call_later(5, self._retry_due)

    def _request_writer(self) -> None:
        self._maintenance_suspended = False
        self._writer_requested = True
        if self._writer_task is None or self._writer_task.done():
            self._writer_task = asyncio.create_task(self._drain_writer())

    async def _drain_writer(self) -> None:
        last_turn = "maintenance"
        while self._writer_requested or (
            self._retention_maintenance.due
            and not self._maintenance_suspended
            and not self._closed
            and not self._blocked
        ):
            try:
                maintenance_due = (
                    self._retention_maintenance.due
                    and not self._maintenance_suspended
                    and not self._closed
                    and not self._blocked
                )
                if self._writer_requested and (last_turn != "flush" or not maintenance_due):
                    self._writer_requested = False
                    committed = await self._flush_pending_write()
                    last_turn = "flush"
                    if (
                        not committed
                        and self._batch_retry_failed
                        and self._health_notifications is not None
                    ):
                        self._health_notifications.deliver_uncommitted()
                    self._publish_health_diagnostics()
                    if not committed:
                        return
                elif maintenance_due:
                    await self._run_maintenance_turn()
                    last_turn = "maintenance"
            except Exception:
                self._blocked = True
                _LOGGER.exception("Heima V3 active HA writer blocked")
                self._publish_health_diagnostics()
                return

    def _on_writer_outcome(self, outcome: DurableWriteOutcome) -> None:
        # After every listener ran, so the health projection already holds this outcome.
        self._hass.loop.call_soon(self._publish_health_diagnostics)
        if outcome.outcome == "committed" and outcome.kind in (
            "notification_outbox",
            "process_interruption",
            "global_closure",
            "clock_boundary",
        ):
            self._retention_maintenance.request_arm()

    async def _run_maintenance_turn(self) -> None:
        turn = self._retention_maintenance.next_turn()
        if turn is None:
            return
        host = self._writer_host
        async with host.exclusive():
            async with self._write_lock:
                attempt = host.dispatch(
                    "retention_maintenance",
                    lambda db: retention_transaction(turn, db),
                    write_pending=turn.write_pending,
                    retry_failed=self._maintenance_retry_failed,
                )
            interrupted = None
            try:
                completion = await host.wait(attempt)
            except BaseException as error:
                completion = await host.wait(attempt)
                interrupted = error
            async with self._write_lock:
                host.settle(attempt, completion, retained=completion.error is not None)
                if completion.error is None:
                    self._maintenance_retry_failed = False
                    assert completion.value is not None
                    self._retention_maintenance.settled(turn, completion.value)
                else:
                    self._maintenance_retry_failed = True
                    self._maintenance_suspended = True
                    _LOGGER.error("Heima V3 retention maintenance remains pending")
                    self._schedule_retry()
            self._publish_health_diagnostics()
            if interrupted is not None:
                raise interrupted

    async def _wait_writer_idle(self) -> None:
        task = self._writer_task
        if task is None:
            return
        try:
            await task
        finally:
            if task.done() and self._writer_task is task:
                self._writer_task = None

    def _retry_due(self) -> None:
        self._retry_timer = None
        self.request_cycle()

    def start(self) -> None:
        """Subscribe only to the staged HA entities, then read the initial state."""
        self._publish_health_diagnostics()
        if self._clock_recurrence.start() is not None:
            raise RuntimeError("V3 continuity clock cannot be scheduled")
        self._subscribe_states()
        self._retention_maintenance.request_arm(include_due=True)
        self.request_cycle()

    def _subscribe_states(self) -> None:
        event = import_module("homeassistant.helpers.event")
        ha_core = import_module("homeassistant.core")
        entity_ids = tuple(
            sorted(
                {sensor.binding.entity_id for sensor in self._inventory.sensors}
                | {actuator.entity_id for actuator in self._preview.registry.actuators.actuators}
            )
        )

        @ha_core.callback
        def on_state_changed(_event: Any) -> None:
            self.request_cycle()

        self._unsubscribe = event.async_track_state_change_event(
            self._hass, entity_ids, on_state_changed
        )

    def set_pending_composition(
        self,
        composition: ChangeSetPreview,
        on_swapped: Callable[[], None] | None = None,
    ) -> None:
        plan = plan_layer2_cutover(
            self._preview.registry,
            composition.registry,
            previous_state_claims=self._preview.producers.composition.state_claims,
            candidate_state_claims=composition.producers.composition.state_claims,
        )
        self._pending_composition = (composition, plan, on_swapped)
        self.request_cycle()

    def _swap_composition(
        self,
        composition: ChangeSetPreview,
        plan: Layer2CutoverPlan,
        on_swapped: Callable[[], None] | None,
    ) -> None:
        cutover = apply_fusion_stability_cutover(
            {} if self._fusion is None else self._fusion.runtime_state,
            plan,
            self._scheduler,
            composition.producers.manifest.composed_generation_id,
            now_seconds=monotonic(),
            clock=self._clock.read_execution(),
            on_deadline=self._request_deadline,
        )
        if cutover.unrepresentable:
            _LOGGER.warning(
                "Heima V3 Fusion diagnostics: cutover.unrepresentable %s",
                cutover.unrepresentable,
            )
        self._deadlines.clear()
        old_generation = self._preview.producers
        terminals: dict[FactIdentityKey, PendingTerminal] = {
            item.key: item for item in self._pending_terminals
        }
        new_claims = frozenset(
            state_identity_key(claim.fact_type, claim.where)
            for claim in composition.producers.composition.state_claims
        )
        terminals = {key: item for key, item in terminals.items() if key not in new_claims}
        for key in plan.terminal_unavailable_keys:
            source = old_generation.source_for_claim(key)
            current = self._coordinator.current(key)
            route = (
                current.fact.how.source.route_fingerprint
                if current is not None and current.fact.how.source.source_id == source.source_id
                else source.route_fingerprint
            )
            predecessor = FactSource(
                source.kind,
                source.source_id,
                source.source_type,
                source.configuration_fingerprint,
                route,
                source.actor_type,
                "terminal-staging",
            )
            terminals[key] = PendingTerminal(key, predecessor, terminal_loss_binding(key))
        self._pending_terminals = tuple(terminals.values())
        retired_reactions = (
            composition.replaced_reaction_ids
            | composition.removed_reaction_ids
            | layer5_invalidations(
                composition.current_invalidated - self._preview.current_invalidated
            ).reactions
        )
        self._routine_delay.cancel_reactions(retired_reactions)
        self._routine_continuation.retire_reactions(retired_reactions)
        self._preview = composition
        self._pending_force_fusions = frozenset(
            rule.fusion_id
            for rule in composition.registry.fusions.rules
            if state_identity_key(rule.produces, rule.where) in plan.force_rewrite_keys
        )
        self._pending_force_channels = frozenset(
            state_identity_key(
                actuator_channel_state_claim(actuator, channel).fact_type,
                actuator.where,
            )
            for actuator in composition.registry.actuators.actuators
            if actuator.actuator_id in plan.changed_actuators
            for channel in actuator.channels
        )
        self._pending_initial_unavailable_presence = plan.emit_initial_unavailable_presence
        self._pending_initial_unavailable_casa = plan.emit_initial_unavailable_casa
        config = build_active_cycle_configuration(composition)
        self._reconfigure_cycle_state(config)
        self._previous_cycle.activate(self._previous_keys(config), plan.invalidated_previous_keys)
        previous_episodes = self._casa_episodes
        self._casa_episodes = self._new_casa_episodes()
        if self._casa_episodes is not None:
            self._casa_episodes.retain_unimpacted(previous_episodes)
        self._fusion = None
        self._initialize_fusion(config)
        if self._fusion is not None:
            self._fusion.install_cutover_state(
                cutover, composition.producers.manifest.composed_generation_id
            )
        self._actuator_entities = {
            actuator.actuator_id: actuator.entity_id
            for actuator in composition.registry.actuators.actuators
        }
        self._control.configure_entities(
            frozenset(self._actuator_entities.values()), self.request_cycle
        )
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._subscribe_states()
        self._active_generation = composition
        self._retention_maintenance.request_arm()
        if on_swapped is not None:
            on_swapped()

    def _classify_origin(
        self, state: HAActuatorState, observation: CanonicalChannelObservation
    ) -> tuple[VerifiedObservationOrigin, UserActor | None]:
        """Apply the ordered Layer 0 §5.1.1 proof at a changed HA power edge."""
        context = getattr(state, "context", None)
        context_id = getattr(context, "id", None)
        key = observation.actuator_id, observation.controlled_channel
        heima = self._control.is_heima_context(context_id) or self._apply.expects(
            key, observation.observed_facets
        )
        entity_id = self._actuator_entities[observation.actuator_id]
        power = cast(Power, state.state)
        edge_at = state.last_changed.timestamp()
        if heima:
            self._control.consume_matching_heima(context_id, entity_id, power, edge_at)
            return VerifiedObservationOrigin("heima", "none"), None
        edge_context, pending = self._control.edge_evidence(context, entity_id, edge_at)
        decision = classify_manual_origin(
            heima=False,
            ingress_enabled=self._control.enabled,
            entity_id=entity_id,
            new_power=power,
            edge_at=edge_at,
            context=edge_context,
            pending=pending,
        )
        if decision.consumed_call_id is not None:
            self._control.consume(decision.consumed_call_id, entity_id, power)
        return decision.origin, decision.user_actor

    def _record_manual_ingress_failure(self, apply_step_id: str, when: EvidenceInstant) -> None:
        super()._record_manual_ingress_failure(apply_step_id, when)
        self._control.note_failure(apply_step_id, when)

    def request_cycle(self) -> None:
        if self._closed or self._blocked:
            return
        self._pending = True
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain())

    def _request_deadline(self, fusion_id: str, deadline: FusionDeadline) -> None:
        if self._closed or self._blocked:
            return
        self._deadlines.append((fusion_id, deadline))
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain())

    def _hold_deadline(self, key: ChannelKey, hold_id: str) -> None:
        if self._closed or self._blocked:
            return
        self._hold_due.append((key, hold_id))
        self.request_cycle()

    def _apply_deadline(self, key: ChannelKey, apply_step_id: str) -> None:
        if self._closed or self._blocked:
            return
        self._apply_due.append((key, apply_step_id))
        self.request_cycle()

    async def _drain(self) -> None:
        while (self._pending or self._deadlines) and not self._closed:
            deadline = None
            if self._pending:
                if self._hass.is_running:
                    self._pending = False
                    if self._started_unsubscribe is not None:
                        self._started_unsubscribe()
                        self._started_unsubscribe = None
                elif self._deadlines:
                    deadline = self._deadlines.pop(0)
                else:
                    self._wait_for_ha_start()
                    return
            else:
                deadline = self._deadlines.pop(0)
            try:
                async with self._write_lock:
                    if self._pending_composition is not None:
                        composition, plan, on_swapped = self._pending_composition
                        self._pending_composition = None
                        self._swap_composition(composition, plan, on_swapped)
                        deadline = None
                await self.run_once(deadline=deadline)
            except Exception:
                self._blocked = True
                _LOGGER.exception("Heima V3 active HA cycle blocked")

    def _wait_for_ha_start(self) -> None:
        if self._started_unsubscribe is not None:
            return

        def resume(_event: object) -> None:
            self._started_unsubscribe = None
            self.request_cycle()

        started_event = import_module("homeassistant.const").EVENT_HOMEASSISTANT_STARTED
        self._started_unsubscribe = self._hass.bus.async_listen_once(started_event, resume)

    async def run_once(self, *, deadline: tuple[str, FusionDeadline] | None = None) -> None:
        """Admit staged Actuator and Sensor observations before the input barrier."""
        try:
            async with self._write_lock:
                await self._control.resolve_actors(self._hass, self._preview.registry.persons)
                await self._run_once_locked(deadline=deadline)
        except BaseException:
            if self._resource_timing is not None:
                if self._timed_cycle_id is not None:
                    self._resource_timing.abort_cycle(self._timed_cycle_id)
                    self._timed_cycle_id = None
            raise
        if self._resource_timing is not None:
            if self._timed_cycle_id is not None:
                self._resource_timing.complete_after_result_commit(self._timed_cycle_id)
                self._timed_cycle_id = None
        self._publish_health_diagnostics()

    def _intake_phase(
        self, ctx: _CycleContext, deadline: tuple[str, FusionDeadline] | None
    ) -> _IntakePhaseResult:
        if self._resource_timing is not None:
            cycle_id = ctx.lease.state.cycle_id
            self._resource_timing.open_cycle(cycle_id)
            self._timed_cycle_id = cycle_id
            self._resource_timing.accepted_meaningful_event(cycle_id)
        return super()._intake_phase(ctx, deadline)

    def publish_resource_budget(self, budget: RetryQueueBudget) -> None:
        self._retry_queue_budget = budget
        self._queue.publish_capacity(budget.capacity_bytes)

    def _publish_health_diagnostics(self) -> None:
        """Hand current owner diagnostics to Layer 8 after the cycle turn."""
        health = getattr(self._hass, "data", {}).get("heima_health")
        if not isinstance(health, HealthProjection):
            return
        records = health.persistence.records
        queue = self._queue
        loss_pending = bool(queue.stream_losses) or queue.pending_global_loss is not None
        facts = records.get("facts")
        diagnostics: tuple[tuple[DegradationCode, bool], ...] = (
            ("process_interruption", not self._interruption_closed),
            (
                "queue_overflow",
                bool(queue.stream_losses)
                or queue.global_loss is not None
                or queue.closing_global_loss is not None,
            ),
            (
                "clock_discontinuity",
                any(item.closing_receipt is None for item in self._gaps.durabilities),
            ),
            (
                "continuity_metadata_unknown",
                any(
                    record.retained_failed_work
                    for kind, record in records.items()
                    if kind in _CONTINUITY_METADATA_KINDS
                )
                or (facts is not None and facts.retained_failed_work and loss_pending),
            ),
            ("storage_pressure", self._retention_maintenance.storage_pressure),
        )
        for code, active in diagnostics:
            self._hass.loop.call_soon(health.set_degradation, code, active)

    def _source_healthy(self) -> bool:
        return bool(self._hass.is_running)

    def _live_power(self, step: RoutineApplyStep) -> bool | None:
        raw = self._hass.states.get(step.entity_id)
        try:
            return cast(bool, extract_light_state_v1(raw)["power"]) if raw is not None else None
        except ValueError:
            return None

    def _read_cycle_inputs(
        self,
        lease: CycleLease,
        batch: ActiveCycleQueueOwner,
        on_changed_edge: Callable[[NormalizedActuatorObservationEdge, UserActor | None], None],
        on_observation_lost: Callable[[str, str], None],
        forward: Callable[[AcceptedStateTransition], None],
        *,
        read_actuators: bool,
    ) -> ActiveCycleReadBindings:
        admissions = {
            sensor.sensor_id: HASensorAdmission(
                sensor,
                self._preview.producers.bind(
                    StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry"),
                    self._read_active,
                ),
                self._coordinator,
                self._reader,
                report_diagnostics=lambda items: _LOGGER.warning(
                    "Heima V3 Sensor diagnostics: %s", items
                ),
                forward_state=forward,
            )
            for sensor in self._preview.registry.sensors.sensors
        }
        channel_readers: dict[FactIdentityKey, HAActuatorChannelReader] = {}
        channel_results: list[tuple[str, bool]] = []
        if read_actuators and any(
            actuator.channels for actuator in self._preview.registry.actuators.actuators
        ):
            actuator_owner = ActuatorObservationCycleOwner(
                actuators=self._preview.registry.actuators,
                generation=self._preview.producers,
                read_active=self._read_active,
                coordinator=self._coordinator,
                lease=lease,
                batch=batch,
                state_buffer=self._buffer,
                event_claims=self._event_claims,
                event_buffer=self._event_buffer,
                continuity=self._continuity,
            )
            ingress = ActuatorObservationCycleIngress(
                self._normalizer,
                actuator_owner,
                self._coordinator,
                lease,
                on_changed_edge=on_changed_edge,
                on_observation_lost=on_observation_lost,
            )
            for actuator in self._preview.registry.actuators.actuators:
                for channel in actuator.channels:
                    reader = HAActuatorChannelReader(
                        self._preview.registry.actuators,
                        actuator.actuator_id,
                        channel.controlled_channel,
                        contract_id=channel.observable_state_contract_id,
                        adapter_id=channel.actuation_adapter_id,
                        facets=(CoreObservedFacet("power", 5),),
                        extract=extract_light_state_v1,
                        states=self._hass.states,
                        ingress=ingress,
                        classify_origin=self._classify_origin,
                    )
                    reader.read(lease.tick.when)
                    channel_key = state_identity_key(
                        actuator_channel_state_claim(actuator, channel).fact_type,
                        actuator.where,
                    )
                    channel_readers[channel_key] = reader
                    channel_results.append(
                        (
                            "actuator:" + actuator.actuator_id + ":" + channel.controlled_channel,
                            reader.available,
                        )
                    )

        def read_sensor(staged: StagedSensorRead) -> bool:
            return admissions[staged.sensor_id].accept_reading(lease.state).available

        def reassert_baseline(
            key: FactIdentityKey,
            cycle: StateCycleContext,
            can_admit: Callable[[HouseFact, AppendOrder], bool],
        ) -> None:
            sensor_admission = next(
                (
                    admissions[sensor.sensor_id]
                    for sensor in self._preview.registry.sensors.sensors
                    if state_identity_key(sensor.fact_type, sensor.where) == key
                ),
                None,
            )
            if sensor_admission is not None:
                sensor_admission.reassert_baseline(cycle, can_admit)
            elif baseline_reader := channel_readers.get(key):
                baseline_reader.reassert_baseline(can_admit)

        return ActiveCycleReadBindings(read_sensor, tuple(channel_results), reassert_baseline)

    async def aclose(self) -> None:
        self._closed = True
        if self._started_unsubscribe is not None:
            self._started_unsubscribe()
            self._started_unsubscribe = None
        self._retention_unsubscribe()
        self._retention_maintenance.close()
        if self._authority_unsubscribe is not None:
            self._authority_unsubscribe()
            self._authority_unsubscribe = None
        if self._retry_timer is not None:
            self._retry_timer.cancel()
            self._retry_timer = None
        await self._clock_recurrence.aclose()
        self._scheduler.cancel_all()
        unsubscribe = self._unsubscribe
        if unsubscribe is not None:
            unsubscribe()
            self._unsubscribe = None
        task = self._task
        if task is not None:
            await task
        await self._wait_writer_idle()
        self.committed_states.close()
