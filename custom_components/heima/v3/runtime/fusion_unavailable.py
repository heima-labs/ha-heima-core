"""Build a non-published unavailable input through its staged state producer."""

from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from .fusion_staging import FactRef
from .state_producers import (
    FixedSourceStateProducer,
    PreparedStateProducerGeneration,
    VariableRouteStateProducer,
)

_EMPTY_ROUTE = sha256(canonical_json_bytes([])).hexdigest()


def unavailable_fusion_input(
    ref: FactRef,
    producer: FixedSourceStateProducer | VariableRouteStateProducer,
    generation: PreparedStateProducerGeneration,
    *,
    when: EvidenceInstant,
    correlation_id: str,
) -> HouseFact:
    """Represent absent evidence, without admitting it into live state."""
    if type(ref) is not FactRef or type(generation) is not PreparedStateProducerGeneration:
        raise TypeError("Fusion fallback requires a staged ref and generation")
    if type(producer) not in (FixedSourceStateProducer, VariableRouteStateProducer):
        raise TypeError("Fusion fallback requires a bound state producer")
    registration = producer.registration
    if (
        registration.claim.fact_type != ref.fact_type
        or registration.claim.where != ref.where
        or registration.claim.owner_id != "layer2.registry"
    ):
        raise ValueError("Fusion fallback producer differs from its staged FactRef")
    producer.require_generation(generation)
    if type(producer) is FixedSourceStateProducer:
        if registration.source.kind != "sensor":
            raise ValueError("Fixed Fusion input fallback requires a Sensor")
        built = producer.build(
            value=None,
            when=when,
            correlation_id=correlation_id,
            confidence=None,
            available=False,
        )
    else:
        assert type(producer) is VariableRouteStateProducer
        built = producer.build(
            value=None,
            when=when,
            correlation_id=correlation_id,
            confidence=None,
            route_fingerprint=_EMPTY_ROUTE,
            available=False,
        )
    return built.fact
