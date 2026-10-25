"""Aggregate staged exact fact bindings into canonical consumer impacts."""

from collections.abc import Mapping

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from .composed_impact import ComposedImpactEntry, ImpactClassification
from .fact_consumer_impact import (
    FactConsumerBinding,
    ProducerValueSignature,
    classify_fact_consumer_binding,
)

type FactSourceClaim = tuple[str, Location]


def aggregate_fact_consumer_impacts(
    bindings: tuple[FactConsumerBinding, ...],
    active_producers: Mapping[FactSourceClaim, ProducerValueSignature],
    candidate_producers: Mapping[FactSourceClaim, ProducerValueSignature],
    *,
    impacted_source_keys: frozenset[FactSourceClaim] = frozenset(),
) -> tuple[ComposedImpactEntry, ...]:
    """Classify exact declared sources and combine their causes per consumer."""
    if type(bindings) is not tuple:
        raise TypeError("Consumer inventory needs an immutable binding tuple")
    if type(impacted_source_keys) is not frozenset:
        raise TypeError("Impacted sources need an immutable exact-source set")

    seen: set[tuple[str, str, FactSourceClaim]] = set()
    impacts: dict[tuple[str, str], list[ComposedImpactEntry]] = {}
    for binding in bindings:
        if type(binding) is not FactConsumerBinding:
            raise TypeError("Consumer inventory needs concrete fact bindings")
        FactConsumerBinding.__post_init__(binding)
        identity = (binding.layer, binding.consumer_id)
        exact_binding = (*identity, binding.source)
        if exact_binding in seen:
            raise ValueError("Consumer repeats an exact source binding")
        seen.add(exact_binding)
        active = active_producers.get(binding.source)
        if active is None:
            raise ValueError("Fact consumer active producer missing")
        impact = classify_fact_consumer_binding(
            binding,
            active,
            candidate_producers.get(binding.source),
            upstream_semantic_changed=binding.source in impacted_source_keys,
        )
        if impact is not None:
            impacts.setdefault(identity, []).append(impact)

    result: list[ComposedImpactEntry] = []
    for (layer, consumer_id), source_impacts in sorted(impacts.items()):
        classification: ImpactClassification = (
            "breaking"
            if any(impact.classification == "breaking" for impact in source_impacts)
            else "semantic_only"
        )
        causes = sorted({impact.cause for impact in source_impacts})
        cause = causes[0] if len(causes) == 1 else canonical_json_bytes(causes).decode("utf-8")
        result.append(ComposedImpactEntry(layer, consumer_id, classification, cause))
    return tuple(result)
