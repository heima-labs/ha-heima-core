"""Bind one HA Sensor read to its pinned state producer and inline forwarding."""

from collections.abc import Callable

from ...runtime.sensor_assessment import SensorDiagnostic
from ...runtime.sensor_staging import SensorDefinition
from ...runtime.state_acceptance import (
    AcceptedStateTransition,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from ...runtime.state_producers import FixedSourceStateProducer
from .sensor_reader import HASensorReader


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
        if type(sensor) is not SensorDefinition or type(producer) is not FixedSourceStateProducer:
            raise TypeError("Sensor admission requires staged Sensor and bound producer")
        if (
            type(coordinator) is not StateAcceptanceCoordinator
            or type(reader) is not HASensorReader
        ):
            raise TypeError("Sensor admission requires cycle coordinator and HA reader")
        if not callable(report_diagnostics) or not callable(forward_state):
            raise TypeError("Sensor admission requires diagnostic and forwarding ports")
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

    @property
    def blocked(self) -> bool:
        """The enclosing cycle must abort rather than assert complete intake."""
        return self._blocked

    def accept(self, cycle: StateCycleContext) -> AcceptedStateTransition | None:
        """Read, assess, build and forward synchronously under one cycle pin."""
        if self._blocked:
            raise RuntimeError("Sensor admission is blocked")
        try:
            self._producer.require_generation(cycle.generation)
            reading = self._reader.assess(self._sensor, cycle.when)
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
            return transition
        except Exception:
            self._blocked = True
            raise
