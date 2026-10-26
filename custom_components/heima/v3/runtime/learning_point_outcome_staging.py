"""Stage a Layer-3 PointOutcome against an exact state producer claim.

This validates one outcome declaration only. SampleBinding admission must also
enforce the anchor-dependent horizon rule and historical coverage requirements.
"""

from dataclasses import dataclass

from ..contracts.timing import Window
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_state_fact_slot
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class PointOutcome:
    source: FactSlot
    horizon: Window | None


@dataclass(frozen=True, slots=True, init=False)
class StagedPointOutcome:
    declaration: PointOutcome
    source: ResolvedFactSlot

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a point outcome before use")


def stage_point_outcome(
    outcome: PointOutcome,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> StagedPointOutcome:
    """Resolve a point target without reading history or admitting a binding."""
    if type(outcome) is not PointOutcome:
        raise TypeError("PointOutcome staging needs a concrete declaration")
    if outcome.horizon is not None:
        if type(outcome.horizon) is not Window:
            raise TypeError("PointOutcome horizon must be a Window or None")
        Window(outcome.horizon.seconds)
    source = resolve_state_fact_slot(
        outcome.source, producers, room_ids=room_ids, zone_ids=zone_ids
    )
    staged = object.__new__(StagedPointOutcome)
    object.__setattr__(staged, "declaration", outcome)
    object.__setattr__(staged, "source", source)
    return staged
