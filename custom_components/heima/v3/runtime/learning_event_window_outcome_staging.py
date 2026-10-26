"""Stage a historical event-window target with its exact producer source."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.timing import Window
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_event_fact_slot
from .producer_staging import ComposedFactProducers

EventWindowResult = Literal["occurred", "count"]


@dataclass(frozen=True, slots=True)
class EventWindowOutcome:
    source: FactSlot
    horizon: Window
    result: EventWindowResult


@dataclass(frozen=True, slots=True, init=False)
class StagedEventWindowOutcome:
    declaration: EventWindowOutcome
    source: ResolvedFactSlot
    result: EventWindowResult

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage an event window outcome before use")


def stage_event_window_outcome(
    outcome: EventWindowOutcome,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> StagedEventWindowOutcome:
    """Validate one event outcome declaration before history is read."""
    if type(outcome) is not EventWindowOutcome:
        raise TypeError("Event window outcome needs a concrete declaration")
    if type(outcome.horizon) is not Window:
        raise TypeError("Event window horizon must be a Window")
    Window(outcome.horizon.seconds)
    if type(outcome.result) is not str or outcome.result not in ("occurred", "count"):
        raise ValueError("Event window result must be occurred or count")
    source = resolve_event_fact_slot(
        outcome.source, producers, room_ids=room_ids, zone_ids=zone_ids
    )
    staged = object.__new__(StagedEventWindowOutcome)
    object.__setattr__(staged, "declaration", outcome)
    object.__setattr__(staged, "source", source)
    object.__setattr__(staged, "result", outcome.result)
    return staged
