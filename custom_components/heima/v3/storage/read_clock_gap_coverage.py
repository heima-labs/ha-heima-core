"""Read persisted clock-gap boundaries as partial historical coverage."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.history_intervals import HistoryInterval
from ..contracts.observation import ObservationCoverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from .clock_gaps import ClockGapBoundaryReceipt


@dataclass(frozen=True, slots=True)
class ReadClockGapCoverage:
    """Project every durable clock gap; caller owns pending-boundary inventory.

    A missing closing row means an open gap, not an implicit clock recovery.
    A closing row without an opening is inconsistent metadata. This reader
    cannot prove the caller's matching writer settlement or process coverage.
    """

    request: HistoryInterval
    pending_boundaries_acknowledged: bool

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("Clock coverage requires a bounded request")
        HistoryInterval.__post_init__(self.request)
        if type(self.pending_boundaries_acknowledged) is not bool:
            raise TypeError("Clock boundary acknowledgement requires a boolean")

    def __call__(self, connection: Connection) -> ObservationCoverage:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Clock coverage requires an explicit transaction")
        trustworthy = self.pending_boundaries_acknowledged
        gaps: list[ObservationGap] = []
        cursor = connection.execute(
            """SELECT gap_id, boundary, when_utc, includes_boundary
               FROM clock_gap_boundaries_v1 ORDER BY gap_id, boundary"""
        )
        try:
            rows = tuple(cursor)
        finally:
            cursor.close()
        by_id: dict[str, dict[str, ClockGapBoundaryReceipt]] = {}
        for gap_id, boundary, when, included in rows:
            try:
                if type(included) is not int or included not in (0, 1):
                    raise ValueError("Clock boundary inclusion is malformed")
                receipt = ClockGapBoundaryReceipt(gap_id, boundary, when, bool(included))
                entries = by_id.setdefault(gap_id, {})
                if boundary in entries:
                    raise ValueError("Clock gap repeats a boundary")
                entries[boundary] = receipt
            except TypeError, ValueError:
                trustworthy = False
        for entries in by_id.values():
            opening = entries.get("opening")
            closing = entries.get("closing")
            if opening is None:
                trustworthy = False
                continue
            if closing is not None and (
                closing.when < opening.when
                or (
                    closing.when == opening.when
                    and not (opening.includes_boundary and closing.includes_boundary)
                )
            ):
                trustworthy = False
                continue
            if opening.when > self.request.end or (
                opening.when == self.request.end
                and not (opening.includes_boundary and self.request.include_end)
            ):
                continue
            end = self.request.end if closing is None else closing.when
            include_end = self.request.include_end if closing is None else closing.includes_boundary
            gaps.append(
                ObservationGap(
                    HistoryInterval(opening.when, end, opening.includes_boundary, include_end),
                    "clock_discontinuity",
                )
            )
        return assess_observation_coverage(
            self.request, tuple(gaps), metadata_trustworthy=trustworthy
        )
