"""Bound durable observation completeness by the accounted watermark."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import validate_instant
from ..contracts.observation import ObservationCoverage


@dataclass(frozen=True, slots=True)
class ReadContinuityWatermarkCoverage:
    request: HistoryInterval
    pending_accounting_acknowledged: bool

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("Continuity watermark read requires a bounded request")
        HistoryInterval.__post_init__(self.request)
        if type(self.pending_accounting_acknowledged) is not bool:
            raise TypeError("Continuity accounting acknowledgement must be boolean")

    def __call__(self, connection: Connection) -> ObservationCoverage:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Continuity watermark read requires an explicit transaction")
        cursor = connection.execute(
            "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
        )
        try:
            row = cursor.fetchone()
        finally:
            cursor.close()
        if row is not None:
            try:
                observed_at = validate_instant(row[0])
            except TypeError, ValueError:
                observed_at = None
        else:
            observed_at = None
        if (
            self.pending_accounting_acknowledged
            and observed_at is not None
            and observed_at >= self.request.end
        ):
            return ObservationCoverage("complete", (), None)
        return ObservationCoverage(
            "incomplete", ("continuity_metadata_unknown",), self.request.start
        )
