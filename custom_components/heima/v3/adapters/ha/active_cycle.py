"""Run staged Sensor and Actuator reads in one HA cycle and durable batch."""

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta
from hashlib import sha256
from importlib import import_module
from time import monotonic
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.fact_state import FactIdentityKey, state_identity_key
from ...contracts.instants import format_instant, parse_instant
from ...contracts.location import Location, location_key_json
from ...contracts.recovery_view import RecoveryCycleClassification, freeze_recovery_view
from ...contracts.timing import AtJob, Window
from ...runtime.active_intake import collect_active_intake
from ...runtime.actuator_channel_state_claims import (
    actuator_channel_state_claim,
    actuator_channel_state_claims,
)
from ...runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from ...runtime.actuator_observation_cycle_owner import ActuatorObservationCycleOwner
from ...runtime.actuator_observation_edge import ActuatorObservationEdgeNormalizer
from ...runtime.apply_outcome_event import emit_apply_outcome
from ...runtime.calendar_timeline import CalendarTimeline
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.core_formula_bootstrap import build_core_formula_registry
from ...runtime.cycle_runner import Layer01CycleRunner
from ...runtime.divergence_hold import (
    ChannelKey,
    ConfirmedChannelTarget,
    DivergenceHoldManager,
    HoldAdmissionView,
)
from ...runtime.divergence_hold_event import emit_hold_transition
from ...runtime.event_buffer import EventOccurrenceBuffer
from ...runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from ...runtime.fact_retry_queue import FactRetryQueue
from ...runtime.frozen_calendar_view import freeze_calendar_view
from ...runtime.frozen_history_view import freeze_history_view
from ...runtime.fusion_cycle import FusionCycleOwner
from ...runtime.fusion_stability import FusionDeadline
from ...runtime.fusion_step import InputProducer
from ...runtime.history_view_requirement_staging import EventBufferStream
from ...runtime.in_process_continuity import InProcessContinuity
from ...runtime.intake_evidence import CompleteIntakeEvidence
from ...runtime.interval_recurrences import IntervalRecurrences
from ...runtime.previous_cycle import PreviousCycleOwner
from ...runtime.producer_staging import StaticStateClaim
from ...runtime.queue_loss import GlobalQueueLoss, LossStreamBinding
from ...runtime.reaction_decision_claims import reaction_decision_claims
from ...runtime.read_binding_inventory import StagedReadBindingInventory
from ...runtime.routine_apply import (
    LIGHT_CONFIRMATION_WINDOW,
    RoutineApplyOwner,
    RoutineApplyStep,
    confirmed_target,
    prepare_routine_step,
)
from ...runtime.routine_decision import (
    CommandLease,
    StateTransitionInput,
    evaluate_routine,
    freeze_command_ownership_view,
    freeze_decision_snapshot,
    load_routine_plans,
)
from ...runtime.semantic_casa_transition_cycle import CasaTransitionEpisodeOwner
from ...runtime.semantic_occupancy_cycle import resolve_physical_occupancy_cycle
from ...runtime.semantic_transition_event_declarations import (
    casa_transition_event_declarations,
)
from ...runtime.state_acceptance import (
    CompletedCycleBoundary,
    StateAcceptanceCoordinator,
)
from ...runtime.state_buffer import StateTransitionBuffer
from ...runtime.target_lifecycle_event import emit_target_lifecycle
from ...runtime.timing import AtJobScheduler
from ...runtime.timing_clock import TimingClock
from ...storage.accounting_inventory import AccountingInventory
from ...storage.active_cycle_queue_owner import ActiveCycleQueueOwner
from ...storage.clock_gap_owner import ClockGapOwner
from ...storage.continuity_watermark_owner import ContinuityWatermarkOwner
from ...storage.global_closure_sequence import GlobalClosureSequence
from .actuator_reader import (
    CoreObservedFacet,
    HAActuatorChannelReader,
    extract_light_state_v1,
)
from .clock_recurrence import HAClockGapRecurrence, ProducerAccountingState
from .clock_source import SystemClockSource
from .light_apply_service import HALightApplyService
from .monotonic_timer import AsyncioMonotonicTimer
from .sensor_admission import HASensorAdmission
from .sensor_reader import HASensorReader
from .startup import HAStartupRuntime

_LOGGER = logging.getLogger(__name__)


class HAActiveCycle:
    """One active generation's serialized, fail-closed HA cycle owner.

    The startup interruption remains open until the complete continuity owner
    introduced by I2d can acknowledge it. A failed batch blocks later cycles,
    preserving its queued facts and preventing a false loss-free claim.
    """

    def __init__(self, hass: Any, runtime: HAStartupRuntime, preview: ChangeSetPreview) -> None:
        self._hass = hass
        self._runtime = runtime
        self._preview = preview
        sensors = preview.registry.sensors.sensors
        actuators = preview.registry.actuators.actuators
        self._routine_plans = load_routine_plans(preview.records[3])
        decision_claims = reaction_decision_claims(preview.records[3])
        self._decision_claims = {
            plan.reaction_id: next(
                claim
                for claim in decision_claims
                if claim.fact_type
                == "reaction.decision."
                + sha256(canonical_json_bytes([plan.reaction_id])).hexdigest()
            )
            for plan in self._routine_plans
        }
        self._decision_keys = tuple(
            state_identity_key(claim.fact_type, claim.where) for claim in decision_claims
        )
        self._semantic_keys = tuple(
            state_identity_key(claim.fact_type, claim.where)
            for claim in preview.semantic.state_claims
        )
        self._layer2_keys = tuple(
            state_identity_key(claim.fact_type, claim.where)
            for claim in preview.registry.producers.state_claims
        )
        channel_claims = actuator_channel_state_claims(preview.registry.actuators)
        self._channel_binding_ids = tuple(
            "actuator:" + actuator.actuator_id + ":" + channel.controlled_channel
            for actuator in actuators
            for channel in actuator.channels
        )
        fusion_rules = preview.registry.fusions.rules
        semantic_nodes = tuple(
            node
            for node in preview.semantic.dag.ordered_nodes
            if node.output.fact_type == "occupancy" and node.output.where.scope in ("room", "casa")
        )
        self._baseline_keys = tuple(
            dict.fromkeys(
                [
                    *(state_identity_key(sensor.fact_type, sensor.where) for sensor in sensors),
                    *(state_identity_key(claim.fact_type, claim.where) for claim in channel_claims),
                    *(state_identity_key(rule.produces, rule.where) for rule in fusion_rules),
                    *(
                        state_identity_key(node.output.fact_type, node.output.where)
                        for node in semantic_nodes
                    ),
                    *self._decision_keys,
                ]
            )
        )
        manual_streams = tuple(
            EventBufferStream("actuator.manual_control", actuator.where)
            for actuator in actuators
            if actuator.channels
        )
        hold_streams = tuple(
            EventBufferStream("manual_hold.lifecycle", where)
            for where in sorted(
                {actuator.where for actuator in actuators if actuator.channels},
                key=lambda location: location.key,
            )
        )
        target_streams = tuple(
            EventBufferStream("actuator.target_lifecycle", where)
            for where in sorted(
                {actuator.where for actuator in actuators if actuator.channels},
                key=lambda location: location.key,
            )
        )
        apply_streams = tuple(
            EventBufferStream("actuator.apply_outcome", where)
            for where in sorted(
                {actuator.where for actuator in actuators if actuator.channels},
                key=lambda location: location.key,
            )
        )
        event_streams = tuple(
            sorted(
                {
                    *manual_streams,
                    *hold_streams,
                    *target_streams,
                    *apply_streams,
                    *(
                        EventBufferStream(event.fact_type, event.where)
                        for event in casa_transition_event_declarations(
                            preview.semantic.transition_adapters
                        )
                    ),
                },
                key=repr,
            )
        )
        self._inventory = StagedReadBindingInventory(
            preview.producers.manifest.composed_generation_id,
            tuple(sensor.sensor_input.read for sensor in sensors),
        )
        self._bindings = (
            *(
                LossStreamBinding(
                    "sensor." + sha256(canonical_json_bytes(sensor.sensor_id)).hexdigest(),
                    "state",
                    sensor.fact_type,
                    sensor.where,
                )
                for sensor in sensors
            ),
            *(
                LossStreamBinding(
                    "channel." + claim.fact_type.removeprefix("actuator.channel_state."),
                    "state",
                    claim.fact_type,
                    claim.where,
                )
                for claim in channel_claims
            ),
            *(
                LossStreamBinding(
                    "manual." + sha256(canonical_json_bytes(stream.where.key)).hexdigest(),
                    "event",
                    stream.fact_type,
                    stream.where,
                )
                for stream in manual_streams
            ),
            *(
                LossStreamBinding(
                    "hold." + sha256(canonical_json_bytes(stream.where.key)).hexdigest(),
                    "event",
                    stream.fact_type,
                    stream.where,
                )
                for stream in hold_streams
            ),
            *(
                LossStreamBinding(
                    "target." + sha256(canonical_json_bytes(stream.where.key)).hexdigest(),
                    "event",
                    stream.fact_type,
                    stream.where,
                )
                for stream in target_streams
            ),
            *(
                LossStreamBinding(
                    "apply." + sha256(canonical_json_bytes(stream.where.key)).hexdigest(),
                    "event",
                    stream.fact_type,
                    stream.where,
                )
                for stream in apply_streams
            ),
            *(
                LossStreamBinding(
                    "fusion." + rule.fusion_id,
                    "state",
                    rule.produces,
                    rule.where,
                )
                for rule in fusion_rules
            ),
            *(
                LossStreamBinding(
                    "semantic." + node.resolver_id,
                    "state",
                    node.output.fact_type,
                    node.output.where,
                )
                for node in semantic_nodes
            ),
            *(
                LossStreamBinding(
                    "reaction_decision." + plan.reaction_id,
                    "state",
                    self._decision_claims[plan.reaction_id].fact_type,
                    plan.subject,
                )
                for plan in self._routine_plans
            ),
            *(
                LossStreamBinding(
                    "semantic_event." + event.fact_type,
                    "event",
                    event.fact_type,
                    event.where,
                )
                for event in casa_transition_event_declarations(
                    preview.semantic.transition_adapters
                )
            ),
        )
        self._queue = FactRetryQueue(
            self._bindings,
            capacity_bytes=32 * 1024 * 1024,
            acknowledged_global_loss=(
                runtime.open_global_epoch[1] if runtime.open_global_epoch is not None else None
            ),
        )
        self._buffer = StateTransitionBuffer(
            {state_identity_key(sensor.fact_type, sensor.where): Window(900) for sensor in sensors}
            | {
                state_identity_key(claim.fact_type, claim.where): Window(900)
                for claim in channel_claims
            }
            | {state_identity_key(rule.produces, rule.where): Window(900) for rule in fusion_rules}
            | {
                state_identity_key(node.output.fact_type, node.output.where): Window(900)
                for node in semantic_nodes
            }
            | {key: Window(900) for key in self._decision_keys}
        )
        self._event_buffer = EventOccurrenceBuffer(
            {stream: Window(900) for stream in event_streams}
        )
        self._continuity = InProcessContinuity(
            event_streams,
            generation_id=preview.producers.manifest.composed_generation_id,
        )
        self._event_diagnostics = ProducerDiagnosticLedger()
        self._event_claims = EventClaimAdmission(
            preview.producers.composition, self._event_diagnostics
        )
        self._normalizer = ActuatorObservationEdgeNormalizer()
        self._actuator_generation_fingerprint = sha256(
            canonical_json_bytes(
                tuple(sorted(preview.registry.actuators.semantic_fingerprints.items()))
            )
        ).hexdigest()
        self._holds = DivergenceHoldManager(
            frozenset(
                (actuator.actuator_id, channel.controlled_channel)
                for actuator in actuators
                for channel in actuator.channels
            ),
            self._actuator_generation_fingerprint,
        )
        self._hold_due: list[tuple[ChannelKey, str]] = []
        self._apply = RoutineApplyOwner()
        self._apply_due: list[tuple[ChannelKey, str]] = []
        self._apply_deadlines: dict[ChannelKey, str] = {}
        self._target_anchors: dict[ChannelKey, RoutineApplyStep] = {}
        self._light_service = (
            HALightApplyService(hass.services) if hasattr(hass, "services") else None
        )
        self._accounting = AccountingInventory()
        self._run_id = uuid4().hex
        self._epoch_number = 1
        self._epoch_id = (
            runtime.open_global_epoch[0]
            if runtime.open_global_epoch is not None
            else self._run_id + "-overflow-1"
        )
        self._baseline_epoch_id = (
            runtime.latest_global_epoch[0] if runtime.latest_global_epoch is not None else None
        )
        self._baseline_loss: GlobalQueueLoss | None = (
            runtime.latest_global_epoch[1] if runtime.latest_global_epoch is not None else None
        )
        self._seeded_keys: set[FactIdentityKey] = {
            key
            for key in self._baseline_keys
            if (key.fact_type, location_key_json(key.where))
            in runtime.current_baseline_identity_keys
        }
        self._seed_cursor = 0
        self._global_closure: GlobalClosureSequence | None = None
        self._global_closure_failed = False
        self._gaps = ClockGapOwner(self._run_id, self._accounting, runtime.writer_host)
        self._write_lock = asyncio.Lock()
        self._scheduler = AtJobScheduler(AsyncioMonotonicTimer(hass.loop))
        self._clock = TimingClock(
            runtime.cycle_clock,
            SystemClockSource(),
            self._scheduler,
            self._observe_clock,
            lambda fault: _LOGGER.error("Heima V3 clock rearm failed: %s", fault),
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
        )
        self._coordinator = StateAcceptanceCoordinator(
            self._read_active,
            lambda errors: _LOGGER.warning("Heima V3 state admission diagnostics: %s", errors),
            last_cycle_when=runtime.durable_clock_floor,
            last_cycle_id=runtime.durable_cycle_id_floor,
        )
        previous_keys = tuple(
            dict.fromkeys(
                [
                    *(
                        state_identity_key(rule.produces, rule.where)
                        for rule in fusion_rules
                        if any(ref.previous_cycle for ref in rule.inputs)
                    ),
                    *(plan.trigger_key for plan in self._routine_plans),
                ]
            )
        )
        self._runner = Layer01CycleRunner(
            self._clock,
            self._coordinator,
            PreviousCycleOwner(previous_keys),
            self._finish_clock,
        )
        self._cycle_batch: ActiveCycleQueueOwner | None = None
        self._deadlines: list[tuple[str, FusionDeadline]] = []
        self._fusion: FusionCycleOwner | None = None
        self._semantic_ports = {
            (node.output.fact_type, node.output.where): preview.producers.bind(
                node.output, self._read_active
            )
            for node in semantic_nodes
        }
        self._decision_ports = {
            reaction_id: preview.producers.bind(claim, self._read_active)
            for reaction_id, claim in self._decision_claims.items()
        }
        self._casa_episodes = (
            CasaTransitionEpisodeOwner(preview.semantic)
            if preview.semantic.transition_adapters
            else None
        )
        if fusion_rules:
            input_ports: dict[tuple[str, Location], InputProducer] = {
                (sensor.fact_type, sensor.where): preview.producers.bind(
                    StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry"),
                    self._read_active,
                )
                for sensor in sensors
            }
            output_ports = {
                rule.fusion_id: preview.producers.bind_variable(
                    StaticStateClaim(rule.produces, rule.where, "layer2.registry"),
                    self._read_active,
                )
                for rule in fusion_rules
            }
            input_ports.update(
                {(rule.produces, rule.where): output_ports[rule.fusion_id] for rule in fusion_rules}
            )
            self._fusion = FusionCycleOwner(
                preview.registry.fusions,
                states=self._coordinator,
                scheduler=self._scheduler,
                input_producers=input_ports,
                output_producers=output_ports,
                formulas=build_core_formula_registry(),
                forward=self._forward_fusion,
                on_deadline=self._request_deadline,
            )
        self._reader = HASensorReader(hass.states)
        self._pending = False
        self._task: asyncio.Task[None] | None = None
        self._unsubscribe: Callable[[], None] | None = None
        self._blocked = False
        self._closed = False
        self._authority_unsubscribe = (
            runtime.listen_reaction_authority(self.request_cycle) if self._routine_plans else None
        )
        self._closing_intake: CompleteIntakeEvidence | None = None
        self._interruption_closed = False
        self._last_complete_intake: CompleteIntakeEvidence | None = None
        self._pending_write: (
            tuple[
                ActiveCycleQueueOwner,
                CompletedCycleBoundary,
                CompleteIntakeEvidence | None,
                bool,
            ]
            | None
        ) = None
        self._gap_retry_failed = False
        self._batch_retry_failed = False
        self._retry_timer: asyncio.TimerHandle | None = None

    def _read_active(self):
        active = self._runtime.active_composition
        return active.producers if active is self._preview else None

    def hold_admission_view(self) -> HoldAdmissionView:
        """Freeze live hold admission before the decision barrier."""
        return self._holds.view()

    def confirm_reaction_target(self, target: ConfirmedChannelTarget) -> None:
        """Install an I4f physically confirmed current-generation target."""
        self._holds.confirm(target)

    def _current_inventory(self) -> StagedReadBindingInventory:
        if self._runtime.active_composition is not self._preview:
            raise RuntimeError("Active Sensor inventory changed during intake")
        return self._inventory

    def _observe_clock(self, comparison) -> None:
        self._gaps.observe(comparison)

    def _finish_clock(self, tick) -> None:
        self._gaps.finish_at_cycle(tick)

    def _read_producer_accounting(self, _observed_at) -> ProducerAccountingState:
        return ProducerAccountingState(
            self._last_complete_intake is not None
            and self._runtime.active_composition is self._preview
            and self._hass.is_running
            and not self._blocked
            and not self._closed
            and self._pending_write is None,
            None,
        )

    def _next_baseline_target(self) -> FactIdentityKey | None:
        if self._baseline_loss is None or self._queue.pending_global_loss is not None:
            return None
        count = len(self._baseline_keys)
        for offset in range(count):
            index = (self._seed_cursor + offset) % count
            key = self._baseline_keys[index]
            if key not in self._seeded_keys:
                self._seed_cursor = (index + 1) % count
                return key
        return None

    def _schedule_retry(self) -> None:
        if not self._closed and self._retry_timer is None:
            self._retry_timer = self._hass.loop.call_later(5, self._retry_due)

    def _retry_due(self) -> None:
        self._retry_timer = None
        self.request_cycle()

    def start(self) -> None:
        """Subscribe only to the staged HA entities, then read the initial state."""
        if self._clock_recurrence.start() is not None:
            raise RuntimeError("V3 continuity clock cannot be scheduled")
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
        self.request_cycle()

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

    def _forward_fusion(self, transition) -> None:
        batch = self._cycle_batch
        if batch is None:
            raise RuntimeError("Fusion transition outside an active batch")
        self._buffer.append(transition)
        batch.admit_state(transition)

    async def _try_global_close(self) -> bool:
        async with self._runtime.writer_host.exclusive():
            sequence = self._global_closure
            if sequence is None:
                return True
            host = self._runtime.writer_host
            attempt = sequence.dispatch_close(host, retry_failed=self._global_closure_failed)
            try:
                completion = await host.wait(attempt)
            except BaseException:
                completion = await host.wait(attempt)
                sequence.settle_close(
                    host, attempt, completion, retained=completion.error is not None
                )
                raise
            sequence.settle_close(host, attempt, completion, retained=completion.error is not None)
            if completion.error is not None:
                self._global_closure_failed = True
                _LOGGER.error(
                    "Heima V3 global overflow closure remains pending: %s", completion.error
                )
                self._schedule_retry()
                return False
            self._global_closure_failed = False
            self._global_closure = None
            self._epoch_number += 1
            self._epoch_id = self._run_id + "-overflow-" + str(self._epoch_number)
            return True

    async def _drain(self) -> None:
        while (self._pending or self._deadlines) and not self._closed:
            deadline = None
            if self._pending:
                self._pending = False
            else:
                deadline = self._deadlines.pop(0)
            try:
                await self.run_once(deadline=deadline)
            except Exception:
                self._blocked = True
                _LOGGER.exception("Heima V3 active HA cycle blocked")

    async def run_once(self, *, deadline: tuple[str, FusionDeadline] | None = None) -> None:
        """Admit staged Actuator and Sensor observations before the input barrier."""
        async with self._write_lock:
            await self._run_once_locked(deadline=deadline)

    async def _run_once_locked(self, *, deadline: tuple[str, FusionDeadline] | None = None) -> None:
        if self._closed or self._blocked:
            raise RuntimeError("Active Sensor cycle is closed or blocked")
        if self._pending_write is not None and not await self._flush_pending_write():
            return
        if not await self._try_global_close():
            return
        authority_view = (
            await self._runtime.frozen_reaction_authority() if self._routine_plans else None
        )
        baseline_target = self._next_baseline_target() if deadline is None else None
        lease = self._runner.begin("ha-cycle-" + uuid4().hex)
        batch = ActiveCycleQueueOwner(
            self._queue,
            self._accounting,
            self._runtime.writer_host,
            self._bindings,
            run_id=self._run_id,
            cycle_id=lease.state.cycle_id,
            epoch_id=self._epoch_id,
            baseline_epoch_id=self._baseline_epoch_id,
            baseline_loss=self._baseline_loss,
            pending_baseline_keys=frozenset(
                key for key in self._baseline_keys if key not in self._seeded_keys
            ),
        )
        self._cycle_batch = batch

        try:
            hold_ingress = batch.bind_event_ingress(
                cycle=lease.state,
                coordinator=self._coordinator,
                claims=self._event_claims,
                buffer=self._event_buffer,
                continuity=self._continuity,
                producer_id="layer0.divergence_hold",
            )
            target_ingress = batch.bind_event_ingress(
                cycle=lease.state,
                coordinator=self._coordinator,
                claims=self._event_claims,
                buffer=self._event_buffer,
                continuity=self._continuity,
                producer_id="layer5.target_evidence",
            )
            apply_ingress = batch.bind_event_ingress(
                cycle=lease.state,
                coordinator=self._coordinator,
                claims=self._event_claims,
                buffer=self._event_buffer,
                continuity=self._continuity,
                producer_id="layer5.apply_outcome",
            )

            def emit_target(step, phase, *, observed_when=None, **kwargs) -> None:
                emit_target_lifecycle(
                    step,
                    phase,
                    actuators=self._preview.registry.actuators,
                    ingress=target_ingress,
                    correlation_id=lease.state.correlation_id,
                    when=lease.tick.when if observed_when is None else observed_when,
                    **kwargs,
                )

            def emit_hold(change) -> None:
                emit_hold_transition(
                    change,
                    actuators=self._preview.registry.actuators,
                    ingress=hold_ingress,
                    correlation_id=lease.state.correlation_id,
                    actuator_generation_fingerprint=self._actuator_generation_fingerprint,
                )

            if authority_view is not None:
                modes = {
                    reaction_id: (generation_id, mode)
                    for reaction_id, generation_id, mode in authority_view.active_modes
                }
                for key, anchor in tuple(sorted(self._target_anchors.items())):
                    if modes.get(anchor.reaction_id) == (
                        anchor.configuration_generation_id,
                        "automatic",
                    ):
                        continue
                    change = self._holds.invalidate(key, lease.tick.when, "authority_revoked")
                    if change is not None:
                        emit_hold(change)
                        self._scheduler.cancel("layer0.divergence_hold", change.entry.hold_id)
                    emit_target(anchor, "closed", close_reason="authority_revoked")
                    del self._target_anchors[key]
                for step in (*self._apply.pending_steps(), *self._apply.timed_out_steps()):
                    if modes.get(step.reaction_id) == (
                        step.configuration_generation_id,
                        "automatic",
                    ):
                        continue
                    self._apply.revoke(step.key)
                    self._apply_deadlines.pop(step.key, None)
                    self._scheduler.cancel("layer5.pending_apply", step.apply_step_id)
                    emit_target(step, "closed", close_reason="authority_revoked")

            due_holds = dict(self._hold_due)
            self._hold_due.clear()
            due_applies = dict(self._apply_due)
            self._apply_due.clear()

            def expire_hold(key: ChannelKey, hold_id: str) -> None:
                change = self._holds.expire(key, hold_id, lease.tick.when)
                if change is not None:
                    emit_hold(change)
                due_holds.pop(key, None)

            def expire_apply(key: ChannelKey, apply_step_id: str) -> None:
                self._apply.expire(key, apply_step_id)
                self._apply_deadlines.pop(key, None)
                due_applies.pop(key, None)

            def on_changed_edge(edge) -> None:
                key = (edge.actuator_id, edge.controlled_channel)
                hold_id = due_holds.get(key)
                if hold_id is not None:
                    active = next(
                        (item for item in self._holds.view().entries if item.key == key), None
                    )
                    if active is not None and edge.when >= active.expires_at:
                        expire_hold(key, hold_id)
                apply_id = due_applies.get(key)
                if apply_id is not None and edge.when > self._apply_deadlines.get(key, ""):
                    expire_apply(key, apply_id)
                consumed, confirmed_step, terminal_id = self._apply.observe(edge)
                if terminal_id is not None:
                    self._scheduler.cancel("layer5.pending_apply", terminal_id)
                    self._apply_deadlines.pop(key, None)
                    due_applies.pop(key, None)
                if confirmed_step is not None:
                    self._holds.confirm(confirmed_target(confirmed_step, edge.revision))
                    self._target_anchors[confirmed_step.key] = confirmed_step
                    emit_target(
                        confirmed_step,
                        "complete_observation",
                        observed_when=edge.when,
                        linked_edge_id=edge.edge_id,
                    )
                if consumed:
                    return
                change = self._holds.observe(edge)
                if change is None:
                    return
                emit_hold(change)
                if change.event == "activated":
                    reading = self._clock.read_execution()
                    self._scheduler.register(
                        AtJob(
                            change.entry.hold_id,
                            "layer0.divergence_hold",
                            change.entry.expires_at,
                            "hold_expiry",
                            "elapsed",
                        ),
                        reading,
                        lambda _job: self._hold_deadline(change.entry.key, change.entry.hold_id),
                    )
                else:
                    self._scheduler.cancel("layer0.divergence_hold", change.entry.hold_id)

            def on_observation_lost(actuator_id: str, controlled_channel: str) -> None:
                pending = self._apply.observation_lost((actuator_id, controlled_channel))
                self._apply_deadlines.pop((actuator_id, controlled_channel), None)
                due_applies.pop((actuator_id, controlled_channel), None)
                if pending is not None:
                    self._scheduler.cancel("layer5.pending_apply", pending.step.apply_step_id)
                    emit_target(pending.step, "closed", close_reason="observation_break")
                anchor = self._target_anchors.pop((actuator_id, controlled_channel), None)
                if anchor is not None:
                    emit_target(anchor, "closed", close_reason="observation_break")
                change = self._holds.observation_lost(
                    (actuator_id, controlled_channel), lease.tick.when
                )
                if change is not None:
                    self._scheduler.cancel("layer0.divergence_hold", change.entry.hold_id)
                    emit_hold(change)

            def forward(transition) -> None:
                self._buffer.append(transition)
                batch.admit_state(transition)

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
            intake: CompleteIntakeEvidence | None = None
            dispatch_steps: list[RoutineApplyStep] = []
            authority_revision = self._runtime.reaction_authority_revision
            channel_readers: dict[FactIdentityKey, HAActuatorChannelReader] = {}
            channel_results: list[tuple[str, bool]] = []
            if deadline is None and not self._hass.is_running:
                raise ValueError("HA source health is invalid before intake")
            if deadline is None and any(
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
                        )
                        reader.read(lease.tick.when)
                        channel_key = state_identity_key(
                            actuator_channel_state_claim(actuator, channel).fact_type,
                            actuator.where,
                        )
                        channel_readers[channel_key] = reader
                        channel_results.append(
                            (
                                "actuator:"
                                + actuator.actuator_id
                                + ":"
                                + channel.controlled_channel,
                                reader.available,
                            )
                        )
            for key, hold_id in tuple(due_holds.items()):
                expire_hold(key, hold_id)
            for key, apply_step_id in tuple(due_applies.items()):
                expire_apply(key, apply_step_id)
            for outcome in self._apply.take_outcomes():
                emit_apply_outcome(
                    outcome,
                    actuators=self._preview.registry.actuators,
                    ingress=apply_ingress,
                    correlation_id=lease.state.correlation_id,
                    when=lease.tick.when,
                )
            if deadline is None:
                hold_view = self._holds.view()
                intake = collect_active_intake(
                    cycle_id=lease.state.cycle_id,
                    capture_barrier=lambda: self._runner.capture_after_intake(lease),
                    current_inventory=self._current_inventory,
                    read_sensor=lambda staged: (
                        admissions[staged.sensor_id].accept_reading(lease.state).available
                    ),
                    source_health=lambda: self._hass.is_running,
                    other_binding_ids=self._channel_binding_ids,
                    other_results=tuple(channel_results),
                )
            else:
                hold_view = self._holds.view()
                self._runner.capture_after_intake(lease)
            fusion = self._fusion
            if fusion is not None:
                reading = lease.tick.comparison.execution_clock
                assert reading is not None
                result = fusion.run(
                    lease.state,
                    lease.previous,
                    now_seconds=monotonic(),
                    clock=reading,
                    callback=None if deadline is None else deadline[1],
                    fusion_id=None if deadline is None else deadline[0],
                    baseline_target=baseline_target if deadline is None else None,
                    can_admit_baseline=batch.can_admit_baseline,
                )
                if result.unrepresentable or result.producer_contract_violations:
                    _LOGGER.warning("Heima V3 Fusion diagnostics: %s", result)
            if self._semantic_ports:
                episode_owner = self._casa_episodes
                on_casa_state: Callable[[str, str | None, float | None], None] | None = None
                if episode_owner is not None:
                    semantic_ingress = batch.bind_event_ingress(
                        cycle=lease.state,
                        coordinator=self._coordinator,
                        claims=self._event_claims,
                        buffer=self._event_buffer,
                        continuity=self._continuity,
                        producer_id="layer4.semantic_resolver",
                    )

                    def emit_casa_state(
                        resolver_id: str, value: str | None, confidence: float | None
                    ) -> None:
                        episode_owner.observe(
                            resolver_id,
                            value,
                            confidence,
                            cycle=lease.state,
                            ingress=semantic_ingress,
                        )

                    on_casa_state = emit_casa_state
                resolve_physical_occupancy_cycle(
                    self._preview.semantic,
                    self._coordinator,
                    lease.state,
                    self._semantic_ports,
                    self._forward_fusion,
                    baseline_target=baseline_target if deadline is None else None,
                    can_admit_baseline=batch.can_admit_baseline,
                    on_casa_state=on_casa_state,
                )
            if self._routine_plans:
                assert authority_view is not None
                barrier = self._runner.require_input_barrier(lease)
                lower = {
                    key: current.fact
                    for key in self._layer2_keys
                    if (current := self._coordinator.current(key)) is not None
                }
                semantic = {
                    key: current.fact
                    for key in self._semantic_keys
                    if (current := self._coordinator.current(key)) is not None
                }
                intake_current = []
                for state_key in self._layer2_keys:
                    current = self._coordinator.current(state_key)
                    if (
                        current is not None
                        and current.order.cycle_id == lease.state.cycle_id
                        and current.order.ordinal <= barrier.max_append_ordinal
                    ):
                        intake_current.append(current)
                input_group = tuple(
                    current.fact
                    for current in sorted(intake_current, key=lambda item: item.order.ordinal)
                )
                pairs = tuple(
                    StateTransitionInput(
                        plan.trigger_key,
                        lease.previous.read(plan.trigger_key),
                        semantic[plan.trigger_key],
                    )
                    for plan in self._routine_plans
                    if plan.trigger_key in semantic
                )
                snapshot = freeze_decision_snapshot(
                    barrier=barrier,
                    layer2_fingerprint=self._preview.records[0].ref.definition_fingerprint,
                    semantic_fingerprint=self._preview.semantic.generation_fingerprint,
                    input_fact_group=input_group,
                    current_layer2_facts=lower,
                    semantic_claims=semantic,
                    semantic_episodes=(),
                    state_transition_inputs=pairs,
                    history_view=freeze_history_view(barrier, {}, ()),
                    calendar_view=freeze_calendar_view(
                        barrier, (), CalendarTimeline((), ZoneInfo("UTC"))
                    ),
                    hold_admission_view=hold_view,
                    command_ownership_view=freeze_command_ownership_view(
                        self._preview.records[0].ref.definition_fingerprint,
                        tuple(
                            CommandLease(
                                step.actuator_id,
                                step.controlled_channel,
                                step.reaction_id,
                                step.configuration_generation_id,
                                step.reaction_activation_id,
                                step.snapshot_id,
                            )
                            for step in self._apply.pending_steps()
                        ),
                    ),
                    recovery_view=freeze_recovery_view(
                        RecoveryCycleClassification(
                            "normal" if self._interruption_closed else "startup_recovery",
                            None,
                            False,
                        ),
                        (),
                    ),
                    reaction_authority_view=authority_view,
                )
                evaluations = tuple(
                    evaluate_routine(plan, snapshot) for plan in self._routine_plans
                )
                claims: dict[ChannelKey, int] = {}
                for evaluation in evaluations:
                    if evaluation.outcome == "eligible" and evaluation.mode == "automatic":
                        for member in evaluation.plan.members:
                            key = member.actuator_id, member.controlled_channel
                            claims[key] = claims.get(key, 0) + 1
                conflicts = {key for key, count in claims.items() if count > 1}
                held_keys = {entry.key for entry in snapshot.hold_admission_view.entries}
                for evaluation in evaluations:
                    plan = evaluation.plan
                    activation_id = (
                        sha256(
                            canonical_json_bytes((plan.reaction_id, snapshot.snapshot_id))
                        ).hexdigest()
                        if evaluation.outcome == "eligible"
                        else None
                    )
                    admission = "not_reached"
                    admission_codes: set[str] = set()
                    prepared: list[RoutineApplyStep] = []
                    if evaluation.outcome == "eligible" and evaluation.mode == "automatic":
                        if not self._interruption_closed:
                            admission_codes.add("actuator_state_unconfirmed")
                        if self._light_service is None:
                            admission_codes.add("actuator_capability_unavailable")
                        for member in plan.members:
                            member_key = member.actuator_id, member.controlled_channel
                            actuator = self._preview.registry.actuators.by_id[member.actuator_id]
                            observation = self._normalizer.snapshot(*member_key)
                            if member_key in conflicts:
                                admission_codes.add("command_ownership_unavailable")
                            if member_key in held_keys:
                                admission_codes.add("manual_hold_active")
                            if self._apply.has_pending(member_key):
                                admission_codes.add("command_ownership_unavailable")
                            if observation is None or actuator.hold_duration is None:
                                admission_codes.add("actuator_state_unconfirmed")
                            elif activation_id is not None:
                                prepared.append(
                                    prepare_routine_step(
                                        actuator_id=member.actuator_id,
                                        controlled_channel=member.controlled_channel,
                                        entity_id=actuator.entity_id,
                                        expected_power=member.power,
                                        reaction_id=plan.reaction_id,
                                        configuration_generation_id=evaluation.configuration_generation_id,
                                        reaction_activation_id=activation_id,
                                        snapshot_id=snapshot.snapshot_id,
                                        hold_duration=actuator.hold_duration,
                                        observation=observation,
                                    )
                                )
                        admission = "blocked" if admission_codes else "admitted"
                        if not admission_codes:
                            for step in prepared:
                                previous_anchor = self._target_anchors.pop(step.key, None)
                                if previous_anchor is not None:
                                    emit_target(
                                        previous_anchor,
                                        "closed",
                                        close_reason="superseded_apply",
                                    )
                                self._holds.invalidate(
                                    step.key, lease.tick.when, "expectation_superseded"
                                )
                                if step.observation.facets == step.expected_facets:
                                    emit_target(
                                        step,
                                        "decision",
                                        decision_kind="already_satisfied",
                                    )
                                    emit_target(step, "complete_observation")
                                    self._holds.confirm(
                                        confirmed_target(step, step.observation.revision)
                                    )
                                    self._target_anchors[step.key] = step
                                else:
                                    emit_target(step, "decision", decision_kind="dispatched")
                                    dispatch_steps.append(step)
                    value = {
                        "reaction_id": plan.reaction_id,
                        "reaction_descriptor_id": plan.descriptor_id,
                        "configuration_generation_id": evaluation.configuration_generation_id,
                        "reaction_activation_id": activation_id,
                        "execution_mode": evaluation.mode,
                        "outcome": evaluation.outcome,
                        "evaluation_reason_codes": list(evaluation.evaluation_reason_codes),
                        "suppression_reason_codes": list(evaluation.suppression_reason_codes),
                        "failed_guard_capabilities": list(evaluation.failed_guard_capabilities),
                        "admission": admission,
                        "admission_suppression_codes": sorted(admission_codes),
                    }
                    decision = self._coordinator.accept(
                        lease.state,
                        self._decision_ports[plan.reaction_id],
                        value=value,
                        confidence=1,
                        force_assertion=state_identity_key(
                            self._decision_claims[plan.reaction_id].fact_type, plan.subject
                        )
                        == baseline_target,
                        can_admit_baseline=batch.can_admit_baseline,
                    )
                    if decision is not None:
                        forward(decision)
            if baseline_target is not None and baseline_target not in batch.pending_seed_keys:
                sensor_admission = next(
                    (
                        admissions[sensor.sensor_id]
                        for sensor in self._preview.registry.sensors.sensors
                        if state_identity_key(sensor.fact_type, sensor.where) == baseline_target
                    ),
                    None,
                )
                if sensor_admission is not None:
                    sensor_admission.reassert_baseline(lease.state, batch.can_admit_baseline)
                elif baseline_reader := channel_readers.get(baseline_target):
                    baseline_reader.reassert_baseline(batch.can_admit_baseline)
            completed = self._runner.complete(lease, self._runner.final_state_facts(lease))
        except Exception:
            self._runner.abort(lease)
            self._blocked = True
            raise
        finally:
            self._cycle_batch = None
        self._pending_write = (batch, completed, intake, False)
        if not await self._flush_pending_write():
            return
        for step in dispatch_steps:
            service = self._light_service
            live_observation = self._normalizer.snapshot(*step.key)
            raw = self._hass.states.get(step.entity_id)
            try:
                live_power = extract_light_state_v1(raw)["power"] if raw is not None else None
            except ValueError:
                live_power = None
            if (
                service is None
                or self._runtime.active_composition is not self._preview
                or self._runtime.reaction_authority_revision != authority_revision
                or any(entry.key == step.key for entry in self._holds.view().entries)
                or self._apply.has_pending(step.key)
                or live_observation is None
                or live_observation != step.observation
                or live_power is None
                or ("power", "true" if live_power else "false") not in live_observation.facets
            ):
                self.request_cycle()
                continue
            self._apply.start(step, None)
            reading = self._clock.read_execution()
            due = format_instant(
                parse_instant(reading.cycle_instant)
                + timedelta(seconds=LIGHT_CONFIRMATION_WINDOW.seconds)
            )
            self._apply_deadlines[step.key] = due

            def on_apply_due(_job: AtJob, *, key=step.key, apply_id=step.apply_step_id) -> None:
                self._apply_deadline(key, apply_id)

            self._scheduler.register(
                AtJob(
                    step.apply_step_id,
                    "layer5.pending_apply",
                    due,
                    "physical_confirmation",
                    "elapsed",
                ),
                reading,
                on_apply_due,
            )
            try:
                await service.apply(step)
                self._apply.mark_call_outcome(step.key, True)
            except Exception:
                self._apply.mark_call_outcome(step.key, False)
                _LOGGER.exception(
                    "Heima V3 light service failed; physical confirmation remains pending"
                )
            self.request_cycle()

    async def _flush_pending_write(self) -> bool:
        pending = self._pending_write
        if pending is None:
            return True
        batch, completed, intake, sealed = pending
        host = self._runtime.writer_host
        try:
            while True:
                async with host.exclusive():
                    gap_attempt = self._gaps.dispatch(retry_failed=self._gap_retry_failed)
                    if gap_attempt is None:
                        break
                    try:
                        gap_completion = await host.wait(gap_attempt)
                    except BaseException:
                        gap_completion = await host.wait(gap_attempt)
                        self._gaps.settle(gap_attempt, gap_completion)
                        raise
                    self._gaps.settle(gap_attempt, gap_completion)
                    if gap_completion.error is not None:
                        self._gap_retry_failed = True
                        _LOGGER.error("Heima V3 clock gap boundary remains pending")
                        self._schedule_retry()
                        return False
                    self._gap_retry_failed = False
            if not sealed:
                batch.seal(completed, completed_at=self._clock.read_execution().cycle_instant)
                self._pending_write = (batch, completed, intake, True)
            async with host.exclusive():
                attempt = batch.dispatch(retry_failed=self._batch_retry_failed)
                try:
                    completion = await host.wait(attempt)
                except BaseException:
                    completion = await host.wait(attempt)
                    batch.settle(attempt, completion)
                    raise
                batch.settle(attempt, completion)
                if completion.error is not None:
                    self._batch_retry_failed = True
                    _LOGGER.error("Heima V3 active batch remains pending")
                    self._schedule_retry()
                    return False
                self._batch_retry_failed = False
            self._pending_write = None
            await self._after_committed_batch(batch, intake)
            return True
        except BaseException:
            self._blocked = True
            raise

    async def _after_committed_batch(
        self, batch: ActiveCycleQueueOwner, intake: CompleteIntakeEvidence | None
    ) -> None:
        current_loss = self._queue.global_loss
        if current_loss is not None and current_loss is not self._baseline_loss:
            self._baseline_loss = current_loss
            self._baseline_epoch_id = self._epoch_id
            self._seeded_keys.clear()
        else:
            self._seeded_keys.update(batch.seeded_keys)
        if intake is not None and batch.marker_retained:
            self._last_complete_intake = intake
        if intake is not None and batch.marker_retained and not self._interruption_closed:
            if self._closing_intake is None:
                self._closing_intake = intake
            try:
                await self._runtime.close_interruption(self._closing_intake)
            except Exception:
                _LOGGER.exception("Heima V3 process interruption closure pending")
            else:
                self._interruption_closed = True
        if intake is not None and batch.marker_retained:
            loss = self._queue.global_loss
            snapshot = batch.append_snapshot
            if (
                loss is not None
                and self._queue.pending_global_loss is None
                and snapshot is not None
                and intake.barrier.cycle_id > loss.invalidation_order.cycle_id
            ):
                self._global_closure = GlobalClosureSequence(
                    self._queue,
                    epoch_id=self._epoch_id,
                    expected_loss=loss,
                    intake=intake,
                    snapshot=snapshot,
                    accounting_run_id=self._run_id,
                    previously_accounted_through=self._accounting.retired_through,
                    inventory_complete=True,
                    producer_blocked_at=None,
                )
                await self._try_global_close()

    async def aclose(self) -> None:
        self._closed = True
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
