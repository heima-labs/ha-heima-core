"""Stage an event occurrence anchor against an exact event producer."""

from dataclasses import dataclass

from ..contracts.payloads import PayloadValidationError, freeze_house_fact_value
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_event_fact_slot
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class EventOccurrenceAnchor:
    source: FactSlot
    values: tuple[object, ...] | None = None


@dataclass(frozen=True, slots=True, init=False)
class StagedEventOccurrenceAnchor:
    declaration: EventOccurrenceAnchor
    source: ResolvedFactSlot
    values: tuple[object, ...] | None

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage an event occurrence anchor before use")


def stage_event_occurrence_anchor(
    anchor: EventOccurrenceAnchor,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> StagedEventOccurrenceAnchor:
    """Resolve one event source and freeze optional occurrence filters."""
    if type(anchor) is not EventOccurrenceAnchor:
        raise TypeError("Event occurrence anchor needs a concrete declaration")
    source = resolve_event_fact_slot(anchor.source, producers, room_ids=room_ids, zone_ids=zone_ids)
    values = anchor.values
    if values is not None:
        if type(values) is not tuple:
            raise TypeError("Event occurrence filter must be an immutable tuple or None")
        frozen: list[object] = []
        for value in values:
            if value is not None and type(value) not in (str, int, float, bool, dict, list):
                raise ValueError("Event occurrence filter has an unsupported EvidenceValue")
            try:
                frozen.append(freeze_house_fact_value(value).value)
            except PayloadValidationError as error:
                raise ValueError("Event occurrence filter has an invalid EvidenceValue") from error
        values = tuple(frozen)
    staged = object.__new__(StagedEventOccurrenceAnchor)
    object.__setattr__(staged, "declaration", anchor)
    object.__setattr__(staged, "source", source)
    object.__setattr__(staged, "values", values)
    return staged
