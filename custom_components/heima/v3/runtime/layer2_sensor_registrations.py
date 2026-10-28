"""Prepare exact fixed-source ports for every staged Layer-2 Sensor."""

from ..contracts.fact_sources import FactSourceFingerprint
from .producer_staging import StaticStateClaim
from .registry_candidate import RegistryCandidate
from .state_producers import FixedStateProducerRegistration


def layer2_sensor_registrations(
    candidate: RegistryCandidate,
) -> tuple[FixedStateProducerRegistration, ...]:
    """Use candidate claims and execution identity; never derive from HA values."""
    if type(candidate) is not RegistryCandidate:
        raise TypeError("Sensor registrations need a staged Layer-2 candidate")
    declared = frozenset(candidate.producers.state_claims)
    registrations: list[FixedStateProducerRegistration] = []
    for sensor in candidate.sensors.sensors:
        claim = StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry")
        if claim not in declared:
            raise ValueError("Staged Sensor lacks its composed state claim")
        fingerprint = candidate.sensors.semantic_fingerprints[sensor.sensor_id]
        registrations.append(
            FixedStateProducerRegistration(
                claim,
                FactSourceFingerprint("sensor", sensor.sensor_id, None, "heima", fingerprint, None),
            )
        )
    return tuple(registrations)
