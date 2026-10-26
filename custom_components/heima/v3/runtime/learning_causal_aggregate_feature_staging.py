"""Stage causal aggregate declarations against exact Layer-0 producer claims."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from ..contracts.fact_types import fact_type_matches
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from ..contracts.timing import Window
from .fact_consumer_impact import ProducerValueSignature
from .learning_fact_slot import (
    FactSlot,
    ResolvedFactSlot,
    resolve_event_fact_slot,
    resolve_state_fact_slot,
)
from .learning_feature_metadata import validate_feature_metadata
from .producer_staging import ComposedFactProducers

type Aggregation = Literal["event_count", "true_duration", "mean", "minimum", "maximum"]


@dataclass(frozen=True, slots=True)
class CausalAggregateFeature:
    name: str
    source: FactSlot
    required: bool
    missing_representation_id: str | None
    window: Window
    aggregation: Aggregation


@dataclass(frozen=True, slots=True, init=False)
class StagedCausalAggregateFeature:
    declaration: CausalAggregateFeature
    source: ResolvedFactSlot
    value_contract: FactValueContract | None

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a causal aggregate before use")


def stage_causal_aggregate_features(
    features: tuple[CausalAggregateFeature, ...],
    producers: ComposedFactProducers,
    signatures: Mapping[tuple[str, Location], ProducerValueSignature],
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
    missing_representation_ids: frozenset[str],
) -> tuple[StagedCausalAggregateFeature, ...]:
    """Check declaration shape and aggregate compatibility before any history read."""
    if type(features) is not tuple:
        raise TypeError("Causal aggregate features need an immutable tuple")
    names: set[str] = set()
    staged: list[StagedCausalAggregateFeature] = []
    for feature in features:
        if type(feature) is not CausalAggregateFeature:
            raise TypeError("Causal aggregate needs a concrete declaration")
        validate_feature_metadata(
            feature.name,
            feature.required,
            feature.missing_representation_id,
            missing_representation_ids=missing_representation_ids,
        )
        if feature.name in names:
            raise ValueError("Causal aggregate has a duplicate name")
        names.add(feature.name)
        if type(feature.window) is not Window:
            raise TypeError("Causal aggregate window must be a Window")
        Window(feature.window.seconds)
        if type(feature.aggregation) is not str or feature.aggregation not in (
            "event_count",
            "true_duration",
            "mean",
            "minimum",
            "maximum",
        ):
            raise ValueError("Causal aggregate has an unsupported aggregation")
        if type(feature.source) is not FactSlot:
            raise TypeError("Causal aggregate needs a FactSlot")
        event_claimed = any(
            fact_type_matches(claim.fact_type_pattern, feature.source.fact_type)
            and claim.emission_kind == "event"
            for claim in producers.type_claims
        )
        resolver = resolve_event_fact_slot if event_claimed else resolve_state_fact_slot
        source = resolver(feature.source, producers, room_ids=room_ids, zone_ids=zone_ids)
        contract: FactValueContract | None = None
        if feature.aggregation == "event_count":
            if not event_claimed:
                raise ValueError("event_count needs an event source")
        else:
            if event_claimed:
                raise ValueError(
                    "State aggregates require a state source; use event_count for events"
                )
            signature = signatures.get((source.source.fact_type, source.source.where))
            if type(signature) is not ProducerValueSignature:
                raise ValueError("State aggregate source needs a staged value contract")
            ProducerValueSignature.__post_init__(signature)
            contract = signature.value_contract
            required_kind = "boolean" if feature.aggregation == "true_duration" else "numeric"
            if contract.kind != required_kind:
                raise ValueError(f"{feature.aggregation} needs a {required_kind} state")
        result = object.__new__(StagedCausalAggregateFeature)
        object.__setattr__(result, "declaration", feature)
        object.__setattr__(result, "source", source)
        object.__setattr__(result, "value_contract", contract)
        staged.append(result)
    return tuple(staged)
