"""Process-scope history coverage from all persisted interruption generations."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import parse_instant
from ..contracts.observation import ObservationCoverage, combine_observation_coverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from .sqlite_process_interruption import (
    ProcessInterruptionClosure,
    ProcessInterruptionOpening,
)


@dataclass(frozen=True, slots=True)
class ReadProcessInterruptionCoverage:
    """Read every intersecting persisted gap, fenced by the current startup gate.

    The gate supplies its own conservative current-gap projection. A committed
    closure whose acknowledgement was lost cannot silently become complete.
    Other clock, overflow and required-stream metadata remain the caller's duty.
    """

    request: HistoryInterval
    opening: ProcessInterruptionOpening
    closure: ProcessInterruptionClosure | None
    current_coverage: ObservationCoverage
    metadata_trustworthy: bool

    def __call__(self, connection: Connection) -> ObservationCoverage:
        if not connection.in_transaction:
            raise RuntimeError("Process history read requires an explicit transaction")
        cursor = connection.execute(
            """SELECT interruption_id, start_at, closed_at, closed_cycle_id, open_slot
               FROM process_interruptions_v1
               ORDER BY interruption_id"""
        )
        trustworthy = self.metadata_trustworthy
        found_current = False
        gaps: list[ObservationGap] = []
        try:
            for (
                interruption_id,
                start_at,
                closed_at,
                closed_cycle_id,
                open_slot,
            ) in cursor:
                if interruption_id == self.opening.interruption_id:
                    found_current = True
                    if start_at != self.opening.start_at:
                        trustworthy = False
                    if closed_at is not None:
                        try:
                            parse_instant(closed_at)
                        except (TypeError, ValueError):
                            trustworthy = False
                    if self.closure is not None and (
                        closed_at != self.closure.closed_at
                        or closed_cycle_id != self.closure.closed_cycle_id
                        or open_slot is not None
                    ):
                        trustworthy = False
                    # The gate's matched settlement, not SQL visibility alone,
                    # owns the current gap. An uncertain COMMIT stays open.
                    continue
                if open_slot is not None:
                    # A foreign open row means this gate is stale or the store
                    # is inconsistent, even if it starts after this read.
                    trustworthy = False
                    continue
                if closed_at is None or closed_cycle_id is None:
                    trustworthy = False
                    continue
                try:
                    parse_instant(closed_at)
                    if start_at is None:
                        if self.request.start < closed_at:
                            trustworthy = False
                        continue
                    parse_instant(start_at)
                    # Validate every stored boundary before clipping; malformed
                    # text must not disappear through a lexical SQL range filter.
                    if closed_at <= self.request.start or start_at > self.request.end:
                        continue
                    gaps.append(
                        ObservationGap(
                            HistoryInterval(start_at, closed_at, True, False),
                            "process_interruption",
                        )
                    )
                except (TypeError, ValueError):
                    trustworthy = False
        finally:
            cursor.close()
        if not found_current:
            trustworthy = False
        prior = assess_observation_coverage(
            self.request, tuple(gaps), metadata_trustworthy=trustworthy
        )
        return combine_observation_coverage(self.current_coverage, (prior,))
