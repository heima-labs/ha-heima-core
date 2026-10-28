"""Prepare exact fixed-source ports for staged Actuator channel observations."""

from ..contracts.fact_sources import FactSourceFingerprint
from .actuator_channel_state_claims import actuator_channel_state_claim
from .registry_candidate import RegistryCandidate
from .state_producers import FixedStateProducerRegistration


def layer2_actuator_channel_registrations(
    candidate: RegistryCandidate,
) -> tuple[FixedStateProducerRegistration, ...]:
    """Bind each channel claim to its Actuator's resolved execution identity."""
    if type(candidate) is not RegistryCandidate:
        raise TypeError("Actuator registrations need a staged Layer-2 candidate")
    declared = frozenset(candidate.producers.state_claims)
    registrations: list[FixedStateProducerRegistration] = []
    for actuator in candidate.actuators.actuators:
        fingerprint = candidate.actuators.semantic_fingerprints[actuator.actuator_id]
        for channel in actuator.channels:
            claim = actuator_channel_state_claim(actuator, channel)
            if claim not in declared:
                raise ValueError("Staged Actuator channel lacks its composed state claim")
            registrations.append(
                FixedStateProducerRegistration(
                    claim,
                    FactSourceFingerprint(
                        "system",
                        actuator.actuator_id,
                        "channel_observation",
                        "heima",
                        fingerprint,
                        None,
                    ),
                )
            )
    return tuple(sorted(registrations, key=lambda record: record.claim.fact_type))
