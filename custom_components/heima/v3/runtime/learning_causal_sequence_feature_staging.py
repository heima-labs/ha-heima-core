"""Stage bounded state-change or event-occurrence sequence features."""

from dataclasses import dataclass

from ..contracts.fact_types import fact_type_matches
from ..contracts.timing import Window
from .learning_fact_slot import (
    FactSlot,
    ResolvedFactSlot,
    resolve_event_fact_slot,
    resolve_state_fact_slot,
)
from .learning_feature_metadata import validate_feature_metadata
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class CausalSequenceFeature:
    name: str
    source: FactSlot
    required: bool
    missing_representation_id: str | None
    window: Window
    max_items: int


@dataclass(frozen=True, slots=True, init=False)
class StagedCausalSequenceFeature:
    declaration: CausalSequenceFeature
    source: ResolvedFactSlot

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a causal sequence feature before use")


def stage_causal_sequence_features(
    features: tuple[CausalSequenceFeature, ...],
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
    missing_representation_ids: frozenset[str],
    max_sequence_items: int,
) -> tuple[StagedCausalSequenceFeature, ...]:
    """Validate declaration bounds and exact source claims, before history reads."""
    if type(features) is not tuple:
        raise TypeError("Causal sequence features need an immutable tuple")
    if type(max_sequence_items) is not int:
        raise TypeError("Causal sequence budget must be an integer")
    if max_sequence_items <= 0:
        raise ValueError("Causal sequence budget must be positive")

    names: set[str] = set()
    staged: list[StagedCausalSequenceFeature] = []
    for feature in features:
        if type(feature) is not CausalSequenceFeature:
            raise TypeError("Causal sequence needs a concrete declaration")
        validate_feature_metadata(
            feature.name,
            feature.required,
            feature.missing_representation_id,
            missing_representation_ids=missing_representation_ids,
        )
        if feature.name in names:
            raise ValueError("Causal sequence has a duplicate name")
        names.add(feature.name)
        if type(feature.window) is not Window:
            raise TypeError("Causal sequence window must be a Window")
        Window(feature.window.seconds)
        if type(feature.max_items) is not int:
            raise TypeError("Causal sequence max_items must be an integer")
        if not 1 <= feature.max_items <= max_sequence_items:
            raise ValueError("Causal sequence max_items exceeds its positive budget")
        source = _resolve_source(feature.source, producers, room_ids=room_ids, zone_ids=zone_ids)
        result = object.__new__(StagedCausalSequenceFeature)
        object.__setattr__(result, "declaration", feature)
        object.__setattr__(result, "source", source)
        staged.append(result)
    return tuple(staged)


def _resolve_source(
    source: FactSlot,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> ResolvedFactSlot:
    if type(source) is not FactSlot or type(producers) is not ComposedFactProducers:
        raise TypeError("Causal sequence needs a FactSlot and composed claims")
    FactSlot.__post_init__(source)
    event_claimed = any(
        fact_type_matches(claim.fact_type_pattern, source.fact_type)
        and claim.emission_kind == "event"
        for claim in producers.type_claims
    )
    resolver = resolve_event_fact_slot if event_claimed else resolve_state_fact_slot
    return resolver(source, producers, room_ids=room_ids, zone_ids=zone_ids)
