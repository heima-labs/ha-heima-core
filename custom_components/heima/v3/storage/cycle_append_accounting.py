"""Bind every completed-cycle append position to one accounting obligation."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.instants import EvidenceInstant
from ..runtime.state_acceptance import AppendOrder, CompletedCycleBoundary
from .accounting_inventory import AccountingInventory, AccountingItem
from .continuity_accounting import ContinuityAccountingBarrier, continuity_barrier_accounted


@dataclass(frozen=True, slots=True, init=False)
class FullCycleAppendSnapshot:
    """A sealed append inventory, not complete HA intake or global closure.

    Independent audit/continuity/loss obligations are included in the captured
    accounting sequence if their admission owner registered them in the same
    inventory. This snapshot cannot discover an omitted producer.
    """

    completed: CompletedCycleBoundary
    accounting: ContinuityAccountingBarrier
    _inventory: AccountingInventory

    def __init__(self) -> None:
        raise TypeError("Seal a cycle through its append accounting owner")

    def is_accounted(
        self,
        *,
        previously_accounted_through: int,
        inventory_complete: bool,
        producer_blocked_at: EvidenceInstant | None,
    ) -> bool:
        """Ask the existing complete-prefix gate about matched durable outcomes."""
        return continuity_barrier_accounted(
            self.accounting,
            self._inventory.ranges(),
            previously_accounted_through=previously_accounted_through,
            inventory_complete=inventory_complete,
            producer_blocked_at=producer_blocked_at,
        )


class CycleAppendAccounting:
    """Register each accepted append at its original position, once.

    Construct on the coordinator thread before cycle admission. Call
    register_append synchronously for every accepted fact or append-positioned
    audit, including later DAG work. Independent obligations use the same
    AccountingInventory directly and are covered by its sequence barrier.
    """

    def __init__(self, inventory: AccountingInventory, cycle_id: int) -> None:
        if type(inventory) is not AccountingInventory:
            raise TypeError("Append accounting requires its concrete inventory")
        if type(cycle_id) is not int:
            raise TypeError("Append accounting requires a primitive cycle id")
        self._inventory = inventory
        self._cycle_id = cycle_id
        self._ordinals: set[int] = set()
        self._sealed = False

    def register_append(self, order: AppendOrder, kind: Literal["fact", "audit"]) -> AccountingItem:
        """Atomic identifier registration before handing an accepted item away."""
        if self._sealed:
            raise RuntimeError("Completed append accounting is sealed")
        if type(order) is not AppendOrder:
            raise TypeError("Append registration requires the coordinator order")
        AppendOrder.__post_init__(order)
        if order.cycle_id != self._cycle_id:
            raise ValueError("Append order belongs to another cycle")
        if type(kind) is not str:
            raise TypeError("Append accounting kind must be text")
        if kind not in ("fact", "audit"):
            raise ValueError("Append position requires a fact or audit obligation")
        if order.ordinal in self._ordinals:
            raise ValueError("Append position already has an obligation")
        if order.ordinal != len(self._ordinals) + 1:
            raise ValueError("Append obligations must follow coordinator order without gaps")
        item = self._inventory.register(kind)
        self._ordinals.add(order.ordinal)
        return item

    def seal(self, completed: CompletedCycleBoundary) -> FullCycleAppendSnapshot:
        """Require every append through the final allocator position, not intake."""
        if self._sealed:
            raise RuntimeError("Completed append accounting is sealed")
        if type(completed) is not CompletedCycleBoundary:
            raise TypeError("Append seal requires the coordinator completion")
        intake = completed.input_barrier
        if type(intake) is not CycleInputBarrier:
            raise TypeError("Completed cycle requires a concrete intake barrier")
        CycleInputBarrier.__post_init__(intake)
        if intake.cycle_id != self._cycle_id:
            raise ValueError("Completed cycle belongs to another append inventory")
        final = CycleInputBarrier(intake.cycle_id, intake.when, completed.max_append_ordinal)
        if final.max_append_ordinal < intake.max_append_ordinal:
            raise ValueError("Completed append position precedes intake")
        if len(self._ordinals) != final.max_append_ordinal:
            raise ValueError("Completed cycle has an unregistered append position")
        snapshot = object.__new__(FullCycleAppendSnapshot)
        object.__setattr__(snapshot, "completed", completed)
        object.__setattr__(snapshot, "accounting", self._inventory.barrier(intake.when))
        object.__setattr__(snapshot, "_inventory", self._inventory)
        self._ordinals.clear()
        self._sealed = True
        return snapshot
