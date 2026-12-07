"""One original queue snapshot composed into ordered, atomic SQLite writes."""

from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.fact_state import fact_identity_key
from ..contracts.instants import EvidenceInstant
from ..contracts.location import location_key_json
from ..runtime.fact_retry_queue import FactQueueAttempt
from ..runtime.pending_cycle_marker import PreparedPendingCycleMarker
from ..runtime.pending_facts import PreparedPendingFact
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from .sqlite_baseline_validity import BaselineSeedWrite
from .sqlite_cycle_batch import CycleFactBatchWrite, probe_cycle_batch
from .sqlite_global_queue_loss import GlobalEpochWrite, _epoch_id
from .sqlite_queue_loss import LossBindingWrite, StreamLossWrite


@dataclass(frozen=True, slots=True)
class QueueBatchRetentionResult:
    changed: bool
    newly_evictable: tuple[tuple[str, EvidenceInstant], ...]
    count_due_types: tuple[str, ...]
    watermark_due: bool
    metadata_rearm: bool = False


def _metadata_rearm(
    stream_loss_written: bool, later_marked_state_written: bool, seed_written: bool
) -> bool:
    return stream_loss_written or later_marked_state_written or seed_written


@dataclass(frozen=True, slots=True)
class QueueAttemptBatchWrite:
    """Write the leased facts and markers from one immutable queue attempt.

    A coordinator must still prove completed append/accounting membership,
    source authority and the matching host settlement before acknowledging the
    queue. A later loss remains in the queue after this snapshot is acknowledged.
    """

    attempt: FactQueueAttempt
    bindings: tuple[LossStreamBinding, ...]
    cycle_batches: tuple[CycleFactBatchWrite, ...]
    epoch_id: str | None = None
    seeds: tuple[BaselineSeedWrite, ...] = ()
    prior_cycle: CycleFactBatchWrite | None = None
    prior_status: Literal["absent", "exact"] | None = None
    lost_prior_boundary: PreparedPendingCycleMarker | None = None
    committed_prior: "QueueAttemptBatchWrite | None" = None

    def __post_init__(self) -> None:
        self._validated_chain()

    def _validated_chain(self) -> tuple["QueueAttemptBatchWrite", ...]:
        """Validate each immutable predecessor once, without recursive calls."""
        chain: list[QueueAttemptBatchWrite] = []
        seen: set[int] = set()
        current: QueueAttemptBatchWrite | None = self
        while current is not None:
            identity = id(current)
            if identity in seen:
                raise ValueError("Committed predecessor chain contains a cycle")
            seen.add(identity)
            chain.append(current)
            current = current.committed_prior
        for batch in reversed(chain):
            batch._validate_local()
        return tuple(reversed(chain))

    def _validate_local(self) -> None:
        validate_loss_stream_bindings(self.bindings)
        previous_cycle = None
        run_id = None
        for batch in self.cycle_batches:
            CycleFactBatchWrite.__post_init__(batch)
            if previous_cycle is not None and batch.marker.cycle_id <= previous_cycle:
                raise ValueError("Queue cycle batches must keep strict cycle order")
            if run_id is not None and batch.run_id != run_id:
                raise ValueError("One queue attempt cannot mix run ids")
            previous_cycle = batch.marker.cycle_id
            run_id = batch.run_id
        lease = self.attempt.lease
        for boundary in self.attempt.boundaries:
            if not any(
                boundary.marker is batch.marker for batch in self.cycle_batches
            ) and not self._committed_boundary(boundary.marker):
                raise ValueError("Leased cycle boundary lacks its exact durable cycle batch")
        leased = () if lease is None else lease.items
        scheduled = tuple(item for batch in self.cycle_batches for item in batch.items)
        committed: tuple[PreparedPendingFact, ...] = ()
        if self.committed_prior is not None:
            prior = self.committed_prior
            if prior is self:
                raise ValueError("Queue batch cannot prove itself as committed")
            if not prior.cycle_batches or not self.cycle_batches:
                raise ValueError("Committed predecessor and successor require cycle batches")
            if prior.cycle_batches[-1].marker.cycle_id >= self.cycle_batches[0].marker.cycle_id:
                raise ValueError("Committed predecessor must precede new cycles")
            if prior.cycle_batches[-1].run_id != self.cycle_batches[0].run_id:
                raise ValueError("Committed predecessor must use the same run")
            prior_lease = prior.attempt.lease
            committed = () if prior_lease is None else prior_lease.items
        if leased:
            if not committed and len(scheduled) != len(leased):
                raise ValueError("Cycle batches must contain every leased fact")
            committed_ids = {id(item) for item in committed}
            scheduled_index = 0
            for actual in leased:
                if id(actual) in committed_ids:
                    continue
                if scheduled_index >= len(scheduled) or actual is not scheduled[scheduled_index]:
                    raise ValueError("Cycle batches differ from original leased references")
                scheduled_index += 1
            if scheduled_index != len(scheduled):
                raise ValueError("Cycle batches must contain every new leased fact")
        elif scheduled:
            raise ValueError("Cycle batches cannot write facts absent from the lease")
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
            not self.cycle_batches
            and not self.attempt.stream_losses
            and self.attempt.global_loss is None
        ):
            raise ValueError("Marker-only queue batch requires a loss marker")
        if self.seeds and not self.cycle_batches:
            raise ValueError("Baseline seed requires its cycle batch")
        seen_seed_keys: set[tuple[str, str]] = set()
        for seed in self.seeds:
            BaselineSeedWrite.__post_init__(seed)
            seed_key = fact_identity_key(seed.item.fact)
            identity = (seed_key.fact_type, location_key_json(seed_key.where))
            if identity in seen_seed_keys:
                raise ValueError("Queue batch allows one baseline seed per state key")
            seen_seed_keys.add(identity)
            if not any(
                seed.run_id == batch.run_id and seed.item is item
                for batch in self.cycle_batches
                for item in batch.items
            ):
                raise ValueError("Baseline seed must reference a leased fact in this batch")
        if (self.prior_cycle is None) != (self.prior_status is None):
            raise ValueError("Prior cycle and expected status must be supplied together")
        if self.lost_prior_boundary is not None:
            if self.prior_status != "absent" or self.prior_cycle is None:
                raise ValueError("Lost prior boundary requires an absent original cycle")
            if self.lost_prior_boundary.marker is not self.prior_cycle.marker:
                raise ValueError("Lost prior boundary differs from original cycle marker")
            global_loss = self.attempt.global_loss
            if (
                global_loss is None
                or global_loss.first_lost_at > self.lost_prior_boundary.loss_start
                or global_loss.last_lost_at < self.lost_prior_boundary.marker.completed_at
            ):
                raise ValueError("Lost prior boundary lacks its global loss declaration")
        if self.prior_cycle is not None:
            CycleFactBatchWrite.__post_init__(self.prior_cycle)
            if self.prior_status not in ("absent", "exact"):
                raise ValueError("Unknown prior cycle status")
            retained_prior = next(
                (
                    batch
                    for batch in self.cycle_batches
                    if batch.run_id == self.prior_cycle.run_id
                    and batch.marker == self.prior_cycle.marker
                ),
                None,
            )
            if self.lost_prior_boundary is not None and retained_prior is not None:
                raise ValueError("A discarded prior boundary cannot be written as successful")
            if retained_prior is not None:
                originals = {item.candidate.order: item for item in self.prior_cycle.items}
                if any(
                    originals.get(item.candidate.order) is not item for item in retained_prior.items
                ):
                    raise ValueError("Retained prior facts differ from original references")
            if self.prior_status == "absent":
                if retained_prior is None and self.lost_prior_boundary is None:
                    raise ValueError("Absent prior cycle needs its durable marker")
                if not self.prior_cycle.items:
                    raise ValueError("Loss reconciliation needs prior accepted facts")
                global_loss = self.attempt.global_loss
                retained_items = () if retained_prior is None else retained_prior.items
                for item in self.prior_cycle.items:
                    if any(item is retained for retained in retained_items):
                        continue
                    when = item.fact.when
                    globally_covered = (
                        global_loss is not None
                        and global_loss.first_lost_at <= when <= global_loss.last_lost_at
                    )
                    stream_ref = next(
                        (
                            binding.stream_ref
                            for binding in self.bindings
                            if (binding.kind, binding.fact_type, binding.where)
                            == (item.candidate.kind, item.fact.fact_type, item.fact.where)
                        ),
                        None,
                    )
                    stream_covered = any(
                        loss.stream_ref == stream_ref
                        and loss.first_lost_at <= when <= loss.last_lost_at
                        for loss in self.attempt.stream_losses
                    )
                    if not (globally_covered or stream_covered):
                        raise ValueError(
                            "Absent prior fact has no matching durable loss declaration"
                        )

    def _committed_boundary(self, marker: object) -> bool:
        prior = self.committed_prior
        while prior is not None:
            if any(marker is batch.marker for batch in prior.cycle_batches):
                return True
            prior = prior.committed_prior
        return False

    def __call__(self, connection: Connection) -> QueueBatchRetentionResult:
        self.__post_init__()
        if (
            self.committed_prior is not None
            and probe_queue_batch(connection, self.committed_prior) != "exact"
        ):
            raise ValueError("Committed prior batch is not durably exact")
        if self.prior_cycle is not None:
            observed = probe_cycle_batch(connection, self.prior_cycle)
            if observed != self.prior_status:
                raise ValueError("Prior cycle changed before loss reconciliation")
        changed = LossBindingWrite(self.bindings)(connection)
        stream_loss_written = False
        later_marked_state_written = False
        seed_written_any = False
        marker = self.attempt.global_loss
        if marker is not None:
            assert self.epoch_id is not None
            changed = GlobalEpochWrite(self.epoch_id, marker)(connection) or changed
        if self.attempt.stream_losses:
            stream_loss_written = StreamLossWrite(self.attempt.stream_losses)(connection)
            changed |= stream_loss_written
        newly_evictable: dict[str, EvidenceInstant] = {}
        count_due: set[str] = set()
        watermark_due = False
        for batch in self.cycle_batches:
            if (
                self.prior_status == "exact"
                and self.prior_cycle is not None
                and batch.run_id == self.prior_cycle.run_id
                and batch.marker == self.prior_cycle.marker
            ):
                # The original full cycle is already durable. Retained queue
                # refs still belong to this lease, but cannot rewrite a subset.
                continue
            result = batch(connection)
            changed = result.inserted or changed
            if result.inserted:
                for item in batch.items:
                    if item.candidate.kind != "state":
                        continue
                    marked = connection.execute(
                        """SELECT 1 FROM loss_stream_bindings_v1 AS binding
                           JOIN stream_early_pruning_v1 AS marker
                             ON marker.stream_ref = binding.stream_ref
                           WHERE binding.kind = 'state' AND binding.fact_type = ?
                             AND binding.where_key = ?
                             AND marker.last_early_pruning_at < ? LIMIT 1""",
                        (
                            item.fact.fact_type,
                            location_key_json(item.fact.where),
                            item.fact.when,
                        ),
                    ).fetchone()
                    later_marked_state_written |= marked is not None
            for fact_type, when in result.newly_evictable:
                previous = newly_evictable.get(fact_type)
                if previous is None or when < previous:
                    newly_evictable[fact_type] = when
            count_due.update(result.count_due_types)
            watermark_due = watermark_due or result.watermark_due
        for seed in self.seeds:
            seed_written = seed(connection)
            seed_written_any |= seed_written
            changed |= seed_written
        return QueueBatchRetentionResult(
            changed,
            tuple(sorted(newly_evictable.items())),
            tuple(sorted(count_due)),
            watermark_due,
            _metadata_rearm(stream_loss_written, later_marked_state_written, seed_written_any),
        )


def probe_queue_batch(
    connection: Connection, operation: QueueAttemptBatchWrite
) -> Literal["absent", "exact"]:
    """Classify a prior cycle batch after its writer receipt was lost.

    An exact result proves the intended cycle markers/facts, bindings and loss
    rows together. Complete absence permits replay with the original old-cycle
    guard. Mixed or conflicting rows fail closed. This read does not settle an
    accounting item or acknowledge a queue lease.
    """
    chain = operation._validated_chain()
    for prior in chain[:-1]:
        if _probe_queue_batch_one(connection, prior) != "exact":
            raise ValueError("Committed prior batch is not durably exact")
    return _probe_queue_batch_one(connection, operation)


def _probe_queue_batch_one(
    connection: Connection, operation: QueueAttemptBatchWrite
) -> Literal["absent", "exact"]:
    """Probe one already validated batch inside its predecessor transaction."""
    if not operation.cycle_batches:
        raise ValueError("Follow-up probe requires cycle batches")
    if not connection.in_transaction:
        raise RuntimeError("Follow-up probe requires an explicit transaction")
    states = tuple(
        probe_cycle_batch(connection, batch)
        for batch in operation.cycle_batches
        if not (
            operation.prior_status == "exact"
            and operation.prior_cycle is not None
            and batch.run_id == operation.prior_cycle.run_id
            and batch.marker == operation.prior_cycle.marker
        )
    )
    if not states:
        raise ValueError("Follow-up probe has no new cycle write")
    present_losses = []
    for loss in operation.attempt.stream_losses:
        cursor = connection.execute(
            """SELECT 1 FROM stream_queue_losses_v1
               WHERE stream_ref = ? AND first_lost_at = ? AND last_lost_at = ?""",
            (loss.stream_ref, loss.first_lost_at, loss.last_lost_at),
        )
        try:
            present_losses.append(cursor.fetchone() is not None)
        finally:
            cursor.close()
    global_loss = operation.attempt.global_loss
    if global_loss is not None:
        assert operation.epoch_id is not None
        cursor = connection.execute(
            """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                      invalidation_cycle_id, invalidation_ordinal, open_slot
               FROM global_queue_loss_epochs_v1 WHERE epoch_id = ? OR open_slot = 1""",
            (operation.epoch_id,),
        )
        try:
            rows = tuple(cursor)
        finally:
            cursor.close()
        expected_global = (
            operation.epoch_id,
            global_loss.first_lost_at,
            global_loss.last_lost_at,
            global_loss.invalidated_at,
            global_loss.invalidation_order.cycle_id,
            global_loss.invalidation_order.ordinal,
            1,
        )
        if rows and rows != (expected_global,):
            raise ValueError("Follow-up batch has a conflicting global epoch")
        present_losses.append(bool(rows))
    latest = None
    if operation.seeds:
        cursor = connection.execute(
            """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                      invalidation_cycle_id, invalidation_ordinal
               FROM global_queue_loss_epochs_v1
               ORDER BY invalidation_cycle_id DESC, invalidation_ordinal DESC LIMIT 1"""
        )
        try:
            latest = cursor.fetchone()
        finally:
            cursor.close()
    stale_seed_epoch = False
    for seed in operation.seeds:
        expected_epoch = (
            seed.epoch_id,
            seed.expected_loss.first_lost_at,
            seed.expected_loss.last_lost_at,
            seed.expected_loss.invalidated_at,
            seed.expected_loss.invalidation_order.cycle_id,
            seed.expected_loss.invalidation_order.ordinal,
        )
        stale_seed_epoch |= latest != expected_epoch
        key = fact_identity_key(seed.item.fact)
        cursor = connection.execute(
            """SELECT epoch_id, invalidation_cycle_id, invalidation_ordinal,
                      seed_run_id, seed_cycle_id, seed_ordinal
               FROM state_baseline_seeds_v1 WHERE fact_type = ? AND where_key = ?""",
            (key.fact_type, location_key_json(key.where)),
        )
        try:
            stored_seed = cursor.fetchone()
        finally:
            cursor.close()
        order = seed.item.candidate.order
        desired_seed = (
            seed.epoch_id,
            seed.expected_loss.invalidation_order.cycle_id,
            seed.expected_loss.invalidation_order.ordinal,
            seed.run_id,
            order.cycle_id,
            order.ordinal,
        )
        if stored_seed is not None and stored_seed != desired_seed:
            if (stored_seed[4], stored_seed[5]) >= (order.cycle_id, order.ordinal):
                raise ValueError("Follow-up baseline seed has conflicting durable validity")
        present_losses.append(stored_seed == desired_seed)
    if all(state == "absent" for state in states) and not any(present_losses):
        return "absent"
    if stale_seed_epoch:
        raise ValueError("Follow-up baseline seed has a stale global invalidation")
    if not all(state == "exact" for state in states) or not all(present_losses):
        raise ValueError("Follow-up batch is partially or differently durable")
    for binding in operation.bindings:
        cursor = connection.execute(
            """SELECT kind, fact_type, where_key FROM loss_stream_bindings_v1
               WHERE stream_ref = ?""",
            (binding.stream_ref,),
        )
        try:
            stored = cursor.fetchone()
        finally:
            cursor.close()
        if stored != (binding.kind, binding.fact_type, location_key_json(binding.where)):
            raise ValueError("Follow-up batch lacks its exact stream binding")
    if operation.prior_status == "exact":
        assert operation.prior_cycle is not None
        if probe_cycle_batch(connection, operation.prior_cycle) != "exact":
            raise ValueError("Follow-up batch lost its original exact cycle")
    return "exact"


def probe_stream_queue_batch(
    connection: Connection, operation: QueueAttemptBatchWrite
) -> Literal["absent", "exact"]:
    """Compatibility entry point for the stream-only follow-up probe."""
    if operation.attempt.global_loss is not None or not operation.attempt.stream_losses:
        raise ValueError("Follow-up probe requires stream loss metadata")
    return probe_queue_batch(connection, operation)
