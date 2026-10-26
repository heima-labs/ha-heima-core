"""Stage an exact Layer-3 state transition anchor and its evidence filters."""

from dataclasses import dataclass

from ..contracts.payloads import PayloadValidationError, freeze_house_fact_value
from .learning_fact_slot import FactSlot, ResolvedFactSlot, resolve_state_fact_slot
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class StateTransitionAnchor:
    source: FactSlot
    from_values: tuple[object, ...] | None = None
    to_values: tuple[object, ...] | None = None


@dataclass(frozen=True, slots=True, init=False)
class StagedStateTransitionAnchor:
    declaration: StateTransitionAnchor
    source: ResolvedFactSlot
    from_values: tuple[object, ...] | None
    to_values: tuple[object, ...] | None

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a state transition anchor before use")


def _freeze_filters(values: tuple[object, ...] | None) -> tuple[object, ...] | None:
    if values is None:
        return None
    if type(values) is not tuple:
        raise TypeError("State transition filter must be an immutable tuple or None")
    frozen: list[object] = []
    for value in values:
        if value is not None and type(value) not in (str, int, float, bool, dict, list):
            raise ValueError("State transition filter has an unsupported EvidenceValue")
        try:
            frozen.append(freeze_house_fact_value(value).value)
        except PayloadValidationError as error:
            raise ValueError("State transition filter has an invalid EvidenceValue") from error
    return tuple(frozen)


def stage_state_transition_anchor(
    anchor: StateTransitionAnchor,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> StagedStateTransitionAnchor:
    """Resolve a state source; filter matching remains with SampleBinding."""
    if type(anchor) is not StateTransitionAnchor:
        raise TypeError("StateTransitionAnchor staging needs a concrete declaration")
    source = resolve_state_fact_slot(anchor.source, producers, room_ids=room_ids, zone_ids=zone_ids)
    from_values = _freeze_filters(anchor.from_values)
    to_values = _freeze_filters(anchor.to_values)
    staged = object.__new__(StagedStateTransitionAnchor)
    object.__setattr__(staged, "declaration", anchor)
    object.__setattr__(staged, "source", source)
    object.__setattr__(staged, "from_values", from_values)
    object.__setattr__(staged, "to_values", to_values)
    return staged
