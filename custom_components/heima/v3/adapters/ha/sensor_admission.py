"""Bind one HA Sensor read to its pinned state producer and inline forwarding."""

from collections.abc import Callable
from dataclasses import dataclass

from ...contracts.house_facts import HouseFact
from ...runtime.sensor_assessment import AssessedSensorReading, SensorDiagnostic
from ...runtime.sensor_staging import SensorDefinition
from ...runtime.state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from ...runtime.state_producers import FixedSourceStateProducer
from .sensor_reader import HASensorReader


@dataclass(frozen=True, slots=True)
class SensorAdmissionResult:
    available: bool
    transition: AcceptedStateTransition | None


class HASensorAdmission:
    """Admit one staged Sensor per call; any failed path blocks this owner."""

    def __init__(
        self,
        sensor: SensorDefinition,
        producer: FixedSourceStateProducer,
        coordinator: StateAcceptanceCoordinator,
        reader: HASensorReader,
        *,
        report_diagnostics: Callable[[tuple[SensorDiagnostic, ...]], None],
        forward_state: Callable[[AcceptedStateTransition], None],
    ) -> None:
        registration = producer.registration
        if (
            registration.claim.fact_type != sensor.fact_type
            or registration.claim.where != sensor.where
            or registration.claim.owner_id != "layer2.registry"
            or registration.source.kind != "sensor"
            or registration.source.source_id != sensor.sensor_id
        ):
            raise ValueError("Sensor source and staged producer claim differ")
        self._sensor = sensor
        self._producer = producer
        self._coordinator = coordinator
        self._reader = reader
        self._report_diagnostics = report_diagnostics
        self._forward_state = forward_state
        self._blocked = False
        self._last_reading: AssessedSensorReading | None = None

    @property
    def blocked(self) -> bool:
        """The enclosing cycle must abort rather than assert complete intake."""
        return self._blocked

    def accept(self, cycle: StateCycleContext) -> AcceptedStateTransition | None:
        """Read, assess, build and forward synchronously under one cycle pin."""
        return self.accept_reading(cycle).transition

    def accept_reading(self, cycle: StateCycleContext) -> SensorAdmissionResult:
        """Return source availability for the enclosing complete-intake proof."""
        if self._blocked:
            raise RuntimeError("Sensor admission is blocked")
        try:
            self._producer.require_generation(cycle.generation)
            reading = self._reader.assess(self._sensor, cycle.when)
            self._last_reading = reading
            if reading.diagnostics:
                self._report_diagnostics(reading.diagnostics)
            transition = self._coordinator.accept(
                cycle,
                self._producer,
                value=reading.value,
                available=reading.available,
                confidence=reading.confidence,
            )
            if transition is not None:
                self._forward_state(transition)
            return SensorAdmissionResult(reading.available, transition)
        except Exception:
            self._blocked = True
            raise

    def reassert_baseline(
        self,
        cycle: StateCycleContext,
        can_admit: Callable[[HouseFact, AppendOrder], bool],
    ) -> AcceptedStateTransition | None:
        """Use this cycle's already assessed HA reading as a fresh seed."""
        if self._blocked or self._last_reading is None:
            raise RuntimeError("Sensor baseline requires a completed current-cycle read")
        try:
            self._producer.require_generation(cycle.generation)
            reading = self._last_reading
            transition = self._coordinator.accept(
                cycle,
                self._producer,
                value=reading.value,
                available=reading.available,
                confidence=reading.confidence,
                force_assertion=True,
                can_admit_baseline=can_admit,
            )
            if transition is not None:
                self._forward_state(transition)
            return transition
        except Exception:
            self._blocked = True
            raise
