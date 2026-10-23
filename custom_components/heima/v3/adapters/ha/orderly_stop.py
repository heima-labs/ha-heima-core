"""HA shutdown ordering over matched intake, accounting and SQLite owners."""

from collections.abc import Awaitable, Callable

from ...contracts.cycle_commit import CycleCommitMarker
from ...contracts.instants import EvidenceInstant, parse_instant
from ...runtime.previous_cycle import PreviousCycleOwner
from ...storage.accounting_inventory import AccountingInventory
from ...storage.sqlite_clean_shutdown import (
    CleanCycleMarker,
    CleanMarkerWriteResult,
    RecordCleanCycleMarker,
)
from ...storage.startup_interruption_gate import StartupInterruptionGate
from ...storage.writer_host import SQLiteWriterHost, TransactionResult
from .clock_recurrence import ProducerAccountingState


class HAOrderlyStop:
    """Quiesce first; then freeze, drain, stop and optionally mark a clean cycle.

    The future active producer coordinator owns the three lifecycle ports and
    the truth of producer completeness and last matched batch. With the
    unavailable-producer port, the observation stop cannot be recorded.
    """

    def __init__(
        self,
        gate: StartupInterruptionGate,
        inventory: AccountingInventory,
        host: SQLiteWriterHost,
        previous: PreviousCycleOwner,
        *,
        quiesce_intake: Callable[[], Awaitable[None]],
        stop_clock_recurrence: Callable[[], Awaitable[None]],
        stop_recovery_checkpoint_recurrence: Callable[[], Awaitable[None]],
        drain_accepted: Callable[[], Awaitable[None]],
        read_producer_accounting: Callable[[EvidenceInstant], ProducerAccountingState],
        read_last_clean_cycle: Callable[[], tuple[CycleCommitMarker, str] | None],
    ) -> None:
        if type(gate) is not StartupInterruptionGate or type(inventory) is not AccountingInventory:
            raise TypeError("Orderly stop requires its gate and accounting inventory")
        if type(host) is not SQLiteWriterHost or type(previous) is not PreviousCycleOwner:
            raise TypeError("Orderly stop requires its worker and previous-cycle owner")
        if not all(
            callable(port)
            for port in (
                quiesce_intake,
                stop_clock_recurrence,
                stop_recovery_checkpoint_recurrence,
                drain_accepted,
                read_producer_accounting,
                read_last_clean_cycle,
            )
        ):
            raise TypeError("Orderly stop requires lifecycle and proof ports")
        self._gate = gate
        self._inventory = inventory
        self._host = host
        self._previous = previous
        self._quiesce_intake = quiesce_intake
        self._stop_clock_recurrence = stop_clock_recurrence
        self._stop_recovery_checkpoint_recurrence = stop_recovery_checkpoint_recurrence
        self._drain_accepted = drain_accepted
        self._read_producer_accounting = read_producer_accounting
        self._read_last_clean_cycle = read_last_clean_cycle
        self._run_id: str | None = None
        self._observed_at: EvidenceInstant | None = None
        self._stop_failed = False
        self._stop_durable = False
        self._marker: RecordCleanCycleMarker | None = None
        self._marker_failed = False
        self._complete = False
        self._busy = False

    async def begin(self, run_id: str, observed_at: EvidenceInstant) -> None:
        if self._run_id is not None or self._busy:
            raise RuntimeError("Orderly drain has already begun")
        if type(run_id) is not str or not run_id:
            raise ValueError("Orderly stop requires a nonempty run ID")
        parse_instant(observed_at)
        self._busy = True
        try:
            await self._quiesce_intake()
            await self._stop_clock_recurrence()
            await self._stop_recovery_checkpoint_recurrence()
            self._gate.begin_orderly_drain(self._inventory, run_id, observed_at)
            self._run_id = run_id
            self._observed_at = observed_at
        finally:
            self._busy = False

    async def finish(self) -> bool:
        """Return true after durable stop; false means no clean-cycle marker.

        A failed or uncertain write remains an exact intent for the next call.
        Caller closes the host after this method or after a failed shutdown.
        """
        if self._run_id is None or self._observed_at is None:
            raise RuntimeError("Orderly drain has not begun")
        if self._busy or self._complete:
            raise RuntimeError("Orderly stop is active or complete")
        self._busy = True
        try:
            if not self._stop_durable:
                await self._drain_accepted()
                proof = self._read_producer_accounting(self._observed_at)
                if type(proof) is not ProducerAccountingState:
                    raise TypeError("Orderly stop requires a producer accounting state")
                ProducerAccountingState.__post_init__(proof)
                attempt = self._gate.dispatch_stop(
                    self._host,
                    inventory_complete=proof.inventory_complete,
                    producer_blocked_at=proof.producer_blocked_at,
                    retry_failed=self._stop_failed,
                )
                try:
                    completion = await self._host.wait(attempt)
                except BaseException:
                    completion = await self._host.wait(attempt)
                    self._gate.settle_stop(self._host, attempt, completion)
                    self._stop_failed = completion.error is not None
                    self._stop_durable = completion.error is None
                    raise
                self._gate.settle_stop(self._host, attempt, completion)
                if completion.error is not None:
                    self._stop_failed = True
                    raise RuntimeError("Orderly observation stop failed") from completion.error
                self._stop_failed = False
                self._stop_durable = True
            if self._marker is None:
                last = self._read_last_clean_cycle()
                if last is None:
                    self._complete = True
                    return False
                if type(last) is not tuple or len(last) != 2:
                    raise TypeError("Last clean cycle proof requires marker and generation")
                cycle, generation_id = last
                if type(cycle) is not CycleCommitMarker:
                    raise TypeError("Last clean cycle requires a completed marker")
                CycleCommitMarker.__post_init__(cycle)
                self._marker = RecordCleanCycleMarker(
                    CleanCycleMarker(
                        self._run_id, cycle.cycle_id, cycle.completed_at, generation_id
                    ),
                    self._gate.require_durable_stop().stopped_at,
                    self._previous.snapshot(),
                )
            operation = self._marker
            assert operation is not None

            def write(connection):
                result = operation(connection)
                return TransactionResult(result, result.recorded)

            marker_attempt = self._host.dispatch(
                "clean_shutdown", write, write_pending=True, retry_failed=self._marker_failed
            )
            try:
                marker_completion = await self._host.wait(marker_attempt)
            except BaseException:
                marker_completion = await self._host.wait(marker_attempt)
                self._host.settle(
                    marker_attempt,
                    marker_completion,
                    retained=marker_completion.error is not None,
                )
                self._marker_failed = marker_completion.error is not None
                self._complete = marker_completion.error is None
                raise
            self._host.settle(
                marker_attempt,
                marker_completion,
                retained=marker_completion.error is not None,
            )
            if marker_completion.error is not None:
                self._marker_failed = True
                raise RuntimeError("Clean shutdown marker failed") from marker_completion.error
            if type(marker_completion.value) is not CleanMarkerWriteResult:
                raise RuntimeError("Clean shutdown marker lost its SQL receipt")
            self._marker_failed = False
            self._complete = True
            return True
        finally:
            self._busy = False
