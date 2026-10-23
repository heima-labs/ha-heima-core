"""Serial Fusion DAG evaluation under one already opened state cycle."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ..contracts.deadlines import Unrepresentable
from ..contracts.location import Location
from .clock import ExecutionClockReading
from .formula_registry import CoreFormulaRegistry
from .fusion_deadline_jobs import settle_fusion_deadline_decision
from .fusion_stability import FusionDeadline, FusionStabilityState, callback_matches
from .fusion_staging import FusionCandidate
from .fusion_step import InputProducer, prepare_fusion_step
from .previous_cycle import PreviousCycleSnapshot
from .state_acceptance import (
    AcceptedStateTransition,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from .state_producers import FixedSourceStateProducer, VariableRouteStateProducer
from .timing import AtJobScheduler

type TransitionForward = Callable[[AcceptedStateTransition], None]
type FusionDeadlineDelivery = Callable[[str, FusionDeadline], None]


@dataclass(frozen=True, slots=True)
class FusionCycleResult:
    transitions: tuple[AcceptedStateTransition, ...]
    unrepresentable: tuple[tuple[str, Unrepresentable], ...]
    producer_contract_violations: tuple[str, ...]


class FusionCycleOwner:
    """Own ephemeral Fusion control state; caller owns cycle and forwarding."""

    def __init__(
        self,
        candidate: FusionCandidate,
        *,
        states: StateAcceptanceCoordinator,
        scheduler: AtJobScheduler,
        input_producers: Mapping[tuple[str, Location], InputProducer],
        output_producers: Mapping[str, VariableRouteStateProducer],
        formulas: CoreFormulaRegistry | None,
        forward: TransitionForward,
        on_deadline: FusionDeadlineDelivery,
    ) -> None:
        if type(candidate) is not FusionCandidate:
            raise TypeError("Fusion cycle requires a staged candidate")
        if type(states) is not StateAcceptanceCoordinator or type(scheduler) is not AtJobScheduler:
            raise TypeError("Fusion cycle requires state and elapsed-job owners")
        if not callable(forward) or not callable(on_deadline):
            raise TypeError("Fusion cycle requires forwarding and deadline ports")
        if frozenset(output_producers) != frozenset(candidate.by_id):
            raise ValueError("Fusion output ports must cover exactly the staged rules")
        required_inputs = {
            (ref.fact_type, ref.where) for rule in candidate.rules for ref in rule.inputs
        }
        if not required_inputs.issubset(input_producers):
            raise ValueError("Fusion input ports must cover every staged FactRef")
        for key in required_inputs:
            port = input_producers[key]
            if type(port) not in (FixedSourceStateProducer, VariableRouteStateProducer):
                raise TypeError("Fusion input needs a bound state producer")
            if (port.registration.claim.fact_type, port.registration.claim.where) != key:
                raise ValueError("Fusion input port differs from its staged FactRef")
        for fusion_id, rule in candidate.by_id.items():
            port = output_producers[fusion_id]
            if type(port) is not VariableRouteStateProducer:
                raise TypeError("Fusion output needs a bound analyzer producer")
            registration = port.registration
            if (
                registration.claim.fact_type != rule.produces
                or registration.claim.where != rule.where
                or registration.source.kind != "analyzer"
                or registration.source.source_id != fusion_id
            ):
                raise ValueError("Fusion output port differs from its staged rule")
        self._candidate = candidate
        self._states = states
        self._scheduler = scheduler
        self._input_producers = dict(input_producers)
        self._output_producers = dict(output_producers)
        self._formulas = formulas
        self._forward = forward
        self._on_deadline = on_deadline
        self._runtime: dict[str, FusionStabilityState] = {}

    def run(
        self,
        cycle: StateCycleContext,
        previous: PreviousCycleSnapshot,
        *,
        now_seconds: float,
        clock: ExecutionClockReading,
        callback: FusionDeadline | None = None,
        fusion_id: str | None = None,
    ) -> FusionCycleResult:
        """Run all rules or one checked callback root and its dependents."""
        self._states.require_input_barrier(cycle)
        if type(clock) is not ExecutionClockReading or clock.cycle_instant != cycle.when:
            raise ValueError("Fusion cycle needs the paired clock of its active cycle")
        if (callback is None) != (fusion_id is None):
            raise ValueError("Targeted Fusion evaluation needs rule id and deadline together")
        generation_id = cycle.generation.manifest.composed_generation_id
        if callback is None:
            order = self._candidate.evaluation_order
        else:
            assert fusion_id is not None
            if type(callback) is not FusionDeadline or fusion_id not in self._candidate.by_id:
                raise ValueError("Targeted Fusion callback needs a staged rule and deadline")
            if callback.generation_id != generation_id:
                return FusionCycleResult((), (), ())
            state = self._runtime.get(fusion_id, FusionStabilityState(generation_id))
            if not callback_matches(state, callback.token, callback.generation_id):
                return FusionCycleResult((), (), ())
            order = self._candidate.recompute_order_by_id[fusion_id]
        transitions: list[AcceptedStateTransition] = []
        unrepresentable: list[tuple[str, Unrepresentable]] = []
        violations: list[str] = []
        for current_id in order:
            state = self._runtime.get(current_id, FusionStabilityState(generation_id))
            step = prepare_fusion_step(
                current_id,
                candidate=self._candidate,
                cycle=cycle,
                states=self._states,
                previous=previous,
                input_producers=self._input_producers,
                output_producer=self._output_producers[current_id],
                formulas=self._formulas,
                runtime_state=state,
                now_seconds=now_seconds,
                callback_token=callback.token if current_id == fusion_id and callback else None,
            )
            if step is None:
                continue

            def deliver(deadline: FusionDeadline, selected_id: str = current_id) -> None:
                self._on_deadline(selected_id, deadline)

            try:
                settlement = settle_fusion_deadline_decision(
                    self._scheduler,
                    current_id,
                    step.stability,
                    now_seconds=now_seconds,
                    clock=clock,
                    callback=deliver,
                )
                self._runtime[current_id] = settlement.state
                if settlement.unrepresentable is not None:
                    unrepresentable.append((current_id, settlement.unrepresentable))
                if step.candidate.producer_contract_violation:
                    violations.append(current_id)
                committed = step.stability.commit
                if committed is None:
                    continue
                route = committed.how.source.route_fingerprint
                if route is None:
                    raise ValueError("Fusion commit requires a source route")
                transition = self._states.accept_variable(
                    cycle,
                    self._output_producers[current_id],
                    value=committed.value,
                    confidence=committed.how.confidence,
                    route_fingerprint=route,
                    available=committed.how.available,
                )
                if transition is not None:
                    self._forward(transition)
                    transitions.append(transition)
            except Exception:
                self._scheduler.cancel("layer2.fusion", current_id)
                self._runtime[current_id] = FusionStabilityState(
                    generation_id, step.stability.state.next_token
                )
                raise
        return FusionCycleResult(tuple(transitions), tuple(unrepresentable), tuple(violations))
