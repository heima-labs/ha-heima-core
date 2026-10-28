"""Admit both core Sun Sensors under one pinned cycle and HA state read."""

from collections.abc import Callable

from ...runtime.producer_staging import StaticStateClaim
from ...runtime.registry_candidate import RegistryCandidate, RegistryHASnapshot
from ...runtime.sensor_assessment import (
    AssessedSensorReading,
    SensorDiagnostic,
    assess_sensor_reading,
)
from ...runtime.sensor_staging import SensorDefinition
from ...runtime.state_acceptance import (
    AcceptedStateTransition,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from ...runtime.state_producers import (
    ActiveStateGeneration,
    FixedSourceStateProducer,
    PreparedStateProducerGeneration,
)
from .sensor_reader import HASensorReader
from .solar_observer_location import HAObserverHome, capture_ha_solar_observer_location


def _unavailable(sensor: SensorDefinition, cycle: StateCycleContext) -> AssessedSensorReading:
    return assess_sensor_reading(
        sensor,
        raw_available=False,
        raw=None,
        observed_at=cycle.when,
        last_reported=None,
        live_unit=None,
        live_device_class=None,
        live_state_class=None,
    )


class HASolarPairAdmission:
    """A location drift emits unavailable facts; a failed owner blocks its cycle."""

    def __init__(
        self,
        sensors: tuple[SensorDefinition, SensorDefinition],
        producers: tuple[FixedSourceStateProducer, FixedSourceStateProducer],
        coordinator: StateAcceptanceCoordinator,
        reader: HASensorReader,
        observer_home: HAObserverHome,
        observer_fingerprint: str,
        *,
        report_diagnostics: Callable[[tuple[SensorDiagnostic, ...]], None],
        forward_state: Callable[[AcceptedStateTransition], None],
    ) -> None:
        if (
            type(sensors) is not tuple
            or len(sensors) != 2
            or any(type(sensor) is not SensorDefinition for sensor in sensors)
        ):
            raise TypeError("Solar admission needs the staged Sensor pair")
        if (
            type(producers) is not tuple
            or len(producers) != 2
            or any(type(producer) is not FixedSourceStateProducer for producer in producers)
        ):
            raise TypeError("Solar admission needs two bound producers")
        if (
            type(coordinator) is not StateAcceptanceCoordinator
            or type(reader) is not HASensorReader
        ):
            raise TypeError("Solar admission needs the cycle coordinator and HA reader")
        if (
            type(observer_fingerprint) is not str
            or len(observer_fingerprint) != 64
            or any(character not in "0123456789abcdef" for character in observer_fingerprint)
        ):
            raise ValueError("Solar admission needs the staged observer-location fingerprint")
        if not callable(report_diagnostics) or not callable(forward_state):
            raise TypeError("Solar admission needs diagnostic and forwarding ports")
        for sensor, producer, sensor_id in zip(
            sensors, producers, ("solar_elevation", "solar_azimuth"), strict=True
        ):
            registration = producer.registration
            if (
                sensor.sensor_id != sensor_id
                or registration.claim.fact_type != sensor.fact_type
                or registration.claim.where != sensor.where
                or registration.claim.owner_id != "layer2.registry"
                or registration.source.kind != "sensor"
                or registration.source.source_id != sensor.sensor_id
            ):
                raise ValueError("Solar source and staged producer claim differ")
        self._sensors = sensors
        self._producers = producers
        self._coordinator = coordinator
        self._reader = reader
        self._observer_home = observer_home
        self._observer_fingerprint = observer_fingerprint
        self._report_diagnostics = report_diagnostics
        self._forward_state = forward_state
        self._blocked = False

    @property
    def blocked(self) -> bool:
        return self._blocked

    def accept(
        self, cycle: StateCycleContext
    ) -> tuple[AcceptedStateTransition | None, AcceptedStateTransition | None]:
        """Check active source identity, then assess and forward both core facts."""
        if self._blocked:
            raise RuntimeError("Solar admission is blocked")
        try:
            for producer in self._producers:
                producer.require_generation(cycle.generation)
            try:
                current = capture_ha_solar_observer_location(self._observer_home)
            except ValueError:
                current = None
            if current == self._observer_fingerprint:
                readings = self._reader.assess_solar_pair(*self._sensors, cycle.when)
            else:
                readings = (
                    _unavailable(self._sensors[0], cycle),
                    _unavailable(self._sensors[1], cycle),
                )
            accepted: list[AcceptedStateTransition | None] = []
            for producer, reading in zip(self._producers, readings, strict=True):
                if reading.diagnostics:
                    self._report_diagnostics(reading.diagnostics)
                transition = self._coordinator.accept(
                    cycle,
                    producer,
                    value=reading.value,
                    available=reading.available,
                    confidence=reading.confidence,
                )
                if transition is not None:
                    self._forward_state(transition)
                accepted.append(transition)
            return accepted[0], accepted[1]
        except Exception:
            self._blocked = True
            raise


def bind_ha_solar_pair_admission(
    candidate: RegistryCandidate,
    snapshot: RegistryHASnapshot,
    generation: PreparedStateProducerGeneration,
    read_active: ActiveStateGeneration,
    coordinator: StateAcceptanceCoordinator,
    reader: HASensorReader,
    observer_home: HAObserverHome,
    *,
    report_diagnostics: Callable[[tuple[SensorDiagnostic, ...]], None],
    forward_state: Callable[[AcceptedStateTransition], None],
) -> HASolarPairAdmission:
    """Bind only the exact staged Sun claims and fingerprints to one generation."""
    if type(candidate) is not RegistryCandidate or type(snapshot) is not RegistryHASnapshot:
        raise TypeError("Solar binding needs a staged Layer-2 candidate and HA snapshot")
    if type(generation) is not PreparedStateProducerGeneration or not callable(read_active):
        raise TypeError("Solar binding needs a prepared generation and active reader")
    layer2 = generation.manifest.layers[0]
    if (
        layer2.generation_id != candidate.generation_id
        or layer2.definition_fingerprint != candidate.definition_fingerprint
    ):
        raise ValueError("Solar binding differs from the Layer-2 candidate generation")
    sensor_ids = ("solar_elevation", "solar_azimuth")
    if not all(sensor_id in candidate.sensors.by_id for sensor_id in sensor_ids):
        raise ValueError("Solar binding needs both staged core Sun Sensors")
    observer_fingerprint = snapshot.solar_observer_location_fingerprint
    if type(observer_fingerprint) is not str:
        raise ValueError("Solar binding needs the candidate observer-location fingerprint")
    if candidate.solar_observer_location_fingerprint != observer_fingerprint:
        raise ValueError("Solar binding observer location differs from the staged candidate")
    sensors = tuple(candidate.sensors.by_id[sensor_id] for sensor_id in sensor_ids)
    claims = tuple(
        StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry") for sensor in sensors
    )
    ports = tuple(generation.bind(claim, read_active) for claim in claims)
    for sensor_id, port in zip(sensor_ids, ports, strict=True):
        if (
            port.registration.source.configuration_fingerprint
            != candidate.sensors.semantic_fingerprints[sensor_id]
        ):
            raise ValueError("Solar Sensor producer differs from its staged execution")
    return HASolarPairAdmission(
        (sensors[0], sensors[1]),
        (ports[0], ports[1]),
        coordinator,
        reader,
        observer_home,
        observer_fingerprint,
        report_diagnostics=report_diagnostics,
        forward_state=forward_state,
    )
