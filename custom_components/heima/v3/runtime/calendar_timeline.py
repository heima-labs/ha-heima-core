"""Layer-0 raw calendar normalization and per-entity timeline snapshots."""

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.timing import CalendarWindow, Window
from .read_binding_inventory import CalendarWindowReadBinding


@dataclass(frozen=True, slots=True)
class RawCalendarEvent:
    start: object
    end: object
    summary: object


@dataclass(frozen=True, slots=True)
class CalendarEventDiagnostic:
    event_index: int
    reason: Literal["invalid_boundary", "invalid_interval", "invalid_summary"]


@dataclass(frozen=True, slots=True)
class CalendarWindowRead:
    status: Literal["ready", "failed"]
    windows: tuple[CalendarWindow, ...]
    refreshed_at: EvidenceInstant | None

    def __post_init__(self) -> None:
        if self.status not in ("ready", "failed"):
            raise ValueError("Calendar read has an unknown status")
        if self.status == "failed" and self.windows:
            raise ValueError("Failed calendar read cannot expose windows")
        if self.refreshed_at is not None:
            parse_instant(self.refreshed_at)


def _normalize_bounds(
    start: object, end: object, local_zone: ZoneInfo
) -> tuple[EvidenceInstant, EvidenceInstant] | None:
    if type(start) is date and type(end) is date:
        first = datetime.combine(start, time.min, tzinfo=local_zone)
        last = datetime.combine(end, time.min, tzinfo=local_zone)
    elif type(start) is datetime and type(end) is datetime:
        if start.utcoffset() is None or end.utcoffset() is None:
            return None
        first, last = start, end
    else:
        return None
    try:
        return format_instant(first), format_instant(last)
    except ValueError, OverflowError:
        return None


def normalize_calendar_events(
    entity_id: str,
    events: tuple[RawCalendarEvent, ...],
    local_zone: ZoneInfo,
) -> tuple[tuple[CalendarWindow, ...], tuple[CalendarEventDiagnostic, ...]]:
    """Discard one invalid event without losing usable siblings or raw text."""
    CalendarWindowReadBinding(entity_id)
    if type(events) is not tuple or not isinstance(local_zone, ZoneInfo):
        raise TypeError("Calendar normalization requires events and an HA local zone")
    windows: list[CalendarWindow] = []
    diagnostics: list[CalendarEventDiagnostic] = []
    for index, raw in enumerate(events):
        if type(raw) is not RawCalendarEvent:
            diagnostics.append(CalendarEventDiagnostic(index, "invalid_boundary"))
            continue
        if type(raw.summary) is not str:
            diagnostics.append(CalendarEventDiagnostic(index, "invalid_summary"))
            continue
        bounds = _normalize_bounds(raw.start, raw.end, local_zone)
        if bounds is None:
            diagnostics.append(CalendarEventDiagnostic(index, "invalid_boundary"))
            continue
        if bounds[1] <= bounds[0]:
            diagnostics.append(CalendarEventDiagnostic(index, "invalid_interval"))
            continue
        windows.append(CalendarWindow(bounds[0], bounds[1], raw.summary, entity_id))
    return tuple(windows), tuple(diagnostics)


class CalendarTimeline:
    """Process-local last refresh only; the async provider lives at the HA edge."""

    def __init__(self, entities: tuple[str, ...], local_zone: ZoneInfo) -> None:
        if type(entities) is not tuple or not isinstance(local_zone, ZoneInfo):
            raise TypeError("Calendar cache requires staged entities and an HA local zone")
        if len(set(entities)) != len(entities):
            raise ValueError("Calendar cache has duplicate entities")
        for entity_id in entities:
            CalendarWindowReadBinding(entity_id)
        self._local_zone = local_zone
        self._snapshots: dict[str, CalendarWindowRead] = {
            entity_id: CalendarWindowRead("failed", (), None) for entity_id in entities
        }
        self._refresh_attempted: set[str] = set()

    def _require(self, entity_id: str) -> CalendarWindowRead:
        try:
            return self._snapshots[entity_id]
        except KeyError as error:
            raise ValueError("Calendar entity was not registered") from error

    def replace_success(
        self, entity_id: str, events: tuple[RawCalendarEvent, ...], refreshed_at: EvidenceInstant
    ) -> tuple[CalendarEventDiagnostic, ...]:
        self._require(entity_id)
        parse_instant(refreshed_at)
        windows, diagnostics = normalize_calendar_events(entity_id, events, self._local_zone)
        self._snapshots[entity_id] = CalendarWindowRead("ready", windows, refreshed_at)
        self._refresh_attempted.add(entity_id)
        return diagnostics

    def replace_failure(self, entity_id: str) -> None:
        previous = self._require(entity_id)
        self._snapshots[entity_id] = CalendarWindowRead("failed", (), previous.refreshed_at)
        self._refresh_attempted.add(entity_id)

    def has_initial_refresh(self, entity_id: str) -> bool:
        """A startup fetch attempt completed, even if its read failed."""
        self._require(entity_id)
        return entity_id in self._refresh_attempted

    def snapshot(self, entity_id: str) -> CalendarWindowRead:
        """Expose the immutable current timeline for refresh planning."""
        return self._require(entity_id)

    def active_now(self, entity_id: str, now: EvidenceInstant) -> CalendarWindowRead:
        snapshot = self._require(entity_id)
        parse_instant(now)
        if snapshot.status == "failed":
            return snapshot
        windows = tuple(item for item in snapshot.windows if item.start <= now < item.end)
        return CalendarWindowRead("ready", windows, snapshot.refreshed_at)

    def upcoming_starts_within(
        self, entity_id: str, now: EvidenceInstant, horizon: Window
    ) -> CalendarWindowRead:
        snapshot = self._require(entity_id)
        end = derive_instant(now, horizon)
        if isinstance(end, Unrepresentable):
            raise ValueError("Calendar horizon cannot be represented")
        if snapshot.status == "failed":
            return snapshot
        windows = tuple(item for item in snapshot.windows if now < item.start <= end)
        return CalendarWindowRead("ready", windows, snapshot.refreshed_at)
