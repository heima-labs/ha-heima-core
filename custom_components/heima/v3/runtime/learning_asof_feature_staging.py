"""Stage named state as-of features before complete SampleBinding admission."""

from dataclasses import dataclass

from ..contracts.canonical_json import canonical_json_bytes
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_state_fact_slot
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class AsOfStateFeature:
    name: str
    source: FactSlot
    required: bool
    missing_representation_id: str | None


@dataclass(frozen=True, slots=True, init=False)
class StagedAsOfStateFeature:
    declaration: AsOfStateFeature
    source: ResolvedFactSlot

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage an as-of state feature before use")


def stage_asof_state_features(
    features: tuple[AsOfStateFeature, ...],
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
    missing_representation_ids: frozenset[str],
) -> tuple[StagedAsOfStateFeature, ...]:
    """Validate common feature metadata and exact state claims only."""
    if type(features) is not tuple:
        raise TypeError("As-of features need an immutable tuple")
    if type(missing_representation_ids) is not frozenset:
        raise TypeError("Missing representations need an immutable registry id set")
    for representation_id in missing_representation_ids:
        if type(representation_id) is not str:
            raise TypeError("Registered missing representation id must be text")
        if not representation_id:
            raise ValueError("Registered missing representation id must be nonempty text")
        canonical_json_bytes(representation_id)

    names: set[str] = set()
    staged: list[StagedAsOfStateFeature] = []
    for feature in features:
        if type(feature) is not AsOfStateFeature:
            raise TypeError("As-of feature needs a concrete declaration")
        if type(feature.name) is not str:
            raise TypeError("As-of feature name must be text")
        if not feature.name:
            raise ValueError("As-of feature name must be nonempty text")
        canonical_json_bytes(feature.name)
        if feature.name in names:
            raise ValueError("As-of feature has a duplicate name")
        names.add(feature.name)
        if type(feature.required) is not bool:
            raise TypeError("As-of feature requiredness must be boolean")
        if feature.required:
            if feature.missing_representation_id is not None:
                raise ValueError("A required feature cannot have a missing representation")
        elif feature.missing_representation_id is None:
            raise ValueError("An optional feature needs a missing representation")
        else:
            if type(feature.missing_representation_id) is not str:
                raise TypeError("Optional missing representation id must be text")
            if feature.missing_representation_id not in missing_representation_ids:
                raise ValueError("Optional feature needs a registered missing representation")
        source = resolve_state_fact_slot(
            feature.source, producers, room_ids=room_ids, zone_ids=zone_ids
        )
        result = object.__new__(StagedAsOfStateFeature)
        object.__setattr__(result, "declaration", feature)
        object.__setattr__(result, "source", source)
        staged.append(result)
    return tuple(staged)
