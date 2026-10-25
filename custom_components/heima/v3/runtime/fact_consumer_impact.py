"""Classify one declared fact consumer across a composed generation change."""

from dataclasses import dataclass

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .composed_impact import ComposedImpactEntry, ImpactClassification


@dataclass(frozen=True, slots=True)
class ProducerValueSignature:
    value_contract: FactValueContract
    execution_fingerprint: str

    def __post_init__(self) -> None:
        if type(self.value_contract) is not FactValueContract:
            raise TypeError("Producer signature needs a fact value contract")
        FactValueContract.__post_init__(self.value_contract)
        if type(self.execution_fingerprint) is not str or not self.execution_fingerprint:
            raise ValueError("Producer signature needs an execution fingerprint")
        canonical_json_bytes(self.execution_fingerprint)


@dataclass(frozen=True, slots=True)
class FactConsumerBinding:
    layer: str
    consumer_id: str
    source: tuple[str, Location]
    required_contract: FactValueContract

    def __post_init__(self) -> None:
        ComposedImpactEntry(self.layer, self.consumer_id, "breaking", "binding")
        if (
            type(self.source) is not tuple
            or len(self.source) != 2
            or type(self.source[0]) is not str
            or not self.source[0]
            or type(self.source[1]) is not Location
        ):
            raise ValueError("Fact consumer needs an exact source claim")
        canonical_json_bytes(self.source[0])
        if type(self.required_contract) is not FactValueContract:
            raise TypeError("Fact consumer needs a value contract")
        FactValueContract.__post_init__(self.required_contract)


def classify_fact_consumer_binding(
    binding: FactConsumerBinding,
    active: ProducerValueSignature,
    candidate: ProducerValueSignature | None,
    *,
    upstream_semantic_changed: bool = False,
) -> ComposedImpactEntry | None:
    """Classify an existing exact binding; the caller resolves source identities."""
    if type(binding) is not FactConsumerBinding or type(active) is not ProducerValueSignature:
        raise TypeError("Impact comparison needs a staged binding and active producer")
    FactConsumerBinding.__post_init__(binding)
    ProducerValueSignature.__post_init__(active)
    if candidate is not None:
        if type(candidate) is not ProducerValueSignature:
            raise TypeError("Candidate producer needs a value signature or None")
        ProducerValueSignature.__post_init__(candidate)
    if type(upstream_semantic_changed) is not bool:
        raise TypeError("Upstream semantic impact must be a boolean")
    if binding.required_contract != active.value_contract:
        raise ValueError("Fact consumer active contract does not match its producer")

    reason: str | None = None
    classification: ImpactClassification | None = None
    if candidate is None:
        classification, reason = "breaking", "producer missing"
    elif candidate.value_contract != active.value_contract:
        classification, reason = "breaking", "value contract changed"
    elif candidate.execution_fingerprint != active.execution_fingerprint:
        classification, reason = "semantic_only", "execution semantic changed"
    elif upstream_semantic_changed:
        classification, reason = "semantic_only", "upstream execution semantic changed"
    if classification is None or reason is None:
        return None
    fact_type, where = binding.source
    return ComposedImpactEntry(
        binding.layer,
        binding.consumer_id,
        classification,
        f"{reason}: {fact_type} at {where.key}",
    )
