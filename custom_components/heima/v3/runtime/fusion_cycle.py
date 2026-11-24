"""Serial Fusion DAG evaluation under one already opened state cycle."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.deadlines import Unrepresentable
from ..contracts.fact_state import (
    FactIdentityKey,
    fact_change_fingerprint,
    fact_identity_key,
    state_identity_key,
)
from ..contracts.house_facts import HouseFact
from ..contracts.location import Location
from .clock import ExecutionClockReading
from .formula_registry import CoreFormulaRegistry
from .fusion_cutover import FusionCutoverState
from .fusion_deadline_jobs import settle_fusion_deadline_decision
from .fusion_stability import FusionDeadline, FusionStabilityState, callback_matches
from .fusion_staging import FusionCandidate
from .fusion_step import InputProducer, prepare_fusion_step
from .previous_cycle import PreviousCycleSnapshot
from .state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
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
        self._started = False
        self._installed_generation_id: str | None = None

    @property
    def runtime_state(self) -> Mapping[str, FusionStabilityState]:
        """Expose a read-only view of the current stability state for cutover."""
        return MappingProxyType(self._runtime)

    def install_cutover_state(self, cutover: FusionCutoverState, generation_id: str) -> None:
        """Install prepared retained state before this owner runs any cycle."""
        if not isinstance(cutover.runtime, Mapping):
            raise TypeError("Fusion cutover runtime requires a keyed state map")
        if not generation_id:
            raise ValueError("Fusion cutover needs a composed generation id")
        if self._started or self._installed_generation_id is not None:
            raise RuntimeError("Fusion cutover state can only be installed once before evaluation")
        if not cutover.runtime.keys() <= self._candidate.by_id.keys():
            raise ValueError("Fusion cutover state contains an unstaged rule")
        for state in cutover.runtime.values():
            if type(state) is not FusionStabilityState or state.generation_id != generation_id:
                raise ValueError("Fusion cutover state differs from the new generation")
            for deadline in (state.pending, state.grace):
                if deadline is not None and deadline.generation_id != generation_id:
                    raise ValueError("Fusion cutover deadline differs from the new generation")
        self._runtime = dict(cutover.runtime)
        self._installed_generation_id = generation_id

    def run(
        self,
        cycle: StateCycleContext,
        previous: PreviousCycleSnapshot,
        *,
        now_seconds: float,
        clock: ExecutionClockReading,
        callback: FusionDeadline | None = None,
        fusion_id: str | None = None,
        baseline_target: FactIdentityKey | None = None,
        can_admit_baseline: Callable[[HouseFact, AppendOrder], bool] | None = None,
        force_reassert: frozenset[str] = frozenset(),
    ) -> FusionCycleResult:
        """Run all rules or one checked callback root and its dependents."""
        self._states.require_input_barrier(cycle)
        if clock.cycle_instant != cycle.when:
            raise ValueError("Fusion cycle needs the paired clock of its active cycle")
        if (callback is None) != (fusion_id is None):
            raise ValueError("Targeted Fusion evaluation needs rule id and deadline together")
        if baseline_target is not None and can_admit_baseline is None:
            raise ValueError("Fusion baseline needs a non-evicting queue preflight")
        generation_id = cycle.generation.manifest.composed_generation_id
        if (
            self._installed_generation_id is not None
            and generation_id != self._installed_generation_id
        ):
            raise ValueError("Fusion cycle differs from installed cutover generation")
        self._started = True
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
        baseline_fact: HouseFact | None = None
        baseline_rule_id: str | None = None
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
                rule = self._candidate.by_id[current_id]
                if (
                    callback is None
                    and baseline_target == state_identity_key(rule.produces, rule.where)
                    and not step.candidate.producer_contract_violation
                ):
                    baseline_fact = step.candidate.built.fact
                    baseline_rule_id = current_id
                committed = step.stability.commit
                if committed is None:
                    if (
                        current_id not in force_reassert
                        or step.stability.arm is not None
                        or settlement.state.pending is not None
                        or settlement.state.grace is not None
                    ):
                        continue
                    committed = step.candidate.built.fact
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
                    evidence=dict(committed.how.evidence),
                    force_assertion=current_id in force_reassert,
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
        if (
            baseline_target is not None
            and baseline_fact is not None
            and baseline_rule_id is not None
        ):
            live_current = self._states.current(baseline_target)
            if (
                live_current is not None
                and fact_change_fingerprint(live_current.fact)
                == fact_change_fingerprint(baseline_fact)
                and not any(fact_identity_key(item.fact) == baseline_target for item in transitions)
            ):
                route = baseline_fact.how.source.route_fingerprint
                if route is None:
                    raise ValueError("Fusion baseline requires a current source route")
                transition = self._states.accept_variable(
                    cycle,
                    self._output_producers[baseline_rule_id],
                    value=baseline_fact.value,
                    confidence=baseline_fact.how.confidence,
                    route_fingerprint=route,
                    available=baseline_fact.how.available,
                    evidence=dict(baseline_fact.how.evidence),
                    force_assertion=True,
                    can_admit_baseline=can_admit_baseline,
                )
                if transition is not None:
                    self._forward(transition)
                    transitions.append(transition)
        return FusionCycleResult(tuple(transitions), tuple(unrepresentable), tuple(violations))
