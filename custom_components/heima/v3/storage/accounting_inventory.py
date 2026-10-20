"""Coordinator-owned accepted-work inventory with matched SQLite settlement."""

from collections.abc import Callable
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.instants import EvidenceInstant, parse_instant
from ..runtime.persistence_health import DurableWriteOutcome
from .continuity_accounting import ContinuityAccountingBarrier, DurabilityRange
from .writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)

type AccountingKind = Literal["fact", "audit", "continuity", "loss"]
type ResolvedDisposition = Literal["written", "loss_declared"]


@dataclass(frozen=True, slots=True, init=False)
class AccountingItem:
    """One accepted obligation in this coordinator's process-local namespace."""

    sequence: int
    kind: AccountingKind

    def __init__(self) -> None:
        raise TypeError("Register accounting items through their inventory")


@dataclass(frozen=True, slots=True)
class AccountingResolution:
    item: AccountingItem
    outcome: ResolvedDisposition

    def __post_init__(self) -> None:
        if type(self.item) is not AccountingItem:
            raise TypeError("Resolution requires an original accounting item")
        if type(self.outcome) is not str:
            raise TypeError("Resolution outcome must be text")
        if self.outcome not in ("written", "loss_declared"):
            raise ValueError("Unknown accounting resolution")


@dataclass(frozen=True, slots=True)
class AccountedSQLResult:
    """Trusted callback's exact durable membership, checked before COMMIT."""

    resolutions: tuple[AccountingResolution, ...]
    forgotten_through: int | None = None

    def __post_init__(self) -> None:
        if type(self.resolutions) is not tuple:
            raise TypeError("SQL membership requires an immutable tuple")
        for resolution in self.resolutions:
            AccountingResolution.__post_init__(resolution)
        if self.forgotten_through is not None:
            if type(self.forgotten_through) is not int:
                raise TypeError("Forgotten accounting boundary must be an integer")
            if self.forgotten_through < 1:
                raise ValueError("Forgotten accounting boundary must be positive")


@dataclass(frozen=True, slots=True, init=False)
class OrderlyDrainProof:
    """Frozen final boundary whose accepted obligations all settled as written.

    This is process-local evidence, not an observation-stop write or an HA
    lifecycle proof. The owner still supplies complete producer inventory.
    """

    barrier: ContinuityAccountingBarrier

    def __init__(self) -> None:
        raise TypeError("Orderly drain proof belongs to its accounting inventory")


class AccountingInventory:
    """Track only pending identifiers, never payloads; one matched write.

    Admission owners must register *every* accepted obligation synchronously. This
    class cannot discover an omitted producer, verify SQL callback truthfulness or
    establish a complete HA intake. Resolved runs are implicit and compacted as
    accounted ranges; their written/loss distinction remains in durable records.
    Those remain explicit integration duties.
    """

    def __init__(self) -> None:
        self._items: dict[int, AccountingItem] = {}
        self._accounted_runs: list[tuple[int, int]] = []
        self._through_sequence = 0
        self._retired_through = 0
        self._first_loss_declared_sequence: int | None = None
        self._drain_barrier: ContinuityAccountingBarrier | None = None
        self._active: tuple[SQLiteWriterHost, WriterAttempt[AccountedSQLResult]] | None = None
        self._active_items: frozenset[int] = frozenset()

    @property
    def through_sequence(self) -> int:
        return self._through_sequence

    @property
    def retired_through(self) -> int:
        return self._retired_through

    def register(self, kind: AccountingKind) -> AccountingItem:
        if self._drain_barrier is not None:
            raise RuntimeError("Accounting admission is frozen for orderly drain")
        if type(kind) is not str:
            raise TypeError("Accounting kind must be text")
        if kind not in ("fact", "audit", "continuity", "loss"):
            raise ValueError("Unknown accounting kind")
        item = object.__new__(AccountingItem)
        sequence = self._through_sequence + 1
        object.__setattr__(item, "sequence", sequence)
        object.__setattr__(item, "kind", kind)
        self._items[sequence] = item
        self._through_sequence = sequence
        return item

    def forget_discarded(self, item: AccountingItem) -> None:
        """Drop one evicted fact/audit object, leaving its sequence pending.

        The queue owner must have registered a matching pending loss marker
        before calling this. An active writer's original references remain
        explicit until its exact/absent completion is reconciled.
        """
        if type(item) is not AccountingItem or self._items.get(item.sequence) is not item:
            raise ValueError("Discard compaction requires a current original item")
        if item.kind not in ("fact", "audit"):
            raise ValueError("Only discarded facts or audits can be compacted")
        if item.sequence in self._active_items:
            raise RuntimeError("An active writer still owns this obligation")
        del self._items[item.sequence]

    def _mark_accounted(self, first: int, last: int) -> None:
        merged: list[tuple[int, int]] = []
        for start, end in self._accounted_runs:
            if end + 1 < first:
                merged.append((start, end))
            elif last + 1 < start:
                merged.append((first, last))
                first, last = start, end
            else:
                first, last = min(first, start), max(last, end)
        merged.append((first, last))
        self._accounted_runs = merged

    def _forgotten_pending_runs(self, through: int) -> tuple[tuple[int, int], ...]:
        blockers = [(sequence, sequence) for sequence in self._items if sequence <= through] + [
            run for run in self._accounted_runs if run[0] <= through
        ]
        blockers.sort()
        cursor = self._retired_through + 1
        missing: list[tuple[int, int]] = []
        for start, end in blockers:
            if start > cursor:
                missing.append((cursor, min(start - 1, through)))
            cursor = max(cursor, end + 1)
        if cursor <= through:
            missing.append((cursor, through))
        return tuple((first, last) for first, last in missing if first <= last)

    def _require_resolutions(self, resolutions: tuple[AccountingResolution, ...]) -> None:
        if type(resolutions) is not tuple:
            raise TypeError("Attempt membership requires an immutable tuple")
        if not resolutions:
            raise ValueError("An accounted attempt must resolve at least one obligation")
        seen: set[int] = set()
        for resolution in resolutions:
            AccountingResolution.__post_init__(resolution)
            sequence = resolution.item.sequence
            if sequence in seen:
                raise ValueError("An accounting item cannot occur twice in one attempt")
            seen.add(sequence)
            if self._items.get(sequence) is not resolution.item:
                raise ValueError("Accounting item is not a current pending obligation")
            if (
                resolution.item.kind in ("continuity", "loss")
                and resolution.outcome == "loss_declared"
            ):
                raise ValueError(
                    "A continuity or loss declaration cannot be resolved by its own loss"
                )

    def dispatch(
        self,
        host: SQLiteWriterHost,
        write_kind: str,
        resolutions: tuple[AccountingResolution, ...],
        operation: Callable[[Connection], TransactionResult[AccountedSQLResult]],
        *,
        retry_failed: bool = False,
        forgotten_through: int | None = None,
    ) -> WriterAttempt[AccountedSQLResult]:
        """Bind exact membership to one trusted SQL callback before worker COMMIT."""
        if self._active is not None:
            raise RuntimeError("An accounting attempt is already unsettled")
        self._require_resolutions(resolutions)
        if forgotten_through is not None:
            if type(forgotten_through) is not int:
                raise TypeError("Forgotten boundary must be an integer")
            if forgotten_through < 1 or forgotten_through > self._through_sequence:
                raise ValueError("Forgotten boundary exceeds accepted inventory")
        if not callable(operation):
            raise TypeError("Accounted SQL operation must be callable")

        def checked(connection: Connection) -> TransactionResult[AccountedSQLResult]:
            result = operation(connection)
            if type(result) is not TransactionResult:
                raise TypeError("Accounted SQL requires a transaction result")
            if type(result.value) is not AccountedSQLResult:
                raise TypeError("Accounted SQL requires exact membership")
            AccountedSQLResult.__post_init__(result.value)
            if result.value.forgotten_through != forgotten_through:
                raise ValueError("SQL forgotten membership differs from the attempt")
            returned = result.value.resolutions
            if len(returned) != len(resolutions) or any(
                actual.item is not expected.item or actual.outcome != expected.outcome
                for actual, expected in zip(returned, resolutions, strict=True)
            ):
                raise ValueError("SQL membership differs from the accepted attempt")
            return result

        attempt = host.dispatch(write_kind, checked, write_pending=True, retry_failed=retry_failed)
        self._active = (host, attempt)
        self._active_items = frozenset(resolution.item.sequence for resolution in resolutions)
        return attempt

    def settle(
        self,
        host: SQLiteWriterHost,
        attempt: WriterAttempt[AccountedSQLResult],
        completion: WriterCompletion[AccountedSQLResult],
        *,
        retained: bool,
    ) -> DurableWriteOutcome | None:
        """Resolve only the original attempt after the host verifies its completion."""
        if self._active is None or self._active[0] is not host or self._active[1] is not attempt:
            raise RuntimeError("Accounting attempt is not current")
        outcome = host.settle(attempt, completion, retained=retained)
        if completion.error is None:
            result = completion.value
            if type(result) is not AccountedSQLResult:
                raise RuntimeError("Successful accounted writer lost its membership")
            if result.forgotten_through is not None:
                for first, last in self._forgotten_pending_runs(result.forgotten_through):
                    self._mark_accounted(first, last)
                    if (
                        self._first_loss_declared_sequence is None
                        or first < self._first_loss_declared_sequence
                    ):
                        self._first_loss_declared_sequence = first
            for resolution in result.resolutions:
                if resolution.outcome == "loss_declared":
                    sequence = resolution.item.sequence
                    if (
                        self._first_loss_declared_sequence is None
                        or sequence < self._first_loss_declared_sequence
                    ):
                        self._first_loss_declared_sequence = sequence
                del self._items[resolution.item.sequence]
                self._mark_accounted(resolution.item.sequence, resolution.item.sequence)
        self._active = None
        self._active_items = frozenset()
        return outcome

    def barrier(self, observed_at: EvidenceInstant) -> ContinuityAccountingBarrier:
        return ContinuityAccountingBarrier(self.through_sequence, observed_at)

    def freeze_orderly_drain(self, observed_at: EvidenceInstant) -> ContinuityAccountingBarrier:
        """Stop accepting obligations at the owner's final observation barrier."""
        if self._drain_barrier is not None:
            raise RuntimeError("Orderly drain is already frozen")
        barrier = self.barrier(observed_at)
        self._drain_barrier = barrier
        return barrier

    def require_written_drain(
        self, *, inventory_complete: bool, producer_blocked_at: EvidenceInstant | None
    ) -> OrderlyDrainProof:
        """Issue proof only after every frozen obligation has a written receipt.

        An earlier declared loss remains disqualifying after range retirement.
        This cannot discover omitted producers or verify a false SQL callback;
        the coordinator must supply those separate ownership guarantees.
        """
        barrier = self._drain_barrier
        if barrier is None:
            raise RuntimeError("Orderly drain has not been frozen")
        if type(inventory_complete) is not bool:
            raise TypeError("Orderly drain completeness must be boolean")
        if producer_blocked_at is not None:
            parse_instant(producer_blocked_at)
        if self._active is not None or any(entry.outcome == "pending" for entry in self.ranges()):
            raise RuntimeError("Orderly drain still has pending obligations")
        if self._first_loss_declared_sequence is not None:
            raise RuntimeError("Orderly drain includes declared loss")
        if not inventory_complete:
            raise RuntimeError("Orderly drain inventory is not complete")
        if producer_blocked_at is not None:
            raise RuntimeError("Orderly drain has a blocked producer")
        proof = object.__new__(OrderlyDrainProof)
        object.__setattr__(proof, "barrier", barrier)
        return proof

    def retire_accounted_through(self, sequence: int) -> None:
        """Prune only a resolved prefix after its matched durable watermark.

        The future watermark owner must call this after its own exact COMMIT
        settlement. This is range reclamation, never issuance of a proof or
        advancement of the durable watermark.
        """
        if type(sequence) is not int:
            raise TypeError("Retirement sequence must be a non-boolean integer")
        if sequence < self._retired_through or sequence > self.through_sequence:
            raise ValueError("Retirement must advance within the accepted inventory")
        if any(
            entry.outcome == "pending" and entry.first_sequence <= sequence
            for entry in self.ranges()
        ):
            raise RuntimeError("Cannot retire an unresolved accounting obligation")
        self._retired_through = sequence
        self._accounted_runs = [
            (max(start, sequence + 1), end) for start, end in self._accounted_runs if end > sequence
        ]

    def ranges(self) -> tuple[DurabilityRange, ...]:
        """Current complete inventory projection, including every pending item."""
        if self._retired_through == self.through_sequence:
            return ()
        ranges: list[DurabilityRange] = []
        cursor = self._retired_through + 1
        for first, last in self._accounted_runs:
            if first > cursor:
                ranges.append(DurabilityRange(cursor, first - 1, "pending"))
            ranges.append(DurabilityRange(first, last, "accounted"))
            cursor = last + 1
        if cursor <= self.through_sequence:
            ranges.append(DurabilityRange(cursor, self.through_sequence, "pending"))
        return tuple(ranges)
