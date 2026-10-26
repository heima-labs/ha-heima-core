"""Compose exact Layer-0 state/event short-term buffer horizon requirements."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.timing import Window
from .history_view_requirement_staging import (
    BufferStream,
    EventBufferStream,
    StateBufferStream,
)
from .producer_staging import ComposedFactProducers

_DEFAULT_HORIZON_SECONDS = 15 * 60


@dataclass(frozen=True, slots=True)
class BufferRequirement:
    stream: BufferStream
    horizon: Window

    def __post_init__(self) -> None:
        if type(self.stream) is StateBufferStream:
            StateBufferStream.__post_init__(self.stream)
        elif type(self.stream) is EventBufferStream:
            EventBufferStream.__post_init__(self.stream)
        else:
            raise TypeError("Buffer requirement needs a state or event stream")
        if type(self.horizon) is not Window:
            raise TypeError("Buffer requirement needs a positive Window")
        object.__setattr__(self, "horizon", Window(self.horizon.seconds))


@dataclass(frozen=True, slots=True, init=False)
class StagedBufferHorizons:
    all_horizons: Mapping[BufferStream, Window]
    state_horizons: Mapping[FactIdentityKey, Window]
    event_horizons: Mapping[EventBufferStream, Window]

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Compose buffer horizons from staged producers")


def stage_buffer_requirements(
    requirements: tuple[BufferRequirement, ...],
    producers: ComposedFactProducers,
) -> StagedBufferHorizons:
    """Apply the 15-minute floor and every declared horizon per exact stream.

    Every composed producer has a default retained stream. Duplicate reads of
    one stream contribute their maximum; there is no invented global cap.
    """
    if type(requirements) is not tuple or type(producers) is not ComposedFactProducers:
        raise TypeError("Buffer staging needs a tuple and composed producers")
    state: dict[FactIdentityKey, Window] = {}
    events: dict[EventBufferStream, Window] = {}
    for claim in producers.state_claims:
        state[state_identity_key(claim.fact_type, claim.where)] = Window(_DEFAULT_HORIZON_SECONDS)
    for event_claim in producers.event_claims:
        events[EventBufferStream(event_claim.fact_type, event_claim.where)] = Window(
            _DEFAULT_HORIZON_SECONDS
        )
    for requirement in requirements:
        if type(requirement) is not BufferRequirement:
            raise TypeError("Buffer staging needs concrete requirements")
        BufferRequirement.__post_init__(requirement)
        stream = requirement.stream
        if type(stream) is StateBufferStream:
            key = stream.key
            if key not in state:
                raise ValueError("Buffer state stream has no exact producer")
            state[key] = Window(max(state[key].seconds, requirement.horizon.seconds))
        else:
            assert type(stream) is EventBufferStream
            if stream not in events:
                raise ValueError("Buffer event stream has no exact producer")
            events[stream] = Window(max(events[stream].seconds, requirement.horizon.seconds))
    all_horizons: dict[BufferStream, Window] = {
        StateBufferStream(key): horizon for key, horizon in state.items()
    }
    for stream, horizon in events.items():
        all_horizons[stream] = horizon
    result = object.__new__(StagedBufferHorizons)
    object.__setattr__(result, "all_horizons", MappingProxyType(all_horizons))
    object.__setattr__(result, "state_horizons", MappingProxyType(state))
    object.__setattr__(result, "event_horizons", MappingProxyType(events))
    return result
