"""Authoritative retained-failure/write-outcome state for the future common host."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes

type DurableWriteResult = Literal["committed", "failed", "uncertain"]


def _write_kind(kind: str) -> None:
    if type(kind) is not str:
        raise TypeError("Write kind requires a primitive string")
    if not kind:
        raise ValueError("Write kind must be nonempty")
    canonical_json_bytes(kind)


@dataclass(frozen=True, slots=True)
class DurableWriteOutcome:
    """Actual mutating transaction, including setup needed for that write.

    retained is the owner's failed-work state; on success it may describe remaining
    backlog, which cannot keep the cause open. Reads/no-op commits/closed refusals
    are NOT outcomes. The host represents these as None, not a successful write.
    """

    kind: str
    outcome: DurableWriteResult
    retained: bool

    def __post_init__(self) -> None:
        _write_kind(self.kind)
        if type(self.outcome) is not str:
            raise TypeError("Write outcome requires a primitive string")
        if self.outcome not in ("committed", "failed", "uncertain"):
            raise ValueError("Unknown durable write outcome")
        if type(self.retained) is not bool:
            raise TypeError("Retained failed-work state requires a boolean")


class PersistenceHealth:
    """No payloads; one retained-failure flag per explicitly installed write kind.

    Outcomes arrive in actual writer settlement order on the serialized coordinator.
    This interface does not infer a write from a SQL return/queue retry and does not
    deduplicate arbitrary out-of-order outcomes. Host dispatch/receipts are future.
    """

    def __init__(self, write_kinds: tuple[str, ...]) -> None:
        if type(write_kinds) is not tuple:
            raise TypeError("Write inventory requires an immutable tuple")
        for kind in write_kinds:
            _write_kind(kind)
        self._kinds = frozenset(write_kinds)
        self._retained_failed: set[str] = set()
        self._failure_without_commit = False

    @property
    def write_failing(self) -> bool:
        return bool(self._retained_failed) or self._failure_without_commit

    def record(self, outcome: DurableWriteOutcome | None) -> None:
        """None is explicitly no outcome: never opens or clears a cause."""
        if outcome is None:
            return
        if type(outcome) is not DurableWriteOutcome:
            raise TypeError("Persistence health requires a durable write outcome")
        self._require_kind(outcome.kind)
        if outcome.outcome == "committed":
            self._retained_failed.discard(outcome.kind)
            self._failure_without_commit = False
        else:
            self._failure_without_commit = True
            if outcome.retained:
                self._retained_failed.add(outcome.kind)
            else:
                self._retained_failed.discard(outcome.kind)

    def release_failed_work(self, kind: str) -> None:
        """Owner no longer retains failed work (e.g. loss), not a write outcome."""
        self._require_kind(kind)
        self._retained_failed.discard(kind)

    def _require_kind(self, kind: str) -> None:
        _write_kind(kind)
        if kind not in self._kinds:
            raise ValueError("Write kind is not in the installed inventory")
