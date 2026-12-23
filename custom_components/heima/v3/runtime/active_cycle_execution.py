"""Run one staged generation through intake, decision, apply, and persistence."""

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from time import monotonic
from typing import Protocol, cast
from uuid import uuid4
from zoneinfo import ZoneInfo

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import (
    ControlActor,
    FactSource,
    UserActor,
    control_actor_for_user,
)
from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.location import Location, location_key_json
from ..contracts.recovery_view import RecoveryCycleClassification, freeze_recovery_view
from ..contracts.timing import AtJob, Window
from ..storage.accounting_inventory import AccountingInventory
from ..storage.active_cycle_queue_owner import ActiveCycleQueueOwner
from ..storage.clock_gap_owner import ClockGapOwner
from ..storage.global_closure_sequence import GlobalClosureSequence
from .active_cycle_configuration import ActiveCycleConfiguration
from .active_cycle_persistence import ActiveCyclePersistenceOwner
from .active_intake import collect_active_intake
from .actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    NormalizedActuatorObservationEdge,
)
from .apply_outcome_event import emit_apply_outcome
from .calendar_timeline import CalendarTimeline
from .change_set_preview import ChangeSetPreview
from .committed_state_observers import CommittedStateObservers
from .core_formula_bootstrap import build_core_formula_registry
from .cycle_runner import CycleLease, Layer01CycleRunner
from .divergence_hold import (
    ChannelKey,
    ConfirmedChannelTarget,
    DivergenceHoldManager,
    HoldAdmissionView,
    HoldTransition,
)
from .divergence_hold_event import emit_hold_transition
from .event_buffer import EventOccurrenceBuffer
from .event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from .event_cycle_ingress import EventCycleIngress
from .fact_retry_queue import FactRetryQueue
from .frozen_calendar_view import freeze_calendar_view
from .frozen_history_view import freeze_history_view
from .fusion_cycle import FusionCycleOwner
from .fusion_stability import FusionDeadline
from .fusion_step import InputProducer
from .history_view_requirement_staging import EventBufferStream
from .in_process_continuity import InProcessContinuity
from .intake_evidence import CompleteIntakeEvidence
from .light_state_translation import light_delay_permission, translate_light_state
from .pending_facts import PreparedPendingFact
from .previous_cycle import PreviousCycleOwner
from .producer_staging import StaticStateClaim
from .queue_loss import GlobalQueueLoss, LossStreamBinding
from .reaction_authority import FrozenReactionAuthorityView
from .read_binding_inventory import StagedReadBindingInventory, StagedSensorRead
from .retry_queue_policy import RetryQueueBudget, retry_queue_budget
from .routine_apply import (
    LIGHT_CONFIRMATION_WINDOW,
    HeimaCallCheck,
    RoutineApplyOwner,
    RoutineApplyStep,
    confirmed_target,
    prepare_routine_step,
)
from .routine_continuation import RoutineContinuationOwner
from .routine_decision import (
    CommandLease,
    DecisionSnapshot,
    RoutineEvaluation,
    RoutinePlan,
    StateTransitionInput,
    action_guard_facts,
    evaluate_routine,
    failed_action_guards,
    freeze_command_ownership_view,
    freeze_decision_snapshot,
)
from .routine_delay import RoutineDelayOwner
from .semantic_casa_transition_cycle import CasaTransitionEpisodeOwner
from .semantic_occupancy_cycle import resolve_physical_occupancy_cycle
from .state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    CompletedCycleBoundary,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from .state_buffer import StateTransitionBuffer
from .state_producers import FixedSourceStateProducer, PreparedStateProducerGeneration
from .target_lifecycle_event import emit_target_lifecycle
from .timing import AtJobScheduler

_LOGGER = logging.getLogger(__name__)


def _keeps_continuation_open(
    evaluation: RoutineEvaluation, admission: str, admission_codes: set[str]
) -> bool:
    return (
        evaluation.triggered
        and evaluation.mode == "automatic"
        and (
            evaluation.outcome == "guards_unsatisfied"
            or (
                evaluation.outcome == "abstained"
                and "missing_required_input" in evaluation.suppression_reason_codes
            )
            or (
                evaluation.outcome == "eligible"
                and admission == "blocked"
                and admission_codes == {"action_guard_active"}
            )
        )
    )


class ActiveCycleAuthorityPort(Protocol):
    @property
    def active_composition(self) -> ChangeSetPreview | None: ...

    @property
    def reaction_authority_revision(self) -> int: ...

    async def frozen_reaction_authority(self) -> FrozenReactionAuthorityView: ...


@dataclass(frozen=True, slots=True)
class ActiveCycleReadBindings:
    read_sensor: Callable[[StagedSensorRead], bool]
    channel_results: tuple[tuple[str, bool], ...]
    reassert_baseline: Callable[
        [FactIdentityKey, StateCycleContext, Callable[[HouseFact, AppendOrder], bool]],
        None,
    ]


class LightApplyPort(Protocol):
    async def apply(self, step: RoutineApplyStep) -> HeimaCallCheck: ...


@dataclass(slots=True)
class _CycleContext:
    lease: CycleLease
    batch: ActiveCycleQueueOwner
    authority_view: FrozenReactionAuthorityView | None
    baseline_target: FactIdentityKey | None
    authority_revision: int
    emit_target: Callable[..., None]
    emit_hold: Callable[[HoldTransition], None]
    apply_ingress: EventCycleIngress
    due_holds: dict[ChannelKey, str]
    due_applies: dict[ChannelKey, str]
    dispatch_steps: list[RoutineApplyStep]


@dataclass(frozen=True, slots=True)
class _IntakePhaseResult:
    reads: ActiveCycleReadBindings
    intake: CompleteIntakeEvidence | None
    hold_view: HoldAdmissionView


@dataclass(frozen=True, slots=True)
class PendingTerminal:
    key: FactIdentityKey
    source: FactSource
    binding: LossStreamBinding


class ActiveCycleExecutionOwner(ActiveCyclePersistenceOwner, ABC):
    """Own non-HA cycle ordering and admission using explicit read/apply ports."""

    _authority_source: ActiveCycleAuthorityPort
    _preview: ChangeSetPreview
    _routine_plans: tuple[RoutinePlan, ...]
    _runner: Layer01CycleRunner
    _bindings: tuple[LossStreamBinding, ...]
    _event_claims: EventClaimAdmission
    _event_buffer: EventOccurrenceBuffer
    _continuity: InProcessContinuity
    _coordinator: StateAcceptanceCoordinator
    _actuator_generation_fingerprint: str
    _holds: DivergenceHoldManager
    _target_anchors: dict[ChannelKey, RoutineApplyStep]
    _scheduler: AtJobScheduler
    _apply: RoutineApplyOwner
    _apply_deadlines: dict[ChannelKey, str]
    _apply_due: list[tuple[ChannelKey, str]]
    _hold_due: list[tuple[ChannelKey, str]]
    _normalizer: ActuatorObservationEdgeNormalizer
    _channel_binding_ids: tuple[str, ...]
    _fusion: FusionCycleOwner | None
    _semantic_ports: dict[tuple[str, Location], FixedSourceStateProducer]
    _decision_ports: dict[str, FixedSourceStateProducer]
    _casa_episodes: CasaTransitionEpisodeOwner | None
    _light_service: LightApplyPort | None
    _routine_delay: RoutineDelayOwner
    _routine_continuation: RoutineContinuationOwner
    _decision_claims: dict[str, StaticStateClaim]
    _layer2_keys: tuple[FactIdentityKey, ...]
    _semantic_keys: tuple[FactIdentityKey, ...]
    _pending_force_channels: frozenset[FactIdentityKey]
    _pending_force_fusions: frozenset[str]
    _pending_initial_unavailable_presence: bool
    _pending_initial_unavailable_casa: bool
    _pending_terminals: tuple[PendingTerminal, ...]
    _active_state_horizons: dict[FactIdentityKey, Window]
    _closed: bool

    @property
    def hold_audit_blocked_at(self) -> EvidenceInstant | None:
        return self._hold_audit_blocked_at

    @property
    def hold_audit_gap_streams(self) -> frozenset[EventBufferStream]:
        return frozenset(self._hold_audit_gap_streams)

    @staticmethod
    def _state_horizons(
        config: ActiveCycleConfiguration,
    ) -> dict[FactIdentityKey, Window]:
        return (
            {
                state_identity_key(sensor.fact_type, sensor.where): Window(900)
                for sensor in config.sensors
            }
            | {
                state_identity_key(claim.fact_type, claim.where): Window(900)
                for claim in config.channel_claims
            }
            | (
                {
                    state_identity_key(
                        config.initial_presence_claim.fact_type,
                        config.initial_presence_claim.where,
                    ): Window(900)
                }
                if config.initial_presence_claim is not None
                else {}
            )
            | (
                {
                    state_identity_key(
                        config.initial_casa_claim.fact_type,
                        config.initial_casa_claim.where,
                    ): Window(900)
                }
                if config.initial_casa_claim is not None
                else {}
            )
            | {
                state_identity_key(rule.produces, rule.where): Window(900)
                for rule in config.fusion_rules
            }
            | {
                state_identity_key(node.output.fact_type, node.output.where): Window(900)
                for node in config.semantic_nodes
            }
            | {key: Window(900) for key in config.decision_keys}
        )

    @staticmethod
    def _event_horizons(
        config: ActiveCycleConfiguration,
    ) -> dict[EventBufferStream, Window]:
        return {stream: Window(900) for stream in config.event_streams}

    @staticmethod
    def _channels(config: ActiveCycleConfiguration) -> frozenset[ChannelKey]:
        return frozenset(
            (actuator.actuator_id, channel.controlled_channel)
            for actuator in config.actuators
            for channel in actuator.channels
        )

    @staticmethod
    def _actuator_fingerprint(preview: ChangeSetPreview) -> str:
        return sha256(
            canonical_json_bytes(
                tuple(sorted(preview.registry.actuators.semantic_fingerprints.items()))
            )
        ).hexdigest()

    def _configure_cycle_fields(self, config: ActiveCycleConfiguration) -> None:
        self._routine_plans = config.routine_plans
        self._decision_claims = config.decision_claims
        self._decision_keys = config.decision_keys
        self._semantic_keys = config.semantic_keys
        self._layer2_keys = config.layer2_keys
        self._channel_binding_ids = config.channel_binding_ids
        self._baseline_keys = config.baseline_keys
        self._inventory = config.inventory
        self._active_state_horizons = self._state_horizons(config)
        self._bindings = tuple(
            dict.fromkeys((*config.bindings, *(item.binding for item in self._pending_terminals)))
        )

    def _reconfigure_cycle_state(self, config: ActiveCycleConfiguration) -> None:
        self._configure_cycle_fields(config)
        self._queue.reconfigure(self._bindings)
        self._buffer.reconfigure(self._active_state_horizons)
        if self._pending_terminals:
            self._buffer.reconfigure(
                self._active_state_horizons
                | {item.key: Window(900) for item in self._pending_terminals}
            )
        self._event_buffer.reconfigure(self._event_horizons(config))
        self._continuity.reconfigure(
            config.event_streams,
            generation_id=self._preview.producers.manifest.composed_generation_id,
        )
        self._actuator_generation_fingerprint = self._actuator_fingerprint(self._preview)
        self._holds.reconfigure(self._channels(config), self._actuator_generation_fingerprint)
        self._event_claims = EventClaimAdmission(
            self._preview.producers.composition, self._event_diagnostics
        )
        self._bind_cycle_ports(config)

    def _bind_cycle_ports(self, config: ActiveCycleConfiguration) -> None:
        self._semantic_ports = {
            (node.output.fact_type, node.output.where): self._preview.producers.bind(
                node.output, self._read_active
            )
            for node in config.semantic_nodes
        }
        self._decision_ports = {
            reaction_id: self._preview.producers.bind(claim, self._read_active)
            for reaction_id, claim in self._decision_claims.items()
        }

    @abstractmethod
    def _finish_clock(self, tick) -> None: ...

    @abstractmethod
    def _request_deadline(self, fusion_id: str, deadline: FusionDeadline) -> None: ...

    @abstractmethod
    def _source_healthy(self) -> bool: ...
    @abstractmethod
    def _live_power(self, step: RoutineApplyStep) -> bool | None: ...
    @abstractmethod
    def _read_active(self) -> PreparedStateProducerGeneration | None: ...
    @abstractmethod
    def _current_inventory(self) -> StagedReadBindingInventory: ...
    @abstractmethod
    def _hold_deadline(self, key: ChannelKey, hold_id: str) -> None: ...
    @abstractmethod
    def _apply_deadline(self, key: ChannelKey, apply_step_id: str) -> None: ...
    @abstractmethod
    def request_cycle(self) -> None: ...

    def _record_manual_ingress_failure(self, apply_step_id: str, when: EvidenceInstant) -> None:
        self._event_diagnostics.record(
            producer_id="layer0.manual_control_ingress",
            code="call_service_not_observed",
            offending_ref=apply_step_id,
            when=when,
        )

    @abstractmethod
    def _read_cycle_inputs(
        self,
        lease: CycleLease,
        batch: ActiveCycleQueueOwner,
        on_changed_edge: Callable[[NormalizedActuatorObservationEdge, UserActor | None], None],
        on_observation_lost: Callable[[str, str], None],
        forward: Callable[[AcceptedStateTransition], None],
        *,
        read_actuators: bool,
    ) -> ActiveCycleReadBindings: ...

    def _record_discarded_hold_fact(self, item: PreparedPendingFact) -> None:
        if item.fact.fact_type != "manual_hold.lifecycle":
            return
        value = cast(Mapping[str, str], item.fact.value)
        key: ChannelKey = value["actuator_id"], value["controlled_channel"]
        operation_id = value["operation_id"]
        if self._holds.last_operation_id(key) == operation_id:
            self._hold_audit_discards[key] = operation_id

    def _initialize_cycle_state(
        self,
        config: ActiveCycleConfiguration,
        open_global_epoch: tuple[str, GlobalQueueLoss] | None,
        latest_global_epoch: tuple[str, GlobalQueueLoss] | None,
        current_baseline_identity_keys: frozenset[tuple[str, str]],
    ) -> None:
        event_streams = config.event_streams
        self._configure_cycle_fields(config)
        self._retry_queue_budget: RetryQueueBudget = retry_queue_budget(None)
        self._queue = FactRetryQueue(
            self._bindings,
            capacity_bytes=self._retry_queue_budget.capacity_bytes,
            on_discard=self._record_discarded_hold_fact,
            acknowledged_global_loss=(
                open_global_epoch[1] if open_global_epoch is not None else None
            ),
        )
        self._buffer = StateTransitionBuffer(
            self._active_state_horizons
            | {item.key: Window(900) for item in self._pending_terminals}
        )
        self._event_buffer = EventOccurrenceBuffer(self._event_horizons(config))
        self._continuity = InProcessContinuity(
            event_streams,
            generation_id=self._preview.producers.manifest.composed_generation_id,
        )
        self._hold_audit_blocked_at: EvidenceInstant | None = None
        self._hold_audit_failures: dict[ChannelKey, str] = {}
        self._hold_audit_discards: dict[ChannelKey, str] = {}
        self._hold_audit_gap_streams: set[EventBufferStream] = set()
        self._event_diagnostics = ProducerDiagnosticLedger()
        self._event_claims = EventClaimAdmission(
            self._preview.producers.composition, self._event_diagnostics
        )
        self._normalizer = ActuatorObservationEdgeNormalizer()
        self._actuator_generation_fingerprint = self._actuator_fingerprint(self._preview)
        self._holds = DivergenceHoldManager(
            self._channels(config),
            self._actuator_generation_fingerprint,
        )
        self._hold_due: list[tuple[ChannelKey, str]] = []
        self._apply = RoutineApplyOwner()
        self._apply_due: list[tuple[ChannelKey, str]] = []
        self._apply_deadlines: dict[ChannelKey, str] = {}
        self._target_anchors: dict[ChannelKey, RoutineApplyStep] = {}
        self._accounting = AccountingInventory()
        self._run_id = uuid4().hex
        self._epoch_number = 1
        self._epoch_id = (
            open_global_epoch[0] if open_global_epoch is not None else self._run_id + "-overflow-1"
        )
        self._baseline_epoch_id = (
            latest_global_epoch[0] if latest_global_epoch is not None else None
        )
        self._baseline_loss: GlobalQueueLoss | None = (
            latest_global_epoch[1] if latest_global_epoch is not None else None
        )
        self._seeded_keys: set[FactIdentityKey] = {
            key
            for key in self._baseline_keys
            if (key.fact_type, location_key_json(key.where)) in current_baseline_identity_keys
        }
        self._seed_cursor = 0
        self._global_closure: GlobalClosureSequence | None = None
        self._global_closure_failed = False
        self._gaps = ClockGapOwner(self._run_id, self._accounting, self._writer_host)
        self._pending = False
        self._blocked = False
        self._closed = False
        self._closing_intake: CompleteIntakeEvidence | None = None
        self._interruption_closed = False
        self._last_complete_intake: CompleteIntakeEvidence | None = None
        self._pending_writes: list[
            tuple[
                ActiveCycleQueueOwner,
                CompletedCycleBoundary,
                CompleteIntakeEvidence | None,
            ]
        ] = []
        self._gap_retry_failed = False
        self._batch_retry_failed = False

    def _initialize_cycle_execution(
        self,
        config: ActiveCycleConfiguration,
        durable_clock_floor: EvidenceInstant | None,
        durable_cycle_id_floor: int,
    ) -> None:
        self._coordinator = StateAcceptanceCoordinator(
            self._read_active,
            lambda errors: _LOGGER.warning("Heima V3 state admission diagnostics: %s", errors),
            last_cycle_when=durable_clock_floor,
            last_cycle_id=durable_cycle_id_floor,
        )
        self.committed_states = CommittedStateObservers()
        self._previous_cycle = PreviousCycleOwner(self._previous_keys(config))
        self._runner = self._new_runner()
        self._cycle_batch: ActiveCycleQueueOwner | None = None
        self._deadlines: list[tuple[str, FusionDeadline]] = []
        self._fusion: FusionCycleOwner | None = None
        self._bind_cycle_ports(config)
        self._routine_delay = RoutineDelayOwner(
            self._scheduler, self._clock.read_execution, self.request_cycle
        )
        self._routine_continuation = RoutineContinuationOwner()
        self._casa_episodes = self._new_casa_episodes()
        self._initialize_fusion(config)

    @staticmethod
    def _previous_keys(config: ActiveCycleConfiguration) -> tuple[FactIdentityKey, ...]:
        return tuple(
            dict.fromkeys(
                [
                    *(
                        state_identity_key(rule.produces, rule.where)
                        for rule in config.fusion_rules
                        if any(ref.previous_cycle for ref in rule.inputs)
                    ),
                    *(plan.trigger_key for plan in config.routine_plans),
                ]
            )
        )

    def _new_runner(self) -> Layer01CycleRunner:
        return Layer01CycleRunner(
            self._clock,
            self._coordinator,
            self._previous_cycle,
            self._finish_clock,
        )

    def _new_casa_episodes(self) -> CasaTransitionEpisodeOwner | None:
        return (
            CasaTransitionEpisodeOwner(self._preview.semantic)
            if self._preview.semantic.transition_adapters
            else None
        )

    def _initialize_fusion(self, config: ActiveCycleConfiguration) -> None:
        sensors = config.sensors
        fusion_rules = config.fusion_rules
        if fusion_rules:
            input_ports: dict[tuple[str, Location], InputProducer] = {
                (sensor.fact_type, sensor.where): self._preview.producers.bind(
                    StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry"),
                    self._read_active,
                )
                for sensor in sensors
            }
            output_ports = {
                rule.fusion_id: self._preview.producers.bind_variable(
                    StaticStateClaim(rule.produces, rule.where, "layer2.registry"),
                    self._read_active,
                )
                for rule in fusion_rules
            }
            input_ports.update(
                {(rule.produces, rule.where): output_ports[rule.fusion_id] for rule in fusion_rules}
            )
            self._fusion = FusionCycleOwner(
                self._preview.registry.fusions,
                states=self._coordinator,
                scheduler=self._scheduler,
                input_producers=input_ports,
                output_producers=output_ports,
                formulas=build_core_formula_registry(),
                forward=self._forward_fusion,
                on_deadline=self._request_deadline,
            )

    def hold_admission_view(self) -> HoldAdmissionView:
        """Freeze live hold admission before the decision barrier."""
        return self._holds.view()

    def confirm_reaction_target(self, target: ConfirmedChannelTarget) -> None:
        """Install an I4f physically confirmed current-generation target."""
        self._holds.confirm(target)

    async def _run_once_locked(self, *, deadline: tuple[str, FusionDeadline] | None = None) -> None:
        if self._closed or self._blocked:
            raise RuntimeError("Active Sensor cycle is closed or blocked")
        lease, batch, authority_view, baseline_target = await self._begin_cycle(deadline)
        try:
            emit_target, emit_hold, apply_ingress = self._bind_cycle_events(lease, batch)
            if self._notification_pairs is not None:

                def notification_ingress(producer_id: str):
                    return batch.bind_event_ingress(
                        cycle=lease.state,
                        coordinator=self._coordinator,
                        claims=self._event_claims,
                        buffer=self._event_buffer,
                        continuity=self._continuity,
                        producer_id=producer_id,
                    )

                self._notification_pairs.admit_pending(
                    lease.state, self._coordinator, notification_ingress
                )
            ctx = _CycleContext(
                lease,
                batch,
                authority_view,
                baseline_target,
                self._authority_source.reaction_authority_revision,
                emit_target,
                emit_hold,
                apply_ingress,
                {},
                {},
                [],
            )
            emitted_terminals = bool(self._pending_terminals)
            if emitted_terminals:
                for terminal in self._pending_terminals:
                    self._forward_cycle_state(
                        ctx,
                        self._coordinator.accept_terminal(
                            lease.state, terminal.key, terminal.source
                        ),
                    )
                self._pending_terminals = ()
            self._reconcile_authority(ctx)
            intake = self._intake_phase(ctx, deadline)
            self._fusion_phase(ctx, deadline)
            self._semantic_phase(ctx, deadline)
            self._decision_phase(ctx, intake.hold_view)
            if deadline is None and self._pending_force_channels:
                for key in self._pending_force_channels:
                    current = self._coordinator.current(key)
                    if current is None or current.order.cycle_id != lease.state.cycle_id:
                        intake.reads.reassert_baseline(key, lease.state, batch.can_admit_baseline)
                self._pending_force_channels = frozenset()
            if baseline_target is not None and baseline_target not in batch.pending_seed_keys:
                claim = self._preview.registry.person_producers.initial_unavailable_claim
                casa_claim = self._preview.registry.fusions.initial_casa_unavailable_claim
                if claim is None or baseline_target != state_identity_key(
                    claim.fact_type, claim.where
                ):
                    claim = casa_claim
                if claim is not None and baseline_target == state_identity_key(
                    claim.fact_type, claim.where
                ):
                    transition = self._coordinator.accept(
                        lease.state,
                        self._preview.producers.bind(claim, self._read_active),
                        value=None,
                        confidence=None,
                        available=False,
                        force_assertion=True,
                        can_admit_baseline=batch.can_admit_baseline,
                    )
                    if transition is not None:
                        self._forward_cycle_state(ctx, transition)
                else:
                    intake.reads.reassert_baseline(
                        baseline_target, lease.state, batch.can_admit_baseline
                    )
            completed = self._runner.complete(lease, self._runner.final_state_facts(lease))
            if emitted_terminals:
                self._buffer.reconfigure(self._active_state_horizons)
            self.committed_states.publish(completed.input_barrier.when, self._coordinator.current)
        except Exception:
            self._runner.abort(lease)
            self._blocked = True
            raise
        finally:
            self._cycle_batch = None
        await self._apply_phase(ctx)
        await self._persistence_phase(ctx, completed, intake.intake)

    async def _begin_cycle(
        self, deadline: tuple[str, FusionDeadline] | None
    ) -> tuple[
        CycleLease,
        ActiveCycleQueueOwner,
        FrozenReactionAuthorityView | None,
        FactIdentityKey | None,
    ]:

        authority_view = (
            await self._authority_source.frozen_reaction_authority()
            if self._routine_plans
            else None
        )
        baseline_target = self._next_baseline_target() if deadline is None else None
        lease = self._runner.begin("ha-cycle-" + uuid4().hex)
        batch = ActiveCycleQueueOwner(
            self._queue,
            self._accounting,
            self._writer_host,
            self._bindings,
            run_id=self._run_id,
            cycle_id=lease.state.cycle_id,
            epoch_id=self._epoch_id,
            baseline_epoch_id=self._baseline_epoch_id,
            baseline_loss=self._baseline_loss,
            pending_baseline_keys=frozenset(
                key
                for key in self._baseline_keys
                if key not in self._seeded_keys
                and all(key not in owner.pending_seed_keys for owner, _, _ in self._pending_writes)
            ),
            prior_owner=lambda cycle_id: next(
                (owner for owner, _, _ in self._pending_writes if owner.cycle_id == cycle_id),
                None,
            ),
        )
        self._cycle_batch = batch
        return lease, batch, authority_view, baseline_target

    def _bind_cycle_events(
        self, lease: CycleLease, batch: ActiveCycleQueueOwner
    ) -> tuple[Callable[..., None], Callable[[HoldTransition], None], EventCycleIngress]:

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
            self._hold_audit_discards.pop(change.entry.key, None)
            admitted = emit_hold_transition(
                change,
                actuators=self._preview.registry.actuators,
                ingress=hold_ingress,
                diagnostics=self._event_diagnostics,
                correlation_id=lease.state.correlation_id,
                actuator_generation_fingerprint=self._actuator_generation_fingerprint,
            )
            if not admitted:
                when = change.observed_at
                if self._hold_audit_blocked_at is None or when < self._hold_audit_blocked_at:
                    self._hold_audit_blocked_at = when
                self._hold_audit_failures[change.entry.key] = change.operation_id
                actuator = self._preview.registry.actuators.by_id[change.target.actuator_id]
                stream = EventBufferStream("manual_hold.lifecycle", actuator.where)
                if stream not in self._hold_audit_gap_streams:
                    self._continuity.open_gap(
                        f"hold-audit:{change.operation_id}",
                        when,
                        "required_stream_unavailable",
                        stream=stream,
                    )
                    self._hold_audit_gap_streams.add(stream)

        return emit_target, emit_hold, apply_ingress

    def _reconcile_authority(self, ctx: _CycleContext) -> None:
        authority_view = ctx.authority_view
        lease = ctx.lease
        emit_target = ctx.emit_target
        emit_hold = ctx.emit_hold
        if authority_view is not None:
            modes = {
                reaction_id: (generation_id, mode)
                for reaction_id, generation_id, mode in authority_view.active_modes
            }
            automatic_pairs = frozenset(
                (reaction_id, generation_id)
                for reaction_id, (generation_id, mode) in modes.items()
                if mode == "automatic"
            )
            self._routine_delay.retain_automatic(automatic_pairs)
            self._routine_continuation.retain_automatic(automatic_pairs)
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

    def _expire_hold(self, ctx: _CycleContext, key: ChannelKey, hold_id: str) -> None:
        change = self._holds.expire(key, hold_id, ctx.lease.tick.when)
        if change is not None:
            ctx.emit_hold(change)
        ctx.due_holds.pop(key, None)

    def _expire_apply(self, ctx: _CycleContext, key: ChannelKey, apply_step_id: str) -> None:
        self._apply.expire(key, apply_step_id)
        self._apply_deadlines.pop(key, None)
        ctx.due_applies.pop(key, None)

    def _on_changed_edge(
        self,
        ctx: _CycleContext,
        edge: NormalizedActuatorObservationEdge,
        user_actor: UserActor | None,
    ) -> None:

        key = (edge.actuator_id, edge.controlled_channel)
        hold_id = ctx.due_holds.get(key)
        if hold_id is not None:
            active = next((item for item in self._holds.view().entries if item.key == key), None)
            if active is not None and edge.when >= active.expires_at:
                self._expire_hold(ctx, key, hold_id)
        apply_id = ctx.due_applies.get(key)
        if apply_id is not None and edge.when > self._apply_deadlines.get(key, ""):
            self._expire_apply(ctx, key, apply_id)
        consumed, confirmed_step, terminal_id = self._apply.observe(edge)
        if terminal_id is not None:
            self._scheduler.cancel("layer5.pending_apply", terminal_id)
            self._apply_deadlines.pop(key, None)
            ctx.due_applies.pop(key, None)
        if confirmed_step is not None:
            self._holds.confirm(confirmed_target(confirmed_step, edge.revision))
            self._target_anchors[confirmed_step.key] = confirmed_step
            ctx.emit_target(
                confirmed_step,
                "complete_observation",
                observed_when=edge.when,
                linked_edge_id=edge.edge_id,
            )
        if consumed:
            return
        if edge.origin != "heima":
            self._routine_continuation.retire_channel(key, self._routine_plans)
        manual_actor: ControlActor | None = None
        if edge.origin == "manual":
            if edge.origin_proof == "approved_physical_control":
                manual_actor = "physical"
            else:
                if user_actor is None:
                    raise RuntimeError("Direct manual hold edge lost its authenticated actor")
                manual_actor = control_actor_for_user(user_actor)
        change = self._holds.observe(edge, manual_actor=manual_actor)
        if change is None:
            return
        ctx.emit_hold(change)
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

    def _on_observation_lost(
        self, ctx: _CycleContext, actuator_id: str, controlled_channel: str
    ) -> None:

        pending = self._apply.observation_lost((actuator_id, controlled_channel))
        self._apply_deadlines.pop((actuator_id, controlled_channel), None)
        ctx.due_applies.pop((actuator_id, controlled_channel), None)
        if pending is not None:
            self._scheduler.cancel("layer5.pending_apply", pending.step.apply_step_id)
            ctx.emit_target(pending.step, "closed", close_reason="observation_break")
        anchor = self._target_anchors.pop((actuator_id, controlled_channel), None)
        if anchor is not None:
            ctx.emit_target(anchor, "closed", close_reason="observation_break")
        change = self._holds.observation_lost(
            (actuator_id, controlled_channel), ctx.lease.tick.when
        )
        if change is not None:
            self._scheduler.cancel("layer0.divergence_hold", change.entry.hold_id)
            ctx.emit_hold(change)

    def _forward_cycle_state(self, ctx: _CycleContext, transition: AcceptedStateTransition) -> None:
        self._buffer.append(transition)
        ctx.batch.admit_state(transition)

    def _intake_phase(
        self, ctx: _CycleContext, deadline: tuple[str, FusionDeadline] | None
    ) -> _IntakePhaseResult:
        lease = ctx.lease
        batch = ctx.batch
        due_holds = ctx.due_holds = dict(self._hold_due)
        self._hold_due.clear()
        due_applies = ctx.due_applies = dict(self._apply_due)
        self._apply_due.clear()
        apply_ingress = ctx.apply_ingress
        intake: CompleteIntakeEvidence | None = None
        if deadline is None and not self._source_healthy():
            raise ValueError("HA source health is invalid before intake")
        reads = self._read_cycle_inputs(
            lease,
            batch,
            lambda edge, user_actor: self._on_changed_edge(ctx, edge, user_actor),
            lambda actuator_id, channel: self._on_observation_lost(ctx, actuator_id, channel),
            lambda transition: self._forward_cycle_state(ctx, transition),
            read_actuators=deadline is None,
        )
        for key, hold_id in tuple(due_holds.items()):
            self._expire_hold(ctx, key, hold_id)
        for key, apply_step_id in tuple(due_applies.items()):
            self._expire_apply(ctx, key, apply_step_id)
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
                read_sensor=reads.read_sensor,
                source_health=self._source_healthy,
                other_binding_ids=self._channel_binding_ids,
                other_results=reads.channel_results,
            )
        else:
            hold_view = self._holds.view()
            self._runner.capture_after_intake(lease)
        return _IntakePhaseResult(reads, intake, hold_view)

    def _fusion_phase(
        self, ctx: _CycleContext, deadline: tuple[str, FusionDeadline] | None
    ) -> None:
        lease = ctx.lease
        batch = ctx.batch
        baseline_target = ctx.baseline_target
        if deadline is None and self._pending_initial_unavailable_presence:
            claim = self._preview.registry.person_producers.initial_unavailable_claim
            if claim is not None:
                port = self._preview.producers.bind(claim, self._read_active)
                transition = self._coordinator.accept(
                    lease.state, port, value=None, confidence=None, available=False
                )
                if transition is not None:
                    self._forward_cycle_state(ctx, transition)
                _LOGGER.warning(
                    "Heima V3 Person diagnostics: no_tracked_resident %s",
                    self._preview.registry.person_producers.untracked_resident_ids,
                )
            self._pending_initial_unavailable_presence = False
        if deadline is None and self._pending_initial_unavailable_casa:
            claim = self._preview.registry.fusions.initial_casa_unavailable_claim
            if claim is not None:
                port = self._preview.producers.bind(claim, self._read_active)
                transition = self._coordinator.accept(
                    lease.state, port, value=None, confidence=None, available=False
                )
                if transition is not None:
                    self._forward_cycle_state(ctx, transition)
            if self._preview.registry.fusions.casa_diagnostics:
                _LOGGER.warning(
                    "Heima V3 casa occupancy diagnostics: %s",
                    self._preview.registry.fusions.casa_diagnostics,
                )
            self._pending_initial_unavailable_casa = False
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
                force_reassert=self._pending_force_fusions if deadline is None else frozenset(),
            )
            if deadline is None:
                self._pending_force_fusions = frozenset()
            if result.unrepresentable or result.producer_contract_violations:
                _LOGGER.warning("Heima V3 Fusion diagnostics: %s", result)

    def _semantic_phase(
        self, ctx: _CycleContext, deadline: tuple[str, FusionDeadline] | None
    ) -> None:
        lease = ctx.lease
        batch = ctx.batch
        baseline_target = ctx.baseline_target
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

    def _decision_snapshot(
        self, ctx: _CycleContext, hold_view: HoldAdmissionView
    ) -> DecisionSnapshot:
        lease = ctx.lease
        authority_view = ctx.authority_view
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
            current.fact for current in sorted(intake_current, key=lambda item: item.order.ordinal)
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
            calendar_view=freeze_calendar_view(barrier, (), CalendarTimeline((), ZoneInfo("UTC"))),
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
        return snapshot

    def _decision_phase(self, ctx: _CycleContext, hold_view: HoldAdmissionView) -> None:
        if not self._routine_plans:
            return
        snapshot = self._decision_snapshot(ctx, hold_view)
        delayed = {
            plan.reaction_id: self._delayed_candidate(plan, snapshot)
            for plan in self._routine_plans
            if plan.delay_window is not None
        }
        evaluations: list[tuple[RoutineEvaluation, str | None]] = []
        for plan in self._routine_plans:
            continuation_id: str | None = None
            signature: tuple[object, ...] | None = None
            if plan.delay_window is None:
                authority = next(
                    (
                        entry
                        for entry in snapshot.reaction_authority_view.active_modes
                        if entry[0] == plan.reaction_id
                    ),
                    None,
                )
                opened = (
                    self._routine_continuation.get(plan.reaction_id, authority[1])
                    if authority is not None
                    else None
                )
                if opened is not None and authority is not None:
                    generation_id = authority[1]
                    current = snapshot.semantic_claims.get(plan.trigger_key)
                    if current is not None and current.how.available:
                        if current.value != plan.trigger_to:
                            self._routine_continuation.retire(plan.reaction_id, generation_id)
                        else:
                            signature = self._continuation_signature(plan, snapshot)
                            trigger_pair = next(
                                (
                                    pair
                                    for pair in snapshot.state_transition_inputs
                                    if pair.claim_key == plan.trigger_key
                                ),
                                None,
                            )
                            recovered = trigger_pair is not None and (
                                trigger_pair.previous is None
                                or not trigger_pair.previous.how.available
                            )
                            if signature != opened.signature or recovered:
                                continuation_id = opened.activation_id
            evaluation = evaluate_routine(
                plan,
                snapshot,
                delayed_ready=delayed.get(plan.reaction_id) is not None,
                continuation=continuation_id is not None,
            )
            evaluations.append((evaluation, continuation_id))
        claims: dict[ChannelKey, int] = {}
        for evaluation, continuation_id in evaluations:
            opened = self._routine_continuation.get(
                evaluation.plan.reaction_id, evaluation.configuration_generation_id
            )
            if (
                evaluation.outcome == "eligible"
                and evaluation.mode == "automatic"
                and (opened is None or continuation_id is not None)
            ):
                for member in evaluation.plan.members:
                    key = member.actuator_id, member.controlled_channel
                    claims[key] = claims.get(key, 0) + 1
        conflicts = {key for key, count in claims.items() if count > 1}
        held_keys = {entry.key for entry in snapshot.hold_admission_view.entries}
        for evaluation, continuation_id in evaluations:
            delayed_id = delayed.get(evaluation.plan.reaction_id)
            plan = evaluation.plan
            opened = self._routine_continuation.get(
                plan.reaction_id, evaluation.configuration_generation_id
            )
            activation_id: str | None
            admission: str
            admission_codes: set[str]
            failed_actions: tuple[str, ...]
            if opened is not None and continuation_id is None:
                activation_id, admission, admission_codes, failed_actions = (
                    opened.activation_id,
                    "not_reached",
                    set(),
                    (),
                )
            else:
                activation_id, admission, admission_codes, failed_actions = self._admit_evaluation(
                    ctx,
                    snapshot,
                    evaluation,
                    conflicts,
                    held_keys,
                    continuation_id or delayed_id,
                )
            if plan.delay_window is None:
                keep_open = _keeps_continuation_open(evaluation, admission, admission_codes)
                if keep_open:
                    if activation_id is None:
                        activation_id = sha256(
                            canonical_json_bytes((plan.reaction_id, snapshot.snapshot_id))
                        ).hexdigest()
                    current_signature = self._continuation_signature(plan, snapshot)
                    if opened is None:
                        self._routine_continuation.open(
                            plan.reaction_id,
                            evaluation.configuration_generation_id,
                            activation_id,
                            current_signature,
                        )
                    else:
                        self._routine_continuation.update_signature(
                            plan.reaction_id,
                            evaluation.configuration_generation_id,
                            current_signature,
                        )
                elif opened is not None and continuation_id is not None:
                    self._routine_continuation.retire(
                        plan.reaction_id, evaluation.configuration_generation_id
                    )
            self._record_evaluation(
                ctx,
                evaluation,
                activation_id,
                admission,
                admission_codes,
                failed_actions,
            )
            if delayed_id is not None:
                if admission == "admitted":
                    self._routine_delay.consume(
                        evaluation.plan, evaluation.configuration_generation_id
                    )
                else:
                    self._routine_delay.veto(
                        evaluation.plan,
                        evaluation.configuration_generation_id,
                        self._delay_signature(evaluation.plan, snapshot),
                    )

    def _delayed_candidate(self, plan: RoutinePlan, snapshot: DecisionSnapshot) -> str | None:
        authority = next(
            (
                entry
                for entry in snapshot.reaction_authority_view.active_modes
                if entry[0] == plan.reaction_id
            ),
            None,
        )
        if authority is None:
            return None
        _, generation_id, mode = authority
        if mode != "automatic":
            self._routine_delay.cancel(plan, generation_id)
            return None
        current = snapshot.semantic_claims.get(plan.trigger_key)
        return self._routine_delay.observe(
            plan,
            generation_id,
            state=current.value if current is not None and isinstance(current.value, str) else None,
            available=current is not None and current.how.available,
            now=snapshot.when,
            signature=self._delay_signature(plan, snapshot),
        )

    def _delay_signature(self, plan: RoutinePlan, snapshot: DecisionSnapshot) -> tuple[object, ...]:
        trigger = snapshot.semantic_claims.get(plan.trigger_key)
        guard = snapshot.semantic_claims.get(plan.guard_key) if plan.guard_key is not None else None
        action_facts = tuple(
            fact for item in plan.action_guards for fact in action_guard_facts(item, snapshot)
        )
        member = plan.members[0]
        key = member.actuator_id, member.controlled_channel
        observation = self._normalizer.snapshot(*key)
        guard_signature = (
            (
                guard.value if guard is not None else None,
                guard.how.available if guard is not None else False,
            )
            if plan.guard_key is not None
            else ()
        )
        return (
            trigger.value if trigger is not None else None,
            trigger.how.available if trigger is not None else False,
            *guard_signature,
            *(
                (
                    fact.value if fact is not None else None,
                    fact.how.available if fact is not None else False,
                )
                for fact in action_facts
            ),
            snapshot.hold_admission_view.fingerprint,
            snapshot.reaction_authority_view.fingerprint,
            observation.revision if observation is not None else None,
            self._apply.has_pending(key),
            self._interruption_closed,
            self._light_service is not None,
            self._current_delay_permission(plan),
        )

    def _continuation_signature(
        self, plan: RoutinePlan, snapshot: DecisionSnapshot
    ) -> tuple[object, ...]:
        guard = snapshot.semantic_claims.get(plan.guard_key) if plan.guard_key is not None else None
        axis_facts = tuple(
            snapshot.current_layer2_facts.get(axis.key) for axis in plan.optional_direct_axes
        )
        action_facts = tuple(
            fact for item in plan.action_guards for fact in action_guard_facts(item, snapshot)
        )
        return (
            *(
                (
                    fact.value if fact is not None else None,
                    fact.how.available if fact is not None else False,
                )
                for fact in axis_facts
            ),
            guard.value if guard is not None else None,
            guard.how.available if guard is not None else False,
            *(
                (
                    fact.value if fact is not None else None,
                    fact.how.available if fact is not None else False,
                )
                for fact in action_facts
            ),
        )

    def _current_delay_permission(self, plan: RoutinePlan) -> bool:
        if plan.delay_window is None or plan.delay_permission_id is None or len(plan.members) != 1:
            return False
        member = plan.members[0]
        try:
            actuator = self._preview.registry.actuators.by_id[member.actuator_id]
            channel = next(
                channel
                for channel in actuator.channels
                if channel.controlled_channel == member.controlled_channel
            )
            translated = translate_light_state(
                member.action_intent,
                channel.channel_kind,
                channel.actuation_adapter_id,
                member.power,
            )
            permission = light_delay_permission(
                translated,
                timing_path_id="room_vacancy_return_delay",
                maximum_seconds=plan.delay_window.maximum.seconds,
            )
        except KeyError, StopIteration, TypeError, ValueError:
            return False
        return permission == plan.delay_permission_id

    def _admit_evaluation(
        self,
        ctx: _CycleContext,
        snapshot: DecisionSnapshot,
        evaluation: RoutineEvaluation,
        conflicts: set[ChannelKey],
        held_keys: set[ChannelKey],
        activation_id_override: str | None,
    ) -> tuple[str | None, str, set[str], tuple[str, ...]]:

        plan = evaluation.plan
        activation_id = (
            activation_id_override
            if activation_id_override is not None
            else (
                sha256(canonical_json_bytes((plan.reaction_id, snapshot.snapshot_id))).hexdigest()
                if evaluation.outcome == "eligible"
                else None
            )
        )
        admission = "not_reached"
        admission_codes: set[str] = set()
        prepared: list[RoutineApplyStep] = []
        failed_actions: tuple[str, ...] = ()
        if evaluation.outcome == "eligible" and evaluation.mode == "automatic":
            failed_actions = failed_action_guards(plan, snapshot)
            if failed_actions:
                admission_codes.add("action_guard_active")
            if not self._interruption_closed:
                admission_codes.add("actuator_state_unconfirmed")
            if self._light_service is None:
                admission_codes.add("actuator_capability_unavailable")
            if plan.delay_window is not None and not self._current_delay_permission(plan):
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
                    channel = next(
                        channel
                        for channel in actuator.channels
                        if channel.controlled_channel == member.controlled_channel
                    )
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
                            actuation_adapter_id=channel.actuation_adapter_id,
                        )
                    )
            admission = "blocked" if admission_codes else "admitted"
            if not admission_codes:
                for step in prepared:
                    previous_anchor = self._target_anchors.pop(step.key, None)
                    if previous_anchor is not None:
                        ctx.emit_target(
                            previous_anchor,
                            "closed",
                            close_reason="superseded_apply",
                        )
                    self._holds.invalidate(step.key, ctx.lease.tick.when, "expectation_superseded")
                    if step.observation.facets == step.expected_facets:
                        ctx.emit_target(
                            step,
                            "decision",
                            decision_kind="already_satisfied",
                        )
                        ctx.emit_target(step, "complete_observation")
                        self._holds.confirm(confirmed_target(step, step.observation.revision))
                        self._target_anchors[step.key] = step
                    else:
                        ctx.emit_target(step, "decision", decision_kind="dispatched")
                        ctx.dispatch_steps.append(step)
        return activation_id, admission, admission_codes, failed_actions

    def _record_evaluation(
        self,
        ctx: _CycleContext,
        evaluation: RoutineEvaluation,
        activation_id: str | None,
        admission: str,
        admission_codes: set[str],
        failed_actions: tuple[str, ...],
    ) -> None:
        plan = evaluation.plan
        value = {
            "reaction_id": plan.reaction_id,
            "reaction_descriptor_id": plan.descriptor_id,
            "configuration_generation_id": evaluation.configuration_generation_id,
            "reaction_activation_id": activation_id,
            "execution_mode": evaluation.mode,
            "outcome": evaluation.outcome,
            "evaluation_reason_codes": list(evaluation.evaluation_reason_codes),
            "suppression_reason_codes": list(evaluation.suppression_reason_codes),
            "failed_guard_capabilities": sorted(
                (*evaluation.failed_guard_capabilities, *failed_actions)
            ),
            "admission": admission,
            "admission_suppression_codes": sorted(admission_codes),
        }
        decision = self._coordinator.accept(
            ctx.lease.state,
            self._decision_ports[plan.reaction_id],
            value=value,
            confidence=1,
            force_assertion=state_identity_key(
                self._decision_claims[plan.reaction_id].fact_type, plan.subject
            )
            == ctx.baseline_target,
            can_admit_baseline=ctx.batch.can_admit_baseline,
        )
        if decision is not None:
            self._forward_cycle_state(ctx, decision)

    async def _persistence_phase(
        self,
        ctx: _CycleContext,
        completed: CompletedCycleBoundary,
        intake: CompleteIntakeEvidence | None,
    ) -> None:
        ctx.batch.seal(completed, completed_at=self._clock.read_execution().cycle_instant)
        self._pending_writes.append((ctx.batch, completed, intake))
        self._request_writer()

    async def _apply_phase(self, ctx: _CycleContext) -> None:

        for step in ctx.dispatch_steps:
            service = self._light_service
            live_observation = self._normalizer.snapshot(*step.key)
            live_power = self._live_power(step)
            if (
                service is None
                or self._authority_source.active_composition is not self._preview
                or self._authority_source.reaction_authority_revision != ctx.authority_revision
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
                check = await service.apply(step)
                self._apply.mark_call_outcome(step.key, True)
                if check == "not_observed":
                    self._record_manual_ingress_failure(step.apply_step_id, reading.cycle_instant)
                    _LOGGER.warning(
                        "Heima V3 call was not observed as call_service; manual-control "
                        "ingress is disabled for this process"
                    )
            except Exception:
                self._apply.mark_call_outcome(step.key, False)
                _LOGGER.exception(
                    "Heima V3 light service failed; physical confirmation remains pending"
                )
            self.request_cycle()
