"""One completed overflow cycle with matched fact, loss and marker settlement."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.instants import EvidenceInstant
from ..runtime.fact_retry_queue import FactQueueAttempt, FactRetryQueue
from ..runtime.pending_cycle_marker import (
    PreparedPendingCycleMarker,
    prepare_pending_cycle_marker,
)
from ..runtime.pending_facts import PreparedPendingFact
from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.queue_loss import (
    GlobalQueueLoss,
    LossStreamBinding,
    validate_loss_stream_bindings,
)
from ..runtime.state_acceptance import AppendOrder, CompletedCycleBoundary
from .accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingItem,
    AccountingResolution,
)
from .cycle_append_accounting import CycleAppendAccounting, FullCycleAppendSnapshot
from .sqlite_baseline_validity import BaselineSeedWrite
from .sqlite_cycle_batch import CycleFactBatchWrite
from .sqlite_queue_attempt_batch import QueueAttemptBatchWrite
from .writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)


@dataclass(slots=True)
class _FactObligation:
    order: AppendOrder
    when: EvidenceInstant
    binding: LossStreamBinding
    item: AccountingItem
    prepared: PreparedPendingFact | None


class OverflowCycleOwner:
    """Account a loss-bearing cycle before queue ack, without coverage authority.

    This owner starts with an empty fact queue and accepts one completed cycle.
    Source and buffer admission belong to the caller. It refuses independent
    obligations and later-cycle admission; those need a wider coordinator. A
    failed worker can retry the same retained snapshot, but an intervening
    admission or uncertain older cycle is outside this owner's scope.
    """

    def __init__(
        self,
        queue: FactRetryQueue,
        inventory: AccountingInventory,
        host: SQLiteWriterHost,
        bindings: tuple[LossStreamBinding, ...],
        *,
        run_id: str,
        epoch_id: str | None = None,
        baseline_loss: GlobalQueueLoss | None = None,
        baseline_epoch_id: str | None = None,
    ) -> None:
        validate_loss_stream_bindings(bindings)
        if not run_id:
            raise ValueError("Overflow owner requires a nonempty run id")
        if queue.pending_orders or queue.stream_losses:
            raise RuntimeError("Overflow owner requires an empty fact queue")
        self._queue = queue
        self._inventory = inventory
        self._host = host
        self._bindings = bindings
        self._run_id = run_id
        self._epoch_id = epoch_id
        self._baseline_loss = baseline_loss
        self._baseline_epoch_id = baseline_epoch_id or epoch_id
        self._start_sequence = inventory.through_sequence
        self._appends: CycleAppendAccounting | None = None
        self._snapshot: FullCycleAppendSnapshot | None = None
        self._facts: dict[AppendOrder, _FactObligation] = {}
        self._accepted_count = 0
        self._last_order: AppendOrder | None = None
        self._forgotten_through: int | None = None
        self._lost_by_stream: dict[str, tuple[EvidenceInstant, EvidenceInstant]] = {}
        self._loss_items: dict[tuple[str, str], AccountingItem] = {}
        self._seeds: dict[FactIdentityKey, BaselineSeedWrite] = {}
        self._marker_item: AccountingItem | None = None
        self._marker: CycleCommitMarker | None = None
        self._prepared_marker: PreparedPendingCycleMarker | None = None
        self._marker_retained = False
        self._blocked = False
        self._committed = False
        self._active: (
            tuple[WriterAttempt[AccountedSQLResult], FactQueueAttempt] | None
        ) = None

    def admit_prepared(
        self,
        prepared: PreparedPendingFact,
        *,
        accounting_kind: Literal["fact", "audit"] = "fact",
    ) -> None:
        """Register the original fact before handing it to the bounded queue."""
        if self._blocked or self._marker is not None or self._committed:
            raise RuntimeError("Overflow admission is blocked or sealed")
        try:
            if accounting_kind not in ("fact", "audit"):
                raise ValueError("Overflow admission requires fact or audit accounting")
            if accounting_kind == "audit" and prepared.candidate.kind != "event":
                raise ValueError("Audit accounting requires an event fact")
            order = prepared.candidate.order
            binding = next(
                (
                    candidate
                    for candidate in self._bindings
                    if (candidate.kind, candidate.fact_type, candidate.where)
                    == (
                        prepared.candidate.kind,
                        prepared.fact.fact_type,
                        prepared.fact.where,
                    )
                ),
                None,
            )
            if binding is None:
                raise ValueError("Overflow fact has no staged source binding")
            if self._appends is None:
                self._appends = CycleAppendAccounting(self._inventory, order.cycle_id)
            obligation = self._appends.register_append(order, accounting_kind)
            self._facts[order] = _FactObligation(
                order, prepared.fact.when, binding, obligation, prepared
            )
            self._accepted_count += 1
            self._last_order = order
            admission = self._queue.admit(prepared)
            self._apply_discarded(admission.discarded)
        except Exception:
            self._blocked = True
            raise

    def _apply_discarded(self, discarded: tuple[AppendOrder, ...]) -> None:
        for order in discarded:
            record = self._facts.pop(order, None)
            if record is None:
                if (
                    self._prepared_marker is None
                    or order != self._prepared_marker.candidate.order
                ):
                    raise RuntimeError("Queue discarded an unowned append position")
                self._marker_retained = False
                continue
            self._inventory.forget_discarded(record.item)
            self._forgotten_through = max(
                self._forgotten_through or 0, record.item.sequence
            )
            ref = record.binding.stream_ref
            bounds = self._lost_by_stream.get(ref)
            self._lost_by_stream[ref] = (
                record.when if bounds is None else min(bounds[0], record.when),
                record.when if bounds is None else max(bounds[1], record.when),
            )
            loss_key = ("stream", ref)
            if loss_key not in self._loss_items:
                self._loss_items[loss_key] = self._inventory.register("loss")
        global_key = ("global", "")
        if (
            self._queue.pending_global_loss is not None
            and global_key not in self._loss_items
        ):
            self._loss_items[global_key] = self._inventory.register("loss")
        for key, seed in tuple(self._seeds.items()):
            if (
                seed.item.candidate.order in discarded
                or (
                    self._queue.global_loss is not None
                    and seed.expected_loss is not self._queue.global_loss
                )
            ):
                del self._seeds[key]

    def register_seed(self, seed: BaselineSeedWrite) -> None:
        """Attach a caller-validated fresh assertion to its original queued fact."""
        if self._blocked or self._marker is not None or self._committed:
            raise RuntimeError("Baseline registration is blocked or sealed")
        BaselineSeedWrite.__post_init__(seed)
        if seed.run_id != self._run_id or seed.epoch_id != self._baseline_epoch_id:
            raise ValueError("Baseline seed differs from the owner namespace")
        expected_loss = self._baseline_loss or self._queue.global_loss
        if seed.expected_loss is not expected_loss:
            raise ValueError("Baseline seed requires the owner's invalidation")
        if (
            self._queue.global_loss is not None
            and seed.expected_loss is not self._queue.global_loss
        ):
            raise ValueError("Baseline seed differs from current global loss")
        if not any(record.prepared is seed.item for record in self._facts.values()):
            raise ValueError("Baseline seed requires a retained original fact")
        self._seeds[fact_identity_key(seed.item.fact)] = seed

    @property
    def append_snapshot(self) -> FullCycleAppendSnapshot | None:
        """The full completed append boundary, pending its durable receipt."""
        return self._snapshot

    def seal(
        self, completed: CompletedCycleBoundary, *, completed_at: EvidenceInstant
    ) -> None:
        """Account the full allocator boundary, including discarded positions."""
        if self._blocked or self._marker is not None or self._committed:
            raise RuntimeError("Overflow cycle is blocked or already sealed")
        try:
            if self._appends is None:
                raise RuntimeError("Use the loss-free owner for an empty cycle")
            self._snapshot = self._appends.seal(completed)
            if any(
                record.when > completed.input_barrier.when
                for record in self._facts.values()
            ):
                raise ValueError("Accepted fact instant exceeds cycle barrier")
            self._marker = CycleCommitMarker(
                completed.input_barrier.cycle_id, completed_at
            )
            self._marker_item = self._inventory.register("continuity")
            self._prepared_marker = prepare_pending_cycle_marker(
                completed, self._marker
            )
            admission = self._queue.admit_boundary(self._prepared_marker)
            self._marker_retained = admission.retained
            self._apply_discarded(admission.discarded)
        except Exception:
            self._blocked = True
            raise

    def _require_owned_inventory(self) -> None:
        if self._inventory.through_sequence != (
            self._start_sequence + self._accepted_count + len(self._loss_items) + 1
        ):
            raise RuntimeError("Overflow cycle has an independent obligation")

    def _require_loss_coverage(self, attempt: FactQueueAttempt) -> None:
        for stream_ref, (first, last) in self._lost_by_stream.items():
            global_loss = attempt.global_loss
            globally_covered = (
                global_loss is not None
                and global_loss.first_lost_at <= first
                and last <= global_loss.last_lost_at
            )
            stream_covered = any(
                loss.stream_ref == stream_ref
                and loss.first_lost_at <= first
                and last <= loss.last_lost_at
                for loss in attempt.stream_losses
            )
            if not (globally_covered or stream_covered):
                raise RuntimeError("Discarded fact lacks its durable loss marker")
        if not self._marker_retained:
            assert self._prepared_marker is not None
            assert self._marker is not None
            global_loss = attempt.global_loss
            if (
                global_loss is None
                or global_loss.first_lost_at > self._prepared_marker.loss_start
                or global_loss.last_lost_at < self._marker.completed_at
            ):
                raise RuntimeError(
                    "Discarded cycle boundary lacks its global loss marker"
                )

    def dispatch(
        self, *, retry_failed: bool = False
    ) -> WriterAttempt[AccountedSQLResult]:
        """Bind exact fact/loss/marker membership to one original queue lease."""
        if (
            self._blocked
            or self._marker is None
            or self._committed
            or self._active is not None
        ):
            raise RuntimeError("Overflow cycle cannot dispatch")
        self._require_owned_inventory()
        if not self._loss_items:
            raise RuntimeError("Use the loss-free owner when no overflow occurred")
        assert self._prepared_marker is not None
        end = self._prepared_marker.candidate.order
        queue_attempt = self._queue.lease_through(end)
        try:
            leased = () if queue_attempt.lease is None else queue_attempt.lease.items
            expected_retained = tuple(
                record.prepared for record in self._facts.values()
            )
            if len(leased) != len(expected_retained) or any(
                actual is not expected
                for actual, expected in zip(leased, expected_retained, strict=True)
            ):
                raise RuntimeError("Queue lease differs from accepted retained facts")
            if not queue_attempt.stream_losses and queue_attempt.global_loss is None:
                raise RuntimeError("Overflow queue attempt omitted its loss marker")
            if queue_attempt.boundaries != (
                (self._prepared_marker,) if self._marker_retained else ()
            ):
                raise RuntimeError(
                    "Queue lease differs from the original cycle boundary"
                )
            self._require_loss_coverage(queue_attempt)
            if not self._marker_retained and leased:
                raise RuntimeError(
                    "Discarded cycle boundary cannot certify retained facts"
                )
            batches = (
                (CycleFactBatchWrite(self._run_id, self._marker, leased),)
                if self._marker_retained
                else ()
            )
            write = QueueAttemptBatchWrite(
                queue_attempt,
                self._bindings,
                batches,
                epoch_id=self._epoch_id
                if queue_attempt.global_loss is not None
                else None,
                seeds=tuple(
                    sorted(
                        self._seeds.values(),
                        key=lambda seed: (
                            seed.item.candidate.order.cycle_id,
                            seed.item.candidate.order.ordinal,
                        ),
                    )
                ),
            )
            resolutions = tuple(
                AccountingResolution(record.item, "written")
                for record in self._facts.values()
            ) + tuple(
                AccountingResolution(item, "written")
                for item in self._loss_items.values()
            )
            assert self._marker_item is not None
            resolutions += (
                AccountingResolution(
                    self._marker_item,
                    "written" if self._marker_retained else "loss_declared",
                ),
            )

            def operation(connection):
                changed = write(connection)
                return TransactionResult(
                    AccountedSQLResult(
                        resolutions, forgotten_through=self._forgotten_through
                    ),
                    changed,
                )

            attempt = self._inventory.dispatch(
                self._host,
                "facts",
                resolutions,
                operation,
                retry_failed=retry_failed,
                forgotten_through=self._forgotten_through,
            )
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._active = (attempt, queue_attempt)
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[AccountedSQLResult],
        completion: WriterCompletion[AccountedSQLResult],
    ) -> DurableWriteOutcome | None:
        """Acknowledge only the exact successful host completion."""
        if self._active is None or self._active[0] is not attempt:
            raise RuntimeError("Overflow writer attempt is not current")
        outcome = self._inventory.settle(
            self._host, attempt, completion, retained=completion.error is not None
        )
        queue_attempt = self._active[1]
        self._active = None
        if completion.error is None:
            self._queue.acknowledge(queue_attempt)
            self._committed = True
        else:
            self._queue.retry(queue_attempt)
        return outcome
