"""Exact Sensor and Fusion signatures from one staged Layer-2 candidate."""

from collections.abc import Mapping
from types import MappingProxyType

from ..contracts.location import Location
from .fact_consumer_impact import ProducerValueSignature
from .registry_candidate import RegistryCandidate


def registry_producer_signatures(
    candidate: RegistryCandidate,
) -> Mapping[tuple[str, Location], ProducerValueSignature]:
    """Expose staged claim contracts and own execution fingerprints.

    Core static context claims are outside this inventory; their execution
    signatures need their own producing owner. Transitive Fusion impact is
    determined by the Layer-2 dependency delta, not by these own fingerprints.
    """
    if type(candidate) is not RegistryCandidate:
        raise TypeError("Producer signatures need a staged registry candidate")
    signatures: dict[tuple[str, Location], ProducerValueSignature] = {}
    for sensor in candidate.sensors.sensors:
        key = (sensor.fact_type, sensor.where)
        if key in signatures:
            raise ValueError("Staged producer claim is duplicated")
        signatures[key] = ProducerValueSignature(
            candidate.sensors.value_contracts[key],
            candidate.sensors.semantic_fingerprints[sensor.sensor_id],
        )
    for rule in candidate.fusions.rules:
        key = (rule.produces, rule.where)
        if key in signatures:
            raise ValueError("Staged producer claim is duplicated")
        signatures[key] = ProducerValueSignature(
            candidate.fusions.value_contracts[key],
            candidate.fusions.semantic_fingerprints[rule.fusion_id],
        )
    return MappingProxyType(signatures)
