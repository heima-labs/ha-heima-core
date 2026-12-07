"""Queue, baseline and durable-write state for the active cycle."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from ..contracts.fact_state import FactIdentityKey
from ..storage.accounting_inventory import AccountingInventory
from ..storage.active_cycle_queue_owner import ActiveCycleQueueOwner
from ..storage.clock_gap_owner import ClockGapOwner
from ..storage.global_closure_sequence import GlobalClosureSequence
from ..storage.writer_host import SQLiteWriterHost
from .fact_retry_queue import FactRetryQueue
from .intake_evidence import CompleteIntakeEvidence
from .notification_pair_ingress import NotificationPairIngress
from .queue_loss import GlobalQueueLoss
from .retention_maintenance_owner import RetentionMaintenanceOwner
from .state_acceptance import CompletedCycleBoundary
from .state_buffer import StateTransitionBuffer
from .timing_clock import TimingClock

_LOGGER = logging.getLogger(__name__)


class ActiveCyclePersistenceOwner:
    """Own one cycle's retry, overflow closure, and progressive baseline."""

    _writer_host: SQLiteWriterHost
    _notification_pairs: NotificationPairIngress | None = None
    _close_interruption: Callable[[CompleteIntakeEvidence], Awaitable[None]]
    _queue: FactRetryQueue
    _accounting: AccountingInventory
    _gaps: ClockGapOwner
    _clock: TimingClock
    _buffer: StateTransitionBuffer
    _cycle_batch: ActiveCycleQueueOwner | None
    _baseline_keys: tuple[FactIdentityKey, ...]
    _seeded_keys: set[FactIdentityKey]
    _seed_cursor: int
    _baseline_loss: GlobalQueueLoss | None
    _baseline_epoch_id: str | None
    _run_id: str
    _epoch_id: str
    _epoch_number: int
    _global_closure: GlobalClosureSequence | None
    _global_closure_failed: bool
    _gap_retry_failed: bool
    _batch_retry_failed: bool
    _maintenance_retry_failed: bool
    _retention_maintenance: RetentionMaintenanceOwner
    _blocked: bool
    _closing_intake: CompleteIntakeEvidence | None
    _last_complete_intake: CompleteIntakeEvidence | None
    _interruption_closed: bool
    _pending_writes: list[
        tuple[ActiveCycleQueueOwner, CompletedCycleBoundary, CompleteIntakeEvidence | None]
    ]
    _write_lock: asyncio.Lock

    def _schedule_retry(self) -> None: ...
    def _request_writer(self) -> None: ...

    def _settle_discarded_baseline_epochs(self, epoch_ids: tuple[str, ...]) -> None:
        if self._baseline_epoch_id in epoch_ids:
            self._baseline_loss = None
            self._baseline_epoch_id = None
            self._seeded_keys.clear()

    def _next_baseline_target(self) -> FactIdentityKey | None:
        if self._baseline_loss is None or self._queue.pending_global_loss is not None:
            return None
        pending_keys = {
            key for batch, _, _ in self._pending_writes for key in batch.pending_seed_keys
        }
        count = len(self._baseline_keys)
        for offset in range(count):
            index = (self._seed_cursor + offset) % count
            key = self._baseline_keys[index]
            if key not in self._seeded_keys and key not in pending_keys:
                self._seed_cursor = (index + 1) % count
                return key
        return None

    def _forward_fusion(self, transition) -> None:
        batch = self._cycle_batch
        if batch is None:
            raise RuntimeError("Fusion transition outside an active batch")
        self._buffer.append(transition)
        batch.admit_state(transition)

    async def _try_global_close(self) -> bool:
        async with self._writer_host.exclusive():
            host = self._writer_host
            async with self._write_lock:
                sequence = self._global_closure
                if sequence is None:
                    return True
                attempt = sequence.dispatch_close(host, retry_failed=self._global_closure_failed)
            try:
                completion = await host.wait(attempt)
            except BaseException:
                completion = await host.wait(attempt)
                async with self._write_lock:
                    sequence.settle_close(
                        host, attempt, completion, retained=completion.error is not None
                    )
                raise
            async with self._write_lock:
                sequence.settle_close(
                    host, attempt, completion, retained=completion.error is not None
                )
                if completion.error is not None:
                    self._global_closure_failed = True
                    _LOGGER.error(
                        "Heima V3 global overflow closure remains pending: %s",
                        completion.error,
                    )
                    self._schedule_retry()
                    return False
                self._global_closure_failed = False
                self._global_closure = None
                self._epoch_number += 1
                self._epoch_id = self._run_id + "-overflow-" + str(self._epoch_number)
                return True

    async def _flush_pending_write(self) -> bool:
        host = self._writer_host
        try:
            while True:
                async with host.exclusive():
                    async with self._write_lock:
                        gap_attempt = self._gaps.dispatch(
                            retry_failed=self._gap_retry_failed or self._maintenance_retry_failed
                        )
                    if gap_attempt is None:
                        break
                    try:
                        gap_completion = await host.wait(gap_attempt)
                    except BaseException:
                        gap_completion = await host.wait(gap_attempt)
                        async with self._write_lock:
                            self._gaps.settle(gap_attempt, gap_completion)
                        raise
                    async with self._write_lock:
                        self._gaps.settle(gap_attempt, gap_completion)
                        if gap_completion.error is not None:
                            self._gap_retry_failed = True
                            _LOGGER.error("Heima V3 clock gap boundary remains pending")
                            self._schedule_retry()
                            return False
                        self._gap_retry_failed = False
            if not await self._try_global_close():
                return False
            async with host.exclusive():
                async with self._write_lock:
                    if not self._pending_writes:
                        return True
                    pending = tuple(self._pending_writes)
                    batches = tuple(batch for batch, _, _ in pending)
                    attempt, queue_attempt = ActiveCycleQueueOwner.dispatch_backlog(
                        batches,
                        retry_failed=self._batch_retry_failed or self._maintenance_retry_failed,
                    )
                interrupted: BaseException | None = None
                try:
                    completion = await host.wait(attempt)
                except BaseException as error:
                    completion = await host.wait(attempt)
                    interrupted = error
                async with self._write_lock:
                    ActiveCycleQueueOwner.settle_backlog(
                        batches, attempt, queue_attempt, completion
                    )
                    if completion.error is not None:
                        self._batch_retry_failed = True
                        _LOGGER.error("Heima V3 active batch remains pending")
                        self._schedule_retry()
                        if interrupted is not None:
                            raise interrupted
                        return False
                    self._batch_retry_failed = False
                    assert completion.value is not None
                    if completion.value.retention is not None:
                        self._retention_maintenance.on_batch(completion.value.retention)
                    del self._pending_writes[: len(pending)]
                    closures = tuple(
                        self._after_committed_batch(batch, intake) for batch, _, intake in pending
                    )
            interruption_attempted = False
            for close_intake, close_global in closures:
                if close_intake is not None:
                    if interruption_attempted:
                        close_intake = None
                    else:
                        interruption_attempted = True
                await self._finish_committed_batch(close_intake, close_global)
            if interrupted is not None:
                raise interrupted
            return True
        except BaseException:
            async with self._write_lock:
                self._blocked = True
            raise

    def _after_committed_batch(
        self, batch: ActiveCycleQueueOwner, intake: CompleteIntakeEvidence | None
    ) -> tuple[CompleteIntakeEvidence | None, bool]:
        if self._notification_pairs is not None:
            self._notification_pairs.on_batch_committed(batch.cycle_id)
        current_loss = self._queue.global_loss
        if current_loss is not None and current_loss is not self._baseline_loss:
            self._baseline_loss = current_loss
            self._baseline_epoch_id = self._epoch_id
            self._seeded_keys.clear()
        else:
            self._seeded_keys.update(batch.seeded_keys)
        if intake is not None and batch.marker_retained:
            self._last_complete_intake = intake
        should_close = (
            intake is not None and batch.marker_retained and not self._interruption_closed
        )
        if should_close and self._closing_intake is None:
            self._closing_intake = intake
        close_intake = self._closing_intake if should_close else None
        close_global = False
        if intake is not None and batch.marker_retained:
            loss = self._queue.global_loss
            snapshot = batch.append_snapshot
            if (
                loss is not None
                and self._global_closure is None
                and self._queue.pending_global_loss is None
                and snapshot is not None
                and intake.barrier.cycle_id > loss.invalidation_order.cycle_id
            ):
                self._global_closure = GlobalClosureSequence(
                    self._queue,
                    epoch_id=self._epoch_id,
                    expected_loss=loss,
                    intake=intake,
                    snapshot=snapshot,
                    accounting_run_id=self._run_id,
                    previously_accounted_through=self._accounting.retired_through,
                    inventory_complete=True,
                    producer_blocked_at=None,
                )
                close_global = True
        return close_intake, close_global

    async def _finish_committed_batch(
        self, close_intake: CompleteIntakeEvidence | None, close_global: bool
    ) -> None:
        if close_intake is not None:
            try:
                await self._close_interruption(close_intake)
            except Exception:
                _LOGGER.exception("Heima V3 process interruption closure pending")
            else:
                async with self._write_lock:
                    self._interruption_closed = True
        if close_global:
            await self._try_global_close()
