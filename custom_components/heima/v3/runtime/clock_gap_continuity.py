"""Project accounted clock corrections into process-local history continuity."""

from ..contracts.instants import EvidenceInstant
from ..storage.clock_gap_owner import ClockGapOwner
from ..storage.clock_gaps import ClockGapDurability
from .in_process_continuity import InProcessContinuity


class ClockGapContinuityBridge:
    """Report every owner correction before hot-history certification.

    The coordinator serializes `sync` with clock observation, writer settlement,
    and frozen history. Opening/closing intents affect coverage immediately;
    only the owner's two matched durable receipts acknowledge the boundary.
    This bridge does not dispatch SQL or establish HA intake freshness.
    """

    def __init__(self, gaps: ClockGapOwner, continuity: InProcessContinuity) -> None:
        if type(gaps) is not ClockGapOwner or type(continuity) is not InProcessContinuity:
            raise TypeError("Clock continuity needs its clock and process owners")
        self._gaps = gaps
        self._continuity = continuity
        self._reported: dict[str, tuple[EvidenceInstant, EvidenceInstant | None]] = {}
        self._acknowledged: set[str] = set()

    def sync(self) -> None:
        """Publish current intents and matched receipts, idempotently."""
        current = self._gaps.durabilities
        try:
            ids: set[str] = set()
            for state in current:
                if type(state) is not ClockGapDurability:
                    raise TypeError("Clock correction needs durable boundary state")
                ClockGapDurability.__post_init__(state)
                if state.gap_id in ids:
                    raise ValueError("Clock correction id occurs twice")
                ids.add(state.gap_id)
                self._sync_one(state)
            if set(self._reported) != ids:
                raise RuntimeError("A reported clock correction disappeared")
        except Exception:
            # No snapshot may certify a boundary lost during synchronization.
            self._continuity.invalidate_metadata()
            raise

    def _sync_one(self, state: ClockGapDurability) -> None:
        boundary_id = f"clock:{state.gap_id}"
        previous = self._reported.get(state.gap_id)
        if previous is None:
            self._continuity.open_gap(boundary_id, state.gap.start, "clock_discontinuity")
            previous = (state.gap.start, None)
            self._reported[state.gap_id] = previous
        if previous[0] != state.gap.start:
            raise ValueError("Clock correction opening changed")
        end = state.gap.end
        if previous[1] is not None and previous[1] != end:
            raise ValueError("Clock correction closing changed")
        if end is not None and previous[1] is None:
            self._continuity.close_gap(boundary_id, end)
            self._reported[state.gap_id] = (previous[0], end)
        if state.gap_id in self._acknowledged:
            return
        if state.opening_receipt is None:
            return
        if state.closing_receipt is None:
            return
        self._continuity.acknowledge(boundary_id)
        self._acknowledged.add(state.gap_id)
