"""Live state comparison and ordered transition handoff on one coordinator thread."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.fact_sources import FactSource
from ..contracts.fact_state import (
    FactChangeFingerprint,
    FactIdentityKey,
    fact_change_fingerprint,
    fact_identity_key,
)
from ..contracts.house_facts import FactBuildResult, HouseFact, build_house_fact
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.payloads import PayloadDiagnostic
from .state_producers import (
    ActiveStateGeneration,
    FixedSourceStateProducer,
    InactiveProducerGeneration,
    PreparedStateProducerGeneration,
    VariableRouteStateProducer,
)

_OMITTED = object()


@dataclass(frozen=True, slots=True)
class AppendOrder:
    cycle_id: int
    ordinal: int

    def __post_init__(self) -> None:
        if self.ordinal < 1:
            raise ValueError("Accepted append ordinals start at one")


@dataclass(frozen=True, slots=True)
class AcceptedStateTransition:
    fact: HouseFact
    order: AppendOrder

    def __post_init__(self) -> None:
        AppendOrder.__post_init__(self.order)


@dataclass(frozen=True, slots=True, init=False)
class StateCycleContext:
    cycle_id: int
    when: EvidenceInstant
    previous_when: EvidenceInstant | None
    correlation_id: str
    generation: PreparedStateProducerGeneration

    def __init__(self) -> None:
        raise TypeError("Begin a cycle through StateAcceptanceCoordinator")


@dataclass(frozen=True, slots=True, init=False)
class CompletedCycleBoundary:
    """Final allocator position from successful coordinator completion.

    Not proof that the owner forwarded every fact, that intake is a complete fresh
    HA read, or that any storage/loss/coverage/baseline has been acknowledged.
    """

    input_barrier: CycleInputBarrier
    max_append_ordinal: int

    def __init__(self) -> None:
        raise TypeError("Complete a cycle through its owning coordinator")


@dataclass(frozen=True, slots=True)
class _CurrentState:
    transition: AcceptedStateTransition
    fingerprint: FactChangeFingerprint


class StateAcceptanceCoordinator:
    """Live-index/order step; the owner forwards each return to buffer and queue.

    No retry journal or short-term history is retained here. Forwarding must happen
    synchronously before the next admission. The durable coordinator supplies its
    restored cycle-id seed and installed-generation reader; no database proof is
    inferred from an object/id. No await or concurrent thread access is permitted.
    """

    def __init__(
        self,
        read_active: ActiveStateGeneration,
        report_diagnostics: Callable[[tuple[PayloadDiagnostic, ...]], None],
        *,
        last_cycle_id: int = 0,
        last_cycle_when: EvidenceInstant | None = None,
    ) -> None:
        if not callable(read_active):
            raise TypeError("Coordinator requires an active-generation reader")
        if not callable(report_diagnostics):
            raise TypeError("Coordinator requires a diagnostic sink")
        if last_cycle_when is not None:
            parse_instant(last_cycle_when)
        self._read_active = read_active
        self._report_diagnostics = report_diagnostics
        self._last_cycle_id = last_cycle_id
        self._last_when = last_cycle_when
        self._last_accepted_when: EvidenceInstant | None = None
        self._last_assigned_when: EvidenceInstant | None = None
        self._cycle: StateCycleContext | None = None
        self._ordinal = 0
        self._input_barrier: CycleInputBarrier | None = None
        self._busy = False
        self._current: dict[FactIdentityKey, _CurrentState] = {}

    @contextmanager
    def _mutation(self) -> Iterator[None]:
        if self._busy:
            raise RuntimeError("Coordinator mutation cannot reenter")
        self._busy = True
        try:
            yield
        finally:
            self._busy = False

    def begin_cycle(
        self,
        when: EvidenceInstant,
        correlation_id: str,
        *,
        previous_when: EvidenceInstant | None | object = _OMITTED,
    ) -> StateCycleContext:
        with self._mutation():
            if self._cycle is not None:
                raise RuntimeError("An evaluation cycle is already open")
            parse_instant(when)
            prior = self._last_when
            if previous_when is not _OMITTED:
                if previous_when is not None:
                    parse_instant(previous_when)
                if prior is not None and previous_when != prior:
                    raise ValueError("Cycle clock lower bound differs from coordinator")
                prior = cast(EvidenceInstant | None, previous_when)
            if prior is not None and when <= prior:
                raise ValueError("Cycle instant must increase strictly")
            canonical_json_bytes(correlation_id)
            generation = self._read_active()
            if type(generation) is not PreparedStateProducerGeneration:
                raise InactiveProducerGeneration("No producer generation is installed")
            cycle = object.__new__(StateCycleContext)
            object.__setattr__(cycle, "cycle_id", self._last_cycle_id + 1)
            object.__setattr__(cycle, "when", when)
            object.__setattr__(cycle, "previous_when", prior)
            object.__setattr__(cycle, "correlation_id", correlation_id)
            object.__setattr__(cycle, "generation", generation)
            self._last_cycle_id = cycle.cycle_id
            self._last_when = when
            self._ordinal = 0
            self._last_accepted_when = None
            self._last_assigned_when = None
            self._cycle = cycle
            return cycle

    def _require_open(self, cycle: StateCycleContext) -> None:
        if self._cycle is None:
            raise RuntimeError("No evaluation cycle is open")
        if self._cycle is not cycle:
            raise RuntimeError("Cycle context is no longer current")

    def _require_current(self, cycle: StateCycleContext) -> None:
        self._require_open(cycle)
        if self._read_active() is not cycle.generation:
            raise InactiveProducerGeneration("Cycle generation is no longer installed")

    def _require_fact_instant(self, cycle: StateCycleContext, when: EvidenceInstant) -> None:
        parse_instant(when)
        if when > cycle.when or (cycle.previous_when is not None and when <= cycle.previous_when):
            raise ValueError("Fact instant is outside the current cycle interval")
        if self._last_accepted_when is not None and when < self._last_accepted_when:
            raise ValueError("Fact instant regresses within the cycle")
        if self._last_assigned_when is not None and when < self._last_assigned_when:
            raise ValueError("Fact instant predates an assigned ingress instant")

    def require_fact_instant(self, cycle: StateCycleContext, when: EvidenceInstant) -> None:
        """Validate a candidate before an event owner consumes a shared order."""
        with self._mutation():
            self._require_current(cycle)
            self._require_fact_instant(cycle, when)

    def normalize_ingress_instant(
        self, cycle: StateCycleContext, source_when: EvidenceInstant
    ) -> EvidenceInstant:
        """Floor a trusted ingress time before constructing its fact or edge.

        This retains ingress order while the adapter discards an older raw
        source instant. A future source instant is outside this cycle and
        cannot be silently rewritten as the barrier.
        """
        with self._mutation():
            self._require_current(cycle)
            parse_instant(source_when)
            if source_when > cycle.when:
                raise ValueError("Ingress instant exceeds the cycle interval")
            previous = cycle.previous_when
            assigned = source_when
            if previous is not None and source_when <= previous:
                assigned = format_instant(parse_instant(previous) + timedelta(microseconds=1))
            if self._last_accepted_when is not None and assigned < self._last_accepted_when:
                assigned = self._last_accepted_when
            if self._last_assigned_when is not None and assigned < self._last_assigned_when:
                assigned = self._last_assigned_when
            self._require_fact_instant(cycle, assigned)
            self._last_assigned_when = assigned
            return assigned

    def _allocate_order(self, cycle: StateCycleContext, when: EvidenceInstant) -> AppendOrder:
        self._require_fact_instant(cycle, when)
        order = AppendOrder(cycle.cycle_id, self._ordinal + 1)
        self._ordinal = order.ordinal
        self._last_accepted_when = when
        self._last_assigned_when = when
        return order

    def allocate_order(
        self, cycle: StateCycleContext, when: EvidenceInstant | None = None
    ) -> AppendOrder:
        """Shared coordinator allocator for future event owners; not event admission."""
        with self._mutation():
            self._require_current(cycle)
            return self._allocate_order(cycle, cycle.when if when is None else when)

    def require_current_cycle(self, cycle: StateCycleContext) -> None:
        """Check active cycle/generation before a candidate consumes an order."""
        with self._mutation():
            self._require_current(cycle)

    def capture_input_barrier(self, cycle: StateCycleContext) -> CycleInputBarrier:
        """Freeze after intake, before later DAG facts; repeated capture is stable."""
        with self._mutation():
            self._require_current(cycle)
            if self._input_barrier is None:
                self._input_barrier = CycleInputBarrier(cycle.cycle_id, cycle.when, self._ordinal)
            return self._input_barrier

    def require_input_barrier(self, cycle: StateCycleContext) -> CycleInputBarrier:
        """Allow a DAG owner to run only after this cycle's intake was frozen."""
        self._require_current(cycle)
        if self._input_barrier is None:
            raise RuntimeError("DAG evaluation requires a captured intake barrier")
        return self._input_barrier

    def complete_cycle(self, cycle: StateCycleContext) -> CompletedCycleBoundary:
        """Phase owner declares completion; close allocation at its final position."""
        with self._mutation():
            self._require_current(cycle)
            if self._input_barrier is None:
                raise RuntimeError("Successful completion requires a captured intake barrier")
            # Validate final metadata before closing. No payload history is retained.
            CycleInputBarrier(cycle.cycle_id, cycle.when, self._ordinal)
            completed = object.__new__(CompletedCycleBoundary)
            object.__setattr__(completed, "input_barrier", self._input_barrier)
            object.__setattr__(completed, "max_append_ordinal", self._ordinal)
            self._cycle = None
            self._input_barrier = None
            return completed

    def end_cycle(self, cycle: StateCycleContext) -> None:
        """Close even after a generation failure; this creates no durable marker."""
        with self._mutation():
            self._require_open(cycle)
            self._cycle = None
            self._input_barrier = None

    def current(self, key: FactIdentityKey) -> AcceptedStateTransition | None:
        state = self._current.get(key)
        return None if state is None else state.transition

    def accept(
        self,
        cycle: StateCycleContext,
        producer: FixedSourceStateProducer,
        *,
        value: object,
        confidence: float | None,
        when: EvidenceInstant | None = None,
        available: bool = True,
        evidence: object = _OMITTED,
        force_assertion: bool = False,
        can_admit_baseline: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Build, consume diagnostics, compare live state and hand off one change.

        An unchanged observation leaves the index/order untouched. No synchronous
        durable write occurs; the caller must forward returned transitions inline.
        A recovery owner may request one fresh producer-built assertion even
        when its live fingerprint is unchanged. Event facts use another path.
        """
        with self._mutation():
            self._require_current(cycle)
            fact_when = cycle.when if when is None else when
            self._require_fact_instant(cycle, fact_when)
            producer.require_generation(cycle.generation)
            built = producer.build(
                value=value,
                when=fact_when,
                correlation_id=cycle.correlation_id,
                confidence=confidence,
                available=available,
                evidence={} if evidence is _OMITTED else evidence,
            )
            if force_assertion and can_admit_baseline is not None:
                next_order = AppendOrder(cycle.cycle_id, self._ordinal + 1)
                if not can_admit_baseline(built.fact, next_order):
                    return None
            return self._accept_built(cycle, built, force_assertion=force_assertion)

    def accept_variable(
        self,
        cycle: StateCycleContext,
        producer: VariableRouteStateProducer,
        *,
        value: object,
        confidence: float | None,
        route_fingerprint: str,
        when: EvidenceInstant | None = None,
        available: bool = True,
        evidence: object = _OMITTED,
        force_assertion: bool = False,
        can_admit_baseline: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Admit one active analyzer result with its evaluated source route."""
        with self._mutation():
            self._require_current(cycle)
            fact_when = cycle.when if when is None else when
            self._require_fact_instant(cycle, fact_when)
            producer.require_generation(cycle.generation)
            built = producer.build(
                value=value,
                when=fact_when,
                correlation_id=cycle.correlation_id,
                confidence=confidence,
                route_fingerprint=route_fingerprint,
                available=available,
                evidence={} if evidence is _OMITTED else evidence,
            )
            if force_assertion and can_admit_baseline is not None:
                next_order = AppendOrder(cycle.cycle_id, self._ordinal + 1)
                if not can_admit_baseline(built.fact, next_order):
                    return None
            return self._accept_built(cycle, built, force_assertion=force_assertion)

    def accept_terminal(
        self, cycle: StateCycleContext, key: FactIdentityKey, source: FactSource
    ) -> AcceptedStateTransition:
        """Admit a trusted predecessor/durable orphan through the active cycle order."""
        with self._mutation():
            self._require_current(cycle)
            self._require_fact_instant(cycle, cycle.when)
            if any(
                claim.fact_type == key.fact_type and claim.where == key.where
                for claim in cycle.generation.composition.state_claims
            ):
                raise ValueError("An active producer still owns the terminal claim")
            built = build_house_fact(
                fact_type=key.fact_type,
                where=key.where,
                value=None,
                when=cycle.when,
                source=replace(source, correlation_id=cycle.correlation_id),
                confidence=None,
                available=False,
            )
            accepted = self._accept_built(cycle, built, force_assertion=True)
            assert accepted is not None
            return accepted

    def _accept_built(
        self,
        cycle: StateCycleContext,
        built: FactBuildResult,
        *,
        force_assertion: bool,
    ) -> AcceptedStateTransition | None:
        key = fact_identity_key(built.fact)
        fingerprint = fact_change_fingerprint(built.fact)
        if built.diagnostics:
            self._report_diagnostics(built.diagnostics)
        self._require_current(cycle)
        previous = self._current.get(key)
        if not force_assertion and previous is not None and previous.fingerprint == fingerprint:
            return None
        transition = AcceptedStateTransition(
            built.fact, self._allocate_order(cycle, built.fact.when)
        )
        self._current[key] = _CurrentState(transition, fingerprint)
        return transition
