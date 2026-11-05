"""Exact-stream short-term event retention with an open-start time window."""

from collections import deque
from collections.abc import Mapping
from types import MappingProxyType

from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.timing import Window
from .history_view_requirement_staging import EventBufferStream
from .pending_facts import PreparedPendingFact

_DEFAULT_HORIZON_SECONDS = 15 * 60


class EventOccurrenceBuffer:
    """Retain already authorized occurrences; caller serializes append/maintenance.

    Raw snapshots do not certify observation coverage or expose policy reads.
    The caller forwards each authorized event to the buffer and ordered durable
    queue before another admission, and runs maintenance outside evaluation.
    """

    def __init__(self, horizons: Mapping[EventBufferStream, Window]) -> None:
        owned: dict[EventBufferStream, Window] = {}
        for stream, horizon in horizons.items():
            if type(stream) is not EventBufferStream:
                raise TypeError("Event buffer needs exact registered event streams")
            EventBufferStream.__post_init__(stream)
            if type(horizon) is not Window:
                raise TypeError("Event buffer horizon needs a Window")
            validated = Window(horizon.seconds)
            owned[stream] = Window(max(_DEFAULT_HORIZON_SECONDS, validated.seconds))
        self._horizons = MappingProxyType(owned)
        self._streams: dict[EventBufferStream, deque[PreparedPendingFact]] = {
            stream: deque() for stream in owned
        }
        self._last: PreparedPendingFact | None = None
        self._maintenance_when: EvidenceInstant | None = None

    def reconfigure(self, horizons: Mapping[EventBufferStream, Window]) -> None:
        """Replace registered streams while retaining unchanged history and horizon."""
        owned: dict[EventBufferStream, Window] = {}
        for stream, horizon in horizons.items():
            EventBufferStream.__post_init__(stream)
            validated = Window(horizon.seconds)
            owned[stream] = self._horizons.get(
                stream,
                Window(max(_DEFAULT_HORIZON_SECONDS, validated.seconds)),
            )
        self._horizons = MappingProxyType(owned)
        self._streams = {stream: self._streams.get(stream, deque()) for stream in owned}

    def _stream(self, stream: EventBufferStream) -> deque[PreparedPendingFact]:
        return self._streams[stream]

    def effective_horizon(self, stream: EventBufferStream) -> Window:
        self._stream(stream)
        return self._horizons[stream]

    def records(self, stream: EventBufferStream) -> tuple[PreparedPendingFact, ...]:
        """Raw immutable snapshot, not a completeness or policy-read result."""
        return tuple(self._stream(stream))

    def append(self, prepared: PreparedPendingFact) -> None:
        if prepared.candidate.kind != "event":
            raise ValueError("Event buffer cannot append state facts")
        fact, order = prepared.fact, prepared.candidate.order
        stream = self._stream(EventBufferStream(fact.fact_type, fact.where))
        when = fact.when
        parse_instant(when)
        if self._maintenance_when is not None and when < self._maintenance_when:
            raise ValueError("Event append predates the maintenance clock")
        previous = self._last
        if previous is not None:
            prior_order = previous.candidate.order
            if (order.cycle_id, order.ordinal) <= (
                prior_order.cycle_id,
                prior_order.ordinal,
            ):
                raise ValueError("Event append order must increase strictly")
            prior_when = previous.fact.when
            if order.cycle_id == prior_order.cycle_id:
                if when < prior_when:
                    raise ValueError("Event instant regresses within the cycle")
            elif when <= prior_when:
                raise ValueError("A later cycle must have a later instant")
        stream.append(prepared)
        self._last = prepared

    def maintain(self, now: EvidenceInstant) -> int:
        """Evict expired occurrences after the open left boundary, off path."""
        parse_instant(now)
        if self._maintenance_when is not None and now < self._maintenance_when:
            raise ValueError("Maintenance clock cannot regress")
        if self._last is not None and now < self._last.fact.when:
            raise ValueError("Maintenance cannot predate accepted records")
        removed = 0
        for stream, records in self._streams.items():
            while records:
                expiry = derive_instant(records[0].fact.when, self._horizons[stream])
                if isinstance(expiry, Unrepresentable) or expiry > now:
                    break
                records.popleft()
                removed += 1
        self._maintenance_when = now
        return removed
