"""One original queue snapshot composed into ordered, atomic SQLite writes."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..runtime.fact_retry_queue import FactQueueAttempt
from ..runtime.pending_facts import PendingFactLease
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from .sqlite_baseline_validity import BaselineSeedWrite
from .sqlite_cycle_batch import CycleFactBatchWrite
from .sqlite_global_queue_loss import GlobalEpochWrite, _epoch_id
from .sqlite_queue_loss import LossBindingWrite, StreamLossWrite


@dataclass(frozen=True, slots=True)
class QueueAttemptBatchWrite:
    """Write the leased facts and markers from one immutable queue attempt.

    A coordinator must still prove completed append/accounting membership,
    source authority and the matching host settlement before acknowledging the
    queue. A later loss remains in the queue after this snapshot is acknowledged.
    """

    attempt: FactQueueAttempt
    bindings: tuple[LossStreamBinding, ...]
    cycle_batch: CycleFactBatchWrite | None
    epoch_id: str | None = None
    seeds: tuple[BaselineSeedWrite, ...] = ()

    def __post_init__(self) -> None:
        if type(self.attempt) is not FactQueueAttempt:
            raise TypeError("Queue batch requires an original fact-queue attempt")
        validate_loss_stream_bindings(self.bindings)
        if self.cycle_batch is not None:
            if type(self.cycle_batch) is not CycleFactBatchWrite:
                raise TypeError("Queue batch requires a concrete cycle write")
            CycleFactBatchWrite.__post_init__(self.cycle_batch)
        lease = self.attempt.lease
        if lease is not None and type(lease) is not PendingFactLease:
            raise TypeError("Queue batch requires a concrete fact lease")
        leased = () if lease is None else lease.items
        if leased:
            if self.cycle_batch is None or len(self.cycle_batch.items) != len(leased):
                raise ValueError("Cycle batch must contain every leased fact")
            if any(
                actual is not expected
                for actual, expected in zip(self.cycle_batch.items, leased, strict=True)
            ):
                raise ValueError("Cycle batch differs from original leased references")
        elif self.cycle_batch is not None and self.cycle_batch.items:
            raise ValueError("Cycle batch cannot write facts absent from the lease")
        if self.attempt.global_loss is None:
            if self.epoch_id is not None:
                raise ValueError("Epoch id requires a global marker")
        else:
            if self.epoch_id is None:
                raise ValueError("Global marker requires a stable epoch id")
            _epoch_id(self.epoch_id)
            if self.attempt.stream_losses:
                raise ValueError("One queue attempt cannot mix global and stream losses")
        bound_refs = {binding.stream_ref for binding in self.bindings}
        if any(loss.stream_ref not in bound_refs for loss in self.attempt.stream_losses):
            raise ValueError("Stream loss has no staged source binding")
        if (
            self.cycle_batch is None
            and not self.attempt.stream_losses
            and self.attempt.global_loss is None
        ):
            raise ValueError("Marker-only queue batch requires a loss marker")
        if type(self.seeds) is not tuple:
            raise TypeError("Baseline seeds require an immutable tuple")
        if self.seeds and self.cycle_batch is None:
            raise ValueError("Baseline seed requires its cycle batch")
        for seed in self.seeds:
            if type(seed) is not BaselineSeedWrite:
                raise TypeError("Baseline seeds require concrete writes")
            BaselineSeedWrite.__post_init__(seed)
            assert self.cycle_batch is not None
            if seed.run_id != self.cycle_batch.run_id or not any(
                seed.item is item for item in self.cycle_batch.items
            ):
                raise ValueError("Baseline seed must reference a leased fact in this batch")

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        changed = LossBindingWrite(self.bindings)(connection)
        marker = self.attempt.global_loss
        if marker is not None:
            assert self.epoch_id is not None
            changed = GlobalEpochWrite(self.epoch_id, marker)(connection) or changed
        if self.attempt.stream_losses:
            changed = StreamLossWrite(self.attempt.stream_losses)(connection) or changed
        if self.cycle_batch is not None:
            changed = self.cycle_batch(connection).inserted or changed
        for seed in self.seeds:
            changed = seed(connection) or changed
        return changed
