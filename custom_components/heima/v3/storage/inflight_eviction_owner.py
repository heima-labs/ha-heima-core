"""Reconcile an evicted first-cycle fact while its SQLite write was in flight."""

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.instants import EvidenceInstant
from ..contracts.location import Location
from ..runtime.fact_retry_queue import FactQueueAttempt, FactRetryQueue
from ..runtime.pending_cycle_marker import PreparedPendingCycleMarker, prepare_pending_cycle_marker
from ..runtime.pending_facts import PreparedPendingFact
from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from ..runtime.state_acceptance import AppendOrder, CompletedCycleBoundary
from .accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingItem,
    AccountingResolution,
)
from .cycle_append_accounting import CycleAppendAccounting
from .sqlite_baseline_validity import BaselineSeedWrite
from .sqlite_cycle_batch import CycleFactBatchWrite, probe_cycle_batch
from .sqlite_queue_attempt_batch import QueueAttemptBatchWrite, probe_queue_batch
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


@dataclass(slots=True)
class _AcceptedFact:
    order: AppendOrder
    when: EvidenceInstant
    binding: LossStreamBinding
    obligation: AccountingItem
    prepared: PreparedPendingFact | None
    discarded: bool = False


def _cycle_batches(
    run_id: str,
    markers: list[tuple[CycleCommitMarker, AccountingItem]],
    records: Iterable[_AcceptedFact],
    lost_cycles: frozenset[int] = frozenset(),
) -> tuple[CycleFactBatchWrite, ...]:
    """Group retained facts once while preserving cycle and append order."""
    by_cycle: dict[int, list[PreparedPendingFact]] = {
        marker.cycle_id: [] for marker, _item in markers
    }
    if len(by_cycle) != len(markers):
        raise RuntimeError("Cycle markers must be unique")
    for record in records:
        if record.prepared is None:
            continue
        if record.order.cycle_id in lost_cycles:
            raise RuntimeError("A discarded cycle boundary still has retained facts")
        group = by_cycle.get(record.order.cycle_id)
        if group is None:
            raise RuntimeError("Retained fact has no completed cycle marker")
        group.append(record.prepared)
    return tuple(
        CycleFactBatchWrite(run_id, marker, tuple(by_cycle[marker.cycle_id]))
        for marker, _item in markers
        if marker.cycle_id not in lost_cycles
    )


def _extend_lost_bounds(
    bounds_by_stream: dict[str, tuple[EvidenceInstant, EvidenceInstant]],
    record: _AcceptedFact,
) -> None:
    ref = record.binding.stream_ref
    bounds = bounds_by_stream.get(ref)
    bounds_by_stream[ref] = (
        record.when if bounds is None else min(bounds[0], record.when),
        record.when if bounds is None else max(bounds[1], record.when),
    )


class InFlightEvictionOwner:
    """Settle completed fact-only cycles after first-cycle in-flight loss.

    The first cycle must be loss-free at dispatch. Later admission may evict its
    leased facts while the worker runs. If that worker fails, its original
    batch is probed as exact or absent, including partial first-cycle eviction,
    before the next accounted transaction. Other shapes fail closed. This owner
    grants no active-source, independent-audit, intake or coverage authority.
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
    ) -> None:
        if type(queue) is not FactRetryQueue or type(inventory) is not AccountingInventory:
            raise TypeError("In-flight owner requires its concrete queue and inventory")
        if type(host) is not SQLiteWriterHost:
            raise TypeError("In-flight owner requires its serialized writer host")
        validate_loss_stream_bindings(bindings)
        if type(run_id) is not str or not run_id:
            raise ValueError("In-flight owner requires a nonempty run id")
        if queue.pending_orders or queue.stream_losses or queue.global_loss is not None:
            raise RuntimeError("In-flight owner requires an empty fact queue")
        self._queue = queue
        self._inventory = inventory
        self._host = host
        self._bindings = bindings
        self._bindings_by_stream: dict[tuple[str, str, Location], LossStreamBinding] = {
            (binding.kind, binding.fact_type, binding.where): binding for binding in bindings
        }
        self._run_id = run_id
        self._epoch_id = epoch_id
        self._start_sequence = inventory.through_sequence
        self._last_cycle = 0
        self._old_appends: CycleAppendAccounting | None = None
        self._old_facts: list[_AcceptedFact] = []
        self._old_index: dict[AppendOrder, int] = {}
        self._old_batch: CycleFactBatchWrite | None = None
        self._old_boundary: PreparedPendingCycleMarker | None = None
        self._old_marker_item: AccountingItem | None = None
        self._old_active: tuple[WriterAttempt[AccountedSQLResult], FactQueueAttempt] | None = None
        self._old_settled = False
        self._old_failed = False
        self._probe_active: WriterAttempt[Literal["absent", "exact"]] | None = None
        self._next_appends: CycleAppendAccounting | None = None
        self._next_cycle_when: EvidenceInstant | None = None
        self._next_facts: dict[AppendOrder, _AcceptedFact] = {}
        self._seeds: dict[FactIdentityKey, BaselineSeedWrite] = {}
        self._next_accepted_count = 0
        self._next_last_order: AppendOrder | None = None
        self._forgotten_through: int | None = None
        self._lost_by_stream: dict[str, tuple[EvidenceInstant, EvidenceInstant]] = {}
        self._late_lost_by_stream: dict[str, tuple[EvidenceInstant, EvidenceInstant]] = {}
        self._next_markers: list[tuple[CycleCommitMarker, AccountingItem]] = []
        self._prepared_boundaries: dict[int, PreparedPendingCycleMarker] = {}
        self._lost_boundaries: set[int] = set()
        self._loss_items: list[AccountingItem] = []
        self._next_active: tuple[WriterAttempt[AccountedSQLResult], FactQueueAttempt] | None = None
        self._next_attempted = False
        self._next_uncertain = False
        self._next_write: QueueAttemptBatchWrite | None = None
        self._next_resolutions: tuple[AccountingResolution, ...] = ()
        self._attempted_fact_count = 0
        self._attempted_fact_end: AppendOrder | None = None
        self._attempted_marker_count = 0
        self._attempted_loss_count = 0
        self._followup_probe_active: WriterAttempt[Literal["absent", "exact"]] | None = None
        self._blocked = False

    def _binding(self, prepared: PreparedPendingFact) -> LossStreamBinding:
        binding = self._bindings_by_stream.get(
            (prepared.candidate.kind, prepared.fact.fact_type, prepared.fact.where)
        )
        if binding is None:
            raise ValueError("In-flight fact has no staged source binding")
        return binding

    def _forget_discarded_next(self, record: _AcceptedFact, *, late: bool) -> None:
        del self._next_facts[record.order]
        self._inventory.forget_discarded(record.obligation)
        self._forgotten_through = max(self._forgotten_through or 0, record.obligation.sequence)
        _extend_lost_bounds(self._lost_by_stream, record)
        if late:
            _extend_lost_bounds(self._late_lost_by_stream, record)

    def register_seed(self, seed: BaselineSeedWrite) -> None:
        """Bind a caller-validated current-cycle baseline to its queued fact."""
        if self._blocked or self._next_appends is None:
            raise RuntimeError("Baseline registration requires an open next cycle")
        if type(seed) is not BaselineSeedWrite:
            raise TypeError("Baseline registration requires an exact seed write")
        BaselineSeedWrite.__post_init__(seed)
        if seed.run_id != self._run_id or seed.epoch_id != self._epoch_id:
            raise ValueError("Baseline seed differs from the owner namespace")
        if seed.expected_loss is not self._queue.global_loss:
            raise ValueError("Baseline seed requires the current global invalidation")
        record = self._next_facts.get(seed.item.candidate.order)
        if record is None or record.prepared is not seed.item:
            raise ValueError("Baseline seed requires a retained original fact")
        assert self._next_last_order is not None
        if seed.item.candidate.order.cycle_id != self._next_last_order.cycle_id:
            raise ValueError("Baseline seed belongs to another cycle")
        self._seeds[fact_identity_key(seed.item.fact)] = seed

    def admit_old(
        self, prepared: PreparedPendingFact, *, accounting_kind: Literal["fact", "audit"] = "fact"
    ) -> None:
        """Register the first-cycle fact before queue admission."""
        if self._blocked or self._old_batch is not None or self._old_active is not None:
            raise RuntimeError("First-cycle admission is blocked or sealed")
        try:
            if type(prepared) is not PreparedPendingFact:
                raise TypeError("First-cycle admission requires an original prepared fact")
            if type(accounting_kind) is not str or accounting_kind not in ("fact", "audit"):
                raise ValueError("First-cycle accounting requires fact or audit")
            if accounting_kind == "audit" and prepared.candidate.kind != "event":
                raise ValueError("Audit accounting requires an event fact")
            binding = self._binding(prepared)
            order = prepared.candidate.order
            if self._old_appends is None:
                self._old_appends = CycleAppendAccounting(self._inventory, order.cycle_id)
            obligation = self._old_appends.register_append(order, accounting_kind)
            self._old_index[order] = len(self._old_facts)
            self._old_facts.append(
                _AcceptedFact(order, prepared.fact.when, binding, obligation, prepared)
            )
            if self._queue.admit(prepared).discarded:
                raise RuntimeError("First cycle must be loss-free before dispatch")
        except Exception:
            self._blocked = True
            raise

    def seal_old(self, completed: CompletedCycleBoundary, *, completed_at: EvidenceInstant) -> None:
        if self._blocked or self._old_batch is not None:
            raise RuntimeError("First cycle is blocked or already sealed")
        try:
            if self._old_appends is None:
                raise RuntimeError("First cycle needs an accepted fact")
            self._old_appends.seal(completed)
            if any(record.when != completed.input_barrier.when for record in self._old_facts):
                raise ValueError("First-cycle fact instant differs from cycle instant")
            marker = CycleCommitMarker(completed.input_barrier.cycle_id, completed_at)
            prepared = tuple(record.prepared for record in self._old_facts)
            if any(item is None for item in prepared):
                raise RuntimeError("First-cycle fact was discarded before dispatch")
            self._old_batch = CycleFactBatchWrite(
                self._run_id, marker, tuple(item for item in prepared if item is not None)
            )
            self._old_marker_item = self._inventory.register("continuity")
            self._old_boundary = prepare_pending_cycle_marker(completed, marker)
            self._prepared_boundaries[marker.cycle_id] = self._old_boundary
            admission = self._queue.admit_boundary(self._old_boundary)
            if not admission.retained or admission.discarded:
                raise RuntimeError("First cycle boundary must remain loss-free before dispatch")
            self._last_cycle = marker.cycle_id
        except Exception:
            self._blocked = True
            raise

    def _require_owned_inventory(self, *, include_next_marker: bool) -> None:
        expected = self._start_sequence + len(self._old_facts)
        if self._old_marker_item is not None:
            expected += 1
        if include_next_marker:
            expected += self._next_accepted_count + len(self._loss_items) + len(self._next_markers)
        if self._inventory.through_sequence != expected:
            raise RuntimeError("In-flight cycles have an independent obligation")

    def dispatch_old(self) -> WriterAttempt[AccountedSQLResult]:
        if self._blocked or self._old_batch is None or self._old_active is not None:
            raise RuntimeError("First cycle cannot dispatch")
        self._require_owned_inventory(include_next_marker=False)
        assert self._old_boundary is not None
        queue_attempt = self._queue.lease_through(self._old_boundary.candidate.order)
        try:
            lease = queue_attempt.lease
            if (
                lease is None
                or len(lease.items) != len(self._old_facts)
                or any(
                    actual is not record.prepared
                    for actual, record in zip(lease.items, self._old_facts, strict=True)
                )
            ):
                raise RuntimeError("First-cycle queue lease differs from accepted facts")
            if queue_attempt.stream_losses or queue_attempt.global_loss is not None:
                raise RuntimeError("First-cycle write cannot omit an existing loss marker")
            if queue_attempt.boundaries != (self._old_boundary,):
                raise RuntimeError("First-cycle queue lease differs from original boundary")
            write = QueueAttemptBatchWrite(queue_attempt, self._bindings, (self._old_batch,))
            assert self._old_marker_item is not None
            resolutions = tuple(
                AccountingResolution(record.obligation, "written") for record in self._old_facts
            ) + (AccountingResolution(self._old_marker_item, "written"),)

            def operation(connection):
                changed = write(connection)
                return TransactionResult(AccountedSQLResult(resolutions), changed)

            attempt = self._inventory.dispatch(self._host, "facts", resolutions, operation)
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._old_active = (attempt, queue_attempt)
        return attempt

    def admit_next(
        self, prepared: PreparedPendingFact, *, accounting_kind: Literal["fact", "audit"] = "fact"
    ) -> None:
        """Keep registering next-cycle facts while the first worker runs."""
        if self._blocked or (self._old_active is None and not self._old_settled):
            raise RuntimeError("Next-cycle admission needs the active old write")
        try:
            if type(prepared) is not PreparedPendingFact:
                raise TypeError("Next-cycle admission requires an original prepared fact")
            if type(accounting_kind) is not str or accounting_kind not in ("fact", "audit"):
                raise ValueError("Next-cycle accounting requires fact or audit")
            if accounting_kind == "audit" and prepared.candidate.kind != "event":
                raise ValueError("Audit accounting requires an event fact")
            binding = self._binding(prepared)
            order = prepared.candidate.order
            if self._next_appends is None:
                previous_cycle = (
                    self._next_markers[-1][0].cycle_id if self._next_markers else self._last_cycle
                )
                if order.cycle_id <= previous_cycle:
                    raise ValueError("Next cycle must follow the first cycle")
                self._next_appends = CycleAppendAccounting(self._inventory, order.cycle_id)
            obligation = self._next_appends.register_append(order, accounting_kind)
            if self._next_cycle_when is None:
                self._next_cycle_when = prepared.fact.when
            self._next_facts[order] = _AcceptedFact(
                order, prepared.fact.when, binding, obligation, prepared
            )
            self._next_accepted_count += 1
            self._next_last_order = order
            admission = self._queue.admit(prepared)
            self._apply_queue_discarded(admission.discarded)
        except Exception:
            self._blocked = True
            raise

    def _apply_queue_discarded(self, discarded_orders: tuple[AppendOrder, ...]) -> None:
        if discarded_orders and len(self._loss_items) == self._attempted_loss_count:
            self._loss_items.append(self._inventory.register("loss"))
        for discarded in discarded_orders:
            if discarded in self._old_index:
                record = self._old_facts[self._old_index.pop(discarded)]
                record.prepared = None
                record.discarded = True
            elif discarded in self._next_facts:
                record = self._next_facts[discarded]
                record.prepared = None
                record.discarded = True
                if record.obligation.sequence not in self._inventory._active_items and (
                    self._attempted_fact_end is None
                    or (record.order.cycle_id, record.order.ordinal)
                    > (self._attempted_fact_end.cycle_id, self._attempted_fact_end.ordinal)
                ):
                    self._forget_discarded_next(record, late=self._next_write is not None)
            else:
                boundary = self._prepared_boundaries.get(discarded.cycle_id)
                if boundary is None or boundary.candidate.order != discarded:
                    raise RuntimeError("Overflow discarded an unowned queue item")
                self._lost_boundaries.add(discarded.cycle_id)
        for key, seed in tuple(self._seeds.items()):
            if (
                seed.item.candidate.order in discarded_orders
                or seed.expected_loss is not self._queue.global_loss
            ):
                del self._seeds[key]

    def seal_next(
        self, completed: CompletedCycleBoundary, *, completed_at: EvidenceInstant
    ) -> None:
        if self._blocked or self._next_appends is None:
            raise RuntimeError("Next cycle is blocked, empty or already sealed")
        try:
            self._next_appends.seal(completed)
            if self._next_cycle_when != completed.input_barrier.when:
                raise ValueError("Next-cycle fact instant differs from cycle instant")
            marker = CycleCommitMarker(completed.input_barrier.cycle_id, completed_at)
            self._next_markers.append((marker, self._inventory.register("continuity")))
            boundary = prepare_pending_cycle_marker(completed, marker)
            self._prepared_boundaries[marker.cycle_id] = boundary
            admission = self._queue.admit_boundary(boundary)
            self._apply_queue_discarded(admission.discarded)
            self._last_cycle = marker.cycle_id
            self._next_appends = None
            self._next_cycle_when = None
        except Exception:
            self._blocked = True
            raise

    def settle_old(
        self,
        attempt: WriterAttempt[AccountedSQLResult],
        completion: WriterCompletion[AccountedSQLResult],
    ) -> DurableWriteOutcome | None:
        if self._old_active is None or self._old_active[0] is not attempt:
            raise RuntimeError("First-cycle writer attempt is not current")
        outcome = self._inventory.settle(
            self._host, attempt, completion, retained=completion.error is not None
        )
        queue_attempt = self._old_active[1]
        self._old_active = None
        self._old_settled = True
        self._old_failed = completion.error is not None
        if self._old_failed:
            self._queue.retry(queue_attempt)
        else:
            self._queue.acknowledge(queue_attempt)
            if self._old_boundary is not None:
                self._lost_boundaries.discard(self._old_boundary.marker.cycle_id)
                self._prepared_boundaries.pop(self._old_boundary.marker.cycle_id, None)
                self._old_boundary = None
            self._old_batch = None
            for record in self._old_facts:
                record.prepared = None
            self._old_index.clear()
        return outcome

    def _require_loss_coverage(
        self,
        attempt: FactQueueAttempt,
        records: tuple[_AcceptedFact, ...] | None = None,
    ) -> None:
        for record in (
            (*self._old_facts, *self._next_facts.values()) if records is None else records
        ):
            if not record.discarded:
                continue
            global_loss = attempt.global_loss
            if global_loss is not None and (
                global_loss.first_lost_at <= record.when <= global_loss.last_lost_at
            ):
                continue
            if not any(
                loss.stream_ref == record.binding.stream_ref
                and loss.first_lost_at <= record.when <= loss.last_lost_at
                for loss in attempt.stream_losses
            ):
                raise RuntimeError("Evicted fact lacks its durable stream loss marker")
        for stream_ref, (first, last) in self._lost_by_stream.items():
            global_loss = attempt.global_loss
            if global_loss is not None and (
                global_loss.first_lost_at <= first and last <= global_loss.last_lost_at
            ):
                continue
            if not any(
                loss.stream_ref == stream_ref
                and loss.first_lost_at <= first
                and last <= loss.last_lost_at
                for loss in attempt.stream_losses
            ):
                raise RuntimeError("Forgotten fact lacks its durable stream loss marker")
        for cycle_id in self._lost_boundaries:
            boundary = self._prepared_boundaries[cycle_id]
            global_loss = attempt.global_loss
            if (
                global_loss is None
                or global_loss.first_lost_at > boundary.loss_start
                or global_loss.last_lost_at < boundary.marker.completed_at
            ):
                raise RuntimeError("Evicted cycle boundary lacks its durable global loss marker")

    def _lease_end(self) -> AppendOrder:
        if not self._next_markers:
            raise RuntimeError("A follow-up requires a completed cycle boundary")
        cycle_id = self._next_markers[-1][0].cycle_id
        return self._prepared_boundaries[cycle_id].candidate.order

    def _expected_boundaries(self, end: AppendOrder) -> tuple[PreparedPendingCycleMarker, ...]:
        return tuple(
            boundary
            for cycle_id, boundary in self._prepared_boundaries.items()
            if cycle_id <= end.cycle_id and cycle_id not in self._lost_boundaries
        )

    async def dispatch_next(self) -> WriterAttempt[AccountedSQLResult]:
        """Probe the failed old cycle, then recheck it in the new write transaction."""
        if (
            self._blocked
            or not self._old_settled
            or not self._next_markers
            or self._next_appends is not None
            or self._next_attempted
        ):
            raise RuntimeError("Next cycle cannot reconcile")
        self._require_owned_inventory(include_next_marker=True)
        proved_absent = False
        if self._next_uncertain:
            exact = await self._probe_uncertain_followup()
            if exact:
                if len(self._next_markers) > self._attempted_marker_count:
                    return self._dispatch_extended_exact_followup()
                return self._dispatch_exact_followup()
            self._next_uncertain = False
            proved_absent = True
        prior_status: Literal["absent", "exact"] | None = None
        prior_cycle = self._old_batch if self._old_failed else None
        if prior_cycle is not None:
            probe = self._probe_active
            if probe is None:
                probe = self._host.dispatch(
                    "facts",
                    lambda connection: TransactionResult(
                        probe_cycle_batch(connection, prior_cycle), False
                    ),
                    write_pending=False,
                    retry_failed=True,
                )
                self._probe_active = probe
            try:
                completion = await self._host.wait(probe)
            except asyncio.CancelledError:
                # The shielded worker still owns this attempt; the next call
                # resumes its exact completion before dispatching new SQL.
                raise
            self._host.settle(probe, completion, retained=True)
            self._probe_active = None
            if completion.error is not None:
                raise RuntimeError("Original cycle durability probe failed") from completion.error
            prior_status = completion.value
        self._require_owned_inventory(include_next_marker=True)
        assert self._next_last_order is not None
        end = self._lease_end()
        queue_attempt = self._queue.lease_through(end)
        try:
            leased = () if queue_attempt.lease is None else queue_attempt.lease.items
            expected_retained = tuple(
                record.prepared
                for record in (*self._old_facts, *self._next_facts.values())
                if record.prepared is not None
            )
            if len(leased) != len(expected_retained) or any(
                actual is not expected
                for actual, expected in zip(leased, expected_retained, strict=True)
            ):
                raise RuntimeError("Next-cycle lease differs from accepted retained facts")
            if queue_attempt.boundaries != self._expected_boundaries(end):
                raise RuntimeError("Next-cycle lease differs from accepted cycle boundaries")
            self._require_loss_coverage(queue_attempt)
            if proved_absent:
                for record in tuple(self._next_facts.values()):
                    if record.discarded:
                        self._forget_discarded_next(record, late=False)
            next_batches = _cycle_batches(
                self._run_id,
                self._next_markers,
                self._next_facts.values(),
                frozenset(self._lost_boundaries),
            )
            batches: tuple[CycleFactBatchWrite, ...] = next_batches
            if prior_status is not None:
                assert prior_cycle is not None
                retained_old = tuple(
                    record.prepared for record in self._old_facts if record.prepared is not None
                )
                old_lost = prior_cycle.marker.cycle_id in self._lost_boundaries
                if (
                    (prior_status == "absent" and not old_lost)
                    or retained_old
                    or (self._old_boundary in queue_attempt.boundaries)
                ):
                    batches = (
                        CycleFactBatchWrite(self._run_id, prior_cycle.marker, retained_old),
                        *next_batches,
                    )
            write = QueueAttemptBatchWrite(
                queue_attempt,
                self._bindings,
                batches,
                epoch_id=self._epoch_id if queue_attempt.global_loss is not None else None,
                seeds=tuple(
                    sorted(
                        self._seeds.values(),
                        key=lambda seed: (
                            seed.item.candidate.order.cycle_id,
                            seed.item.candidate.order.ordinal,
                        ),
                    )
                ),
                prior_cycle=prior_cycle,
                prior_status=prior_status,
                lost_prior_boundary=(
                    self._old_boundary
                    if prior_status == "absent"
                    and prior_cycle is not None
                    and prior_cycle.marker.cycle_id in self._lost_boundaries
                    else None
                ),
            )
            resolutions: tuple[AccountingResolution, ...] = ()
            if self._old_failed:
                assert self._old_marker_item is not None
                resolutions = tuple(
                    AccountingResolution(
                        record.obligation,
                        "written"
                        if prior_status == "exact" or not record.discarded
                        else "loss_declared",
                    )
                    for record in self._old_facts
                ) + (
                    AccountingResolution(
                        self._old_marker_item,
                        "loss_declared"
                        if prior_status == "absent"
                        and prior_cycle is not None
                        and prior_cycle.marker.cycle_id in self._lost_boundaries
                        else "written",
                    ),
                )
            resolutions += tuple(
                AccountingResolution(
                    record.obligation,
                    "loss_declared" if record.discarded else "written",
                )
                for record in self._next_facts.values()
            )
            resolutions += tuple(AccountingResolution(item, "written") for item in self._loss_items)
            resolutions += tuple(
                AccountingResolution(
                    item,
                    "loss_declared" if marker.cycle_id in self._lost_boundaries else "written",
                )
                for marker, item in self._next_markers
            )
            forgotten_through = self._forgotten_through

            def operation(connection):
                changed = write(connection)
                return TransactionResult(
                    AccountedSQLResult(resolutions, forgotten_through=forgotten_through),
                    changed,
                )

            attempt = self._inventory.dispatch(
                self._host,
                "facts",
                resolutions,
                operation,
                forgotten_through=forgotten_through,
            )
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._next_active = (attempt, queue_attempt)
        self._next_attempted = True
        self._next_write = write
        self._next_resolutions = resolutions
        self._attempted_fact_count = self._next_accepted_count
        self._attempted_fact_end = self._next_last_order
        self._attempted_marker_count = len(self._next_markers)
        self._attempted_loss_count = len(self._loss_items)
        self._late_lost_by_stream.clear()
        return attempt

    def _dispatch_extended_exact_followup(self) -> WriterAttempt[AccountedSQLResult]:
        prior = self._next_write
        if prior is None:
            raise RuntimeError("Exact predecessor lost its original SQL batch")
        attempted_end = self._attempted_fact_end
        assert attempted_end is not None
        late_facts = tuple(
            record
            for order, record in self._next_facts.items()
            if (order.cycle_id, order.ordinal) > (attempted_end.cycle_id, attempted_end.ordinal)
        )
        late_markers = self._next_markers[self._attempted_marker_count :]
        if self._next_accepted_count <= self._attempted_fact_count or not late_markers:
            raise RuntimeError("Later complete cycle needs its own accepted fact and marker")
        assert self._next_last_order is not None
        end = self._lease_end()
        queue_attempt = self._queue.lease_through(end)
        try:
            self._require_loss_coverage(queue_attempt, tuple(late_facts))
            if queue_attempt.boundaries != self._expected_boundaries(end):
                raise RuntimeError("Extended follow-up lease differs from cycle boundaries")
            batches = _cycle_batches(
                self._run_id, late_markers, late_facts, frozenset(self._lost_boundaries)
            )
            write = QueueAttemptBatchWrite(
                queue_attempt,
                self._bindings,
                batches,
                epoch_id=self._epoch_id if queue_attempt.global_loss is not None else None,
                seeds=tuple(
                    sorted(
                        (
                            seed
                            for seed in self._seeds.values()
                            if (
                                seed.item.candidate.order.cycle_id,
                                seed.item.candidate.order.ordinal,
                            )
                            > (attempted_end.cycle_id, attempted_end.ordinal)
                        ),
                        key=lambda seed: (
                            seed.item.candidate.order.cycle_id,
                            seed.item.candidate.order.ordinal,
                        ),
                    )
                ),
                committed_prior=prior,
            )
            resolutions = self._next_resolutions + tuple(
                AccountingResolution(
                    record.obligation, "loss_declared" if record.discarded else "written"
                )
                for record in late_facts
            )
            resolutions += tuple(
                AccountingResolution(item, "written")
                for item in self._loss_items[self._attempted_loss_count :]
            )
            resolutions += tuple(
                AccountingResolution(
                    item,
                    "loss_declared" if marker.cycle_id in self._lost_boundaries else "written",
                )
                for marker, item in late_markers
            )
            forgotten_through = self._forgotten_through

            def operation(connection):
                changed = write(connection)
                return TransactionResult(
                    AccountedSQLResult(resolutions, forgotten_through=forgotten_through),
                    changed,
                )

            attempt = self._inventory.dispatch(
                self._host,
                "facts",
                resolutions,
                operation,
                forgotten_through=forgotten_through,
            )
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._next_active = (attempt, queue_attempt)
        self._next_attempted = True
        self._next_uncertain = False
        self._next_write = write
        self._next_resolutions = resolutions
        self._attempted_fact_count = self._next_accepted_count
        self._attempted_fact_end = self._next_last_order
        self._attempted_marker_count = len(self._next_markers)
        self._attempted_loss_count = len(self._loss_items)
        self._late_lost_by_stream.clear()
        return attempt

    async def _probe_uncertain_followup(self) -> bool:
        write = self._next_write
        if write is None:
            raise RuntimeError("Uncertain follow-up lost its original SQL batch")
        probe = self._followup_probe_active
        if probe is None:
            probe = self._host.dispatch(
                "facts",
                lambda connection: TransactionResult(probe_queue_batch(connection, write), False),
                write_pending=False,
                retry_failed=True,
            )
            self._followup_probe_active = probe
        completion = await self._host.wait(probe)
        self._host.settle(probe, completion, retained=True)
        self._followup_probe_active = None
        if completion.error is not None:
            raise RuntimeError("Uncertain follow-up durability probe failed") from completion.error
        return completion.value == "exact"

    def _dispatch_exact_followup(self) -> WriterAttempt[AccountedSQLResult]:
        write = self._next_write
        if write is None:
            raise RuntimeError("Exact follow-up lost its original SQL batch")
        assert self._next_last_order is not None
        queue_attempt = self._queue.lease_through(self._lease_end())
        try:
            original = write.attempt
            leased = () if queue_attempt.lease is None else queue_attempt.lease.items
            original_lease = () if original.lease is None else original.lease.items
            if len(leased) != len(original_lease) or any(
                actual is not expected
                for actual, expected in zip(leased, original_lease, strict=True)
            ):
                raise RuntimeError("Exact follow-up queue lease changed after uncertain write")
            if len(queue_attempt.stream_losses) != len(original.stream_losses) or any(
                actual is not expected
                for actual, expected in zip(
                    queue_attempt.stream_losses, original.stream_losses, strict=True
                )
            ):
                raise RuntimeError("Exact follow-up loss marker changed after uncertain write")
            if queue_attempt.global_loss is not original.global_loss:
                raise RuntimeError(
                    "Exact follow-up global loss marker changed after uncertain write"
                )
            if queue_attempt.boundaries != original.boundaries:
                raise RuntimeError("Exact follow-up cycle boundary changed after uncertain write")
            resolutions = self._next_resolutions
            forgotten_through = self._forgotten_through

            def operation(connection):
                if probe_queue_batch(connection, write) != "exact":
                    raise ValueError("Follow-up durability changed before accounting settlement")
                return TransactionResult(
                    AccountedSQLResult(resolutions, forgotten_through=forgotten_through),
                    False,
                )

            attempt = self._inventory.dispatch(
                self._host,
                "facts",
                resolutions,
                operation,
                forgotten_through=forgotten_through,
            )
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._next_active = (attempt, queue_attempt)
        self._next_attempted = True
        self._next_uncertain = False
        return attempt

    def settle_next(
        self,
        attempt: WriterAttempt[AccountedSQLResult],
        completion: WriterCompletion[AccountedSQLResult],
    ) -> DurableWriteOutcome | None:
        if self._next_active is None or self._next_active[0] is not attempt:
            raise RuntimeError("Next-cycle writer attempt is not current")
        self._require_owned_inventory(include_next_marker=True)
        outcome = self._inventory.settle(
            self._host, attempt, completion, retained=completion.error is not None
        )
        queue_attempt = self._next_active[1]
        self._next_active = None
        if completion.error is None:
            self._queue.acknowledge(queue_attempt)
            if self._next_accepted_count > self._attempted_fact_count:
                attempted_end = self._attempted_fact_end
                assert attempted_end is not None
                settled_cycles = {
                    marker.cycle_id
                    for marker, _item in self._next_markers[: self._attempted_marker_count]
                }
                if self._old_boundary is not None:
                    settled_cycles.add(self._old_boundary.marker.cycle_id)
                for cycle_id in settled_cycles:
                    self._prepared_boundaries.pop(cycle_id, None)
                self._lost_boundaries.difference_update(settled_cycles)
                self._old_boundary = None
                for order in tuple(self._next_facts):
                    if (order.cycle_id, order.ordinal) <= (
                        attempted_end.cycle_id,
                        attempted_end.ordinal,
                    ):
                        del self._next_facts[order]
                for key, seed in tuple(self._seeds.items()):
                    order = seed.item.candidate.order
                    if (order.cycle_id, order.ordinal) <= (
                        attempted_end.cycle_id,
                        attempted_end.ordinal,
                    ):
                        del self._seeds[key]
                self._lost_by_stream = self._late_lost_by_stream
                self._late_lost_by_stream = {}
                self._start_sequence += (
                    len(self._old_facts)
                    + (self._old_marker_item is not None)
                    + self._attempted_fact_count
                    + self._attempted_marker_count
                    + self._attempted_loss_count
                )
                self._old_facts.clear()
                self._old_index.clear()
                self._old_marker_item = None
                self._old_batch = None
                self._old_failed = False
                self._next_accepted_count -= self._attempted_fact_count
                self._next_markers = self._next_markers[self._attempted_marker_count :]
                self._loss_items = self._loss_items[self._attempted_loss_count :]
                self._attempted_fact_count = 0
                self._attempted_fact_end = None
                self._attempted_marker_count = 0
                self._attempted_loss_count = 0
                self._next_write = None
                self._next_attempted = False
                self._next_uncertain = False
                self._next_resolutions = ()
            else:
                self._start_sequence = self._inventory.through_sequence
                self._old_settled = True
                self._old_failed = False
                self._old_batch = None
                self._old_marker_item = None
                self._old_boundary = None
                self._prepared_boundaries.clear()
                self._lost_boundaries.clear()
                self._next_write = None
                self._next_resolutions = ()
                self._next_attempted = False
                self._next_uncertain = False
                self._attempted_fact_count = 0
                self._attempted_fact_end = None
                self._attempted_marker_count = 0
                self._attempted_loss_count = 0
                self._old_facts.clear()
                self._next_facts.clear()
                self._seeds.clear()
                self._next_accepted_count = 0
                self._next_last_order = None
                self._forgotten_through = None
                self._lost_by_stream.clear()
                self._late_lost_by_stream.clear()
                self._old_index.clear()
                self._next_markers.clear()
                self._loss_items.clear()
        else:
            self._queue.retry(queue_attempt)
            self._next_attempted = False
            self._next_uncertain = True
        return outcome
