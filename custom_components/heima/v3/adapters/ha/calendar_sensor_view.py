"""Freeze Layer-0 active calendar inputs for one Sensor intake cycle."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ...contracts.instants import EvidenceInstant, parse_instant
from ...runtime.calendar_timeline import CalendarTimeline
from .binding_reader import RawBindingInput


@dataclass(frozen=True, slots=True, init=False)
class CalendarCycleSensorView:
    """A fixed raw input result per declared calendar, including failures."""

    when: EvidenceInstant
    _by_entity: Mapping[str, RawBindingInput | None]

    def __init__(self) -> None:
        raise TypeError("Freeze calendar Sensor inputs through the timeline")

    def read(self, entity_id: str) -> RawBindingInput | None:
        try:
            return self._by_entity[entity_id]
        except KeyError as error:
            raise ValueError("Calendar entity was not declared for this cycle") from error


def freeze_calendar_sensor_inputs(
    timeline: CalendarTimeline, entities: tuple[str, ...], when: EvidenceInstant
) -> CalendarCycleSensorView:
    """Copy only pre-DAG active windows; later refreshes cannot alter a cycle."""
    if type(timeline) is not CalendarTimeline or type(entities) is not tuple:
        raise TypeError("Calendar Sensor view requires a timeline and declared entities")
    parse_instant(when)
    if len(set(entities)) != len(entities):
        raise ValueError("Calendar Sensor view has duplicate declarations")
    frozen: dict[str, RawBindingInput | None] = {}
    for entity_id in entities:
        result = timeline.active_now(entity_id, when)
        frozen[entity_id] = RawBindingInput(result.windows) if result.status == "ready" else None
    view = object.__new__(CalendarCycleSensorView)
    object.__setattr__(view, "when", when)
    object.__setattr__(view, "_by_entity", MappingProxyType(frozen))
    return view
