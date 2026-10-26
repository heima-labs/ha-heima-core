"""Stage a Layer-3 time-to-event target against an exact event producer."""

from dataclasses import dataclass

from ..contracts.payloads import PayloadValidationError, freeze_house_fact_value
from ..contracts.timing import Window
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_event_fact_slot
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class TimeToEventOutcome:
    source: FactSlot
    horizon: Window
    values: tuple[object, ...] | None = None


@dataclass(frozen=True, slots=True, init=False)
class StagedTimeToEventOutcome:
    declaration: TimeToEventOutcome
    source: ResolvedFactSlot
    values: tuple[object, ...] | None

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a time-to-event outcome before use")


def stage_time_to_event_outcome(
    outcome: TimeToEventOutcome,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> StagedTimeToEventOutcome:
    """Validate declaration only; right-censoring needs historical coverage."""
    if type(outcome) is not TimeToEventOutcome:
        raise TypeError("Time-to-event staging needs a concrete declaration")
    if type(outcome.horizon) is not Window:
        raise TypeError("Time-to-event horizon must be a Window")
    Window(outcome.horizon.seconds)
    source = resolve_event_fact_slot(
        outcome.source, producers, room_ids=room_ids, zone_ids=zone_ids
    )
    values = outcome.values
    if values is not None:
        if type(values) is not tuple:
            raise TypeError("Time-to-event filter must be an immutable tuple or None")
        frozen: list[object] = []
        for value in values:
            if value is not None and type(value) not in (str, int, float, bool, dict, list):
                raise ValueError("Time-to-event filter has an unsupported EvidenceValue")
            try:
                frozen.append(freeze_house_fact_value(value).value)
            except PayloadValidationError as error:
                raise ValueError("Time-to-event filter has an invalid EvidenceValue") from error
        values = tuple(frozen)
    staged = object.__new__(StagedTimeToEventOutcome)
    object.__setattr__(staged, "declaration", outcome)
    object.__setattr__(staged, "source", source)
    object.__setattr__(staged, "values", values)
    return staged
