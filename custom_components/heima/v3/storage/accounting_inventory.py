"""Coordinator-owned accepted-work inventory with matched SQLite settlement."""

from collections.abc import Callable
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.instants import EvidenceInstant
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

    def __post_init__(self) -> None:
        if type(self.resolutions) is not tuple:
            raise TypeError("SQL membership requires an immutable tuple")
        for resolution in self.resolutions:
            AccountingResolution.__post_init__(resolution)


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
        self._through_sequence = 0
        self._retired_through = 0
        self._active: tuple[SQLiteWriterHost, WriterAttempt[AccountedSQLResult]] | None = None

    @property
    def through_sequence(self) -> int:
        return self._through_sequence

    @property
    def retired_through(self) -> int:
        return self._retired_through

    def register(self, kind: AccountingKind) -> AccountingItem:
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
    ) -> WriterAttempt[AccountedSQLResult]:
        """Bind exact membership to one trusted SQL callback before worker COMMIT."""
        if self._active is not None:
            raise RuntimeError("An accounting attempt is already unsettled")
        self._require_resolutions(resolutions)
        if not callable(operation):
            raise TypeError("Accounted SQL operation must be callable")

        def checked(connection: Connection) -> TransactionResult[AccountedSQLResult]:
            result = operation(connection)
            if type(result) is not TransactionResult:
                raise TypeError("Accounted SQL requires a transaction result")
            if type(result.value) is not AccountedSQLResult:
                raise TypeError("Accounted SQL requires exact membership")
            AccountedSQLResult.__post_init__(result.value)
            returned = result.value.resolutions
            if len(returned) != len(resolutions) or any(
                actual.item is not expected.item or actual.outcome != expected.outcome
                for actual, expected in zip(returned, resolutions, strict=True)
            ):
                raise ValueError("SQL membership differs from the accepted attempt")
            return result

        attempt = host.dispatch(write_kind, checked, write_pending=True, retry_failed=retry_failed)
        self._active = (host, attempt)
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
            for resolution in result.resolutions:
                del self._items[resolution.item.sequence]
        self._active = None
        return outcome

    def barrier(self, observed_at: EvidenceInstant) -> ContinuityAccountingBarrier:
        return ContinuityAccountingBarrier(self.through_sequence, observed_at)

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
        if any(item_sequence <= sequence for item_sequence in self._items):
            raise RuntimeError("Cannot retire an unresolved accounting obligation")
        self._retired_through = sequence

    def ranges(self) -> tuple[DurabilityRange, ...]:
        """Current complete inventory projection, including every pending item."""
        if self._retired_through == self.through_sequence:
            return ()
        ranges: list[DurabilityRange] = []
        next_sequence = self._retired_through + 1
        for sequence in sorted(self._items):
            if sequence > next_sequence:
                ranges.append(DurabilityRange(next_sequence, sequence - 1, "accounted"))
            if (
                ranges
                and ranges[-1].outcome == "pending"
                and ranges[-1].last_sequence == sequence - 1
            ):
                preceding = ranges[-1]
                ranges[-1] = DurabilityRange(preceding.first_sequence, sequence, "pending")
            else:
                ranges.append(DurabilityRange(sequence, sequence, "pending"))
            next_sequence = sequence + 1
        if next_sequence <= self.through_sequence:
            ranges.append(DurabilityRange(next_sequence, self.through_sequence, "accounted"))
        return tuple(ranges)
