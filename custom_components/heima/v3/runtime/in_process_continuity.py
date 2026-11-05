"""Process-local gap inventory for the frozen current-cycle history view.

The trusted intake and producer adapters must report every gap and settlement.
This owner never infers fresh intake or durable acknowledgement from a barrier.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.observation import ObservationGapReason
from ..contracts.observation_gaps import ObservationGap
from .history_view_requirement_staging import BufferStream, EventBufferStream, StateBufferStream
from .history_window_coverage import HistoryContinuityEvidence
from .intake_evidence import CompleteIntakeEvidence


@dataclass(slots=True)
class _GapBoundary:
    scope: BufferStream | None
    start: EvidenceInstant
    reason: ObservationGapReason
    end: EvidenceInstant | None = None
    acknowledged: bool = False


class InProcessContinuity:
    """Keep exact process/stream gap boundaries until the caller retires them.

    The caller serializes intake, boundary updates and snapshot with buffer append.
    ``establish_intake`` accepts only a complete HA intake evidence value for
    the generation bound at construction. The adapter remains responsible for
    the physical freshness and active-generation authority of that evidence.
    Boundary ids are unique for this process lifetime; uncertain acknowledgements
    remain pending. Pruning is deliberately absent until a staged horizon owner
    can prove that a boundary is outside every supported window.
    """

    def __init__(self, streams: Iterable[BufferStream], *, generation_id: str) -> None:
        if not generation_id:
            raise ValueError("Continuity generation id must be nonempty")
        canonical_json_bytes(generation_id)
        selected = tuple(streams)
        if any(type(stream) not in (StateBufferStream, EventBufferStream) for stream in selected):
            raise TypeError("Continuity streams must be exact buffer streams")
        if len(set(selected)) != len(selected):
            raise ValueError("Continuity streams must be unique")
        self._streams = frozenset(selected)
        self._generation_id = generation_id
        self._observing_since: EvidenceInstant | None = None
        self._boundaries: dict[str, _GapBoundary] = {}
        self._process_trustworthy = True
        self._stream_trustworthy = {stream: True for stream in selected}

    def reconfigure(self, streams: Iterable[BufferStream], *, generation_id: str) -> None:
        """Move to a generation without restarting process observation."""
        if not generation_id:
            raise ValueError("Continuity generation id must be nonempty")
        canonical_json_bytes(generation_id)
        selected = tuple(streams)
        if len(set(selected)) != len(selected):
            raise ValueError("Continuity streams must be unique")
        current = frozenset(selected)
        self._stream_trustworthy = {
            stream: self._stream_trustworthy.get(stream, True) for stream in selected
        }
        self._streams = current
        self._generation_id = generation_id

    def establish_intake(self, intake: CompleteIntakeEvidence) -> None:
        """Anchor observation to one complete current-generation intake."""
        if intake.generation_id != self._generation_id:
            raise ValueError("Fresh intake belongs to another generation")
        barrier = intake.barrier
        if type(barrier) is not CycleInputBarrier:
            raise TypeError("Fresh intake evidence needs a cycle barrier")
        CycleInputBarrier.__post_init__(barrier)
        if self._observing_since is not None:
            raise RuntimeError("Fresh intake is already established")
        self._observing_since = barrier.when

    def open_gap(
        self,
        boundary_id: str,
        start: EvidenceInstant,
        reason: ObservationGapReason,
        *,
        stream: BufferStream | None = None,
    ) -> None:
        if not boundary_id:
            raise ValueError("Gap boundary needs a nonempty id")
        parse_instant(start)
        ObservationGap(HistoryInterval(start, start, True, True), reason)
        if stream is not None and stream not in self._streams:
            raise ValueError("Gap stream is not registered")
        if boundary_id in self._boundaries:
            raise ValueError("Gap boundary id was already used")
        self._boundaries[boundary_id] = _GapBoundary(stream, start, reason)

    def close_gap(self, boundary_id: str, end: EvidenceInstant) -> None:
        boundary = self._require_boundary(boundary_id)
        parse_instant(end)
        if boundary.end is not None:
            raise RuntimeError("Gap is already closed")
        HistoryInterval(boundary.start, end, True, False)
        boundary.end = end

    def acknowledge(self, boundary_id: str) -> None:
        """Record matched durable settlement of both boundaries of a closed gap."""
        boundary = self._require_boundary(boundary_id)
        if boundary.end is None:
            raise RuntimeError("Cannot acknowledge an open gap")
        boundary.acknowledged = True

    def invalidate_metadata(self, *, stream: BufferStream | None = None) -> None:
        """Fail closed when a boundary or its settlement cannot be accounted for."""
        if stream is None:
            self._process_trustworthy = False
        elif stream in self._streams:
            self._stream_trustworthy[stream] = False
        else:
            raise ValueError("Gap stream is not registered")

    def snapshot(
        self, barrier: CycleInputBarrier, streams: Iterable[BufferStream]
    ) -> HistoryContinuityEvidence:
        CycleInputBarrier.__post_init__(barrier)
        selected = tuple(streams)
        if len(set(selected)) != len(selected) or any(
            stream not in self._streams for stream in selected
        ):
            raise ValueError("Continuity snapshot requires distinct registered streams")
        since = self._observing_since
        if since is not None and since > barrier.when:
            raise ValueError("Snapshot precedes fresh intake")
        process: list[ObservationGap] = []
        scoped: dict[BufferStream, list[ObservationGap]] = {stream: [] for stream in selected}
        process_trust = self._process_trustworthy and since is not None
        stream_trust = {stream: self._stream_trustworthy[stream] for stream in selected}
        for boundary in self._boundaries.values():
            if boundary.start > barrier.when:
                continue
            active_at_barrier = boundary.end is None or boundary.end > barrier.when
            end = boundary.end if boundary.end is not None else barrier.when
            if end > barrier.when:
                end = barrier.when
            gap = ObservationGap(
                HistoryInterval(boundary.start, end, True, active_at_barrier),
                boundary.reason,
            )
            if boundary.scope is None:
                process.append(gap)
                if not boundary.acknowledged:
                    process_trust = False
            elif boundary.scope in scoped:
                scoped[boundary.scope].append(gap)
                if not boundary.acknowledged:
                    stream_trust[boundary.scope] = False
        return HistoryContinuityEvidence(
            observing_since=since if since is not None else barrier.when,
            process_gaps=tuple(process),
            stream_gaps={stream: tuple(scoped[stream]) for stream in selected},
            process_metadata_trustworthy=process_trust,
            stream_metadata_trustworthy=stream_trust,
        )

    def _require_boundary(self, boundary_id: str) -> _GapBoundary:
        try:
            return self._boundaries[boundary_id]
        except KeyError as error:
            raise ValueError("Unknown gap boundary id") from error
