"""Exact event claims from staged Layer-4 casa transition adapters."""

from dataclasses import dataclass

from ..contracts.location import Location
from .producer_staging import EventProducerDeclaration, StaticStateClaim

_CASA = Location("casa")
_EPISODES_BY_STATE = {
    "occupancy": ("occupancy.departure", "occupancy.return"),
    "presence": ("presence.departure", "presence.return"),
}
_RESOLVER_KIND_BY_STATE = {"occupancy": "casa_occupancy", "presence": "presence"}


@dataclass(frozen=True, slots=True)
class StagedCasaTransitionAdapter:
    """A reviewed core adapter attached to one staged semantic state output."""

    state_output: StaticStateClaim
    resolver_kind_id: str

    def __post_init__(self) -> None:
        if type(self.state_output) is not StaticStateClaim:
            raise TypeError("Casa transition adapter needs a staged state output")
        if self.state_output.where != _CASA:
            raise ValueError("Casa transition adapter needs a reviewed casa state output")
        if self.state_output.fact_type not in _EPISODES_BY_STATE:
            raise ValueError("Casa transition adapter needs a reviewed casa state output")
        if self.resolver_kind_id != _RESOLVER_KIND_BY_STATE[self.state_output.fact_type]:
            raise ValueError("Casa transition adapter needs its reviewed resolver kind")


def casa_transition_event_declarations(
    adapters: tuple[StagedCasaTransitionAdapter, ...],
) -> tuple[EventProducerDeclaration, ...]:
    """Declare only installed adapters, using their staged persistent owner."""
    if type(adapters) is not tuple:
        raise TypeError("Casa transition adapters need an immutable tuple")
    seen: set[str] = set()
    declarations: list[EventProducerDeclaration] = []
    for adapter in adapters:
        if type(adapter) is not StagedCasaTransitionAdapter:
            raise TypeError("Casa transition adapter snapshot has a non-adapter")
        output = adapter.state_output
        if output.fact_type in seen:
            raise ValueError("Duplicate casa transition adapter")
        seen.add(output.fact_type)
        declarations.extend(
            EventProducerDeclaration(episode, _CASA, output.owner_id)
            for episode in _EPISODES_BY_STATE[output.fact_type]
        )
    return tuple(sorted(declarations, key=lambda event: event.fact_type))
