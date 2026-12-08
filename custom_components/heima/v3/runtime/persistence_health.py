"""Authoritative retained-failure/write-outcome state for the future common host."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant

type DurableWriteResult = Literal["committed", "failed", "uncertain"]


def _write_kind(kind: str) -> None:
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


@dataclass(frozen=True, slots=True)
class WriteOutcomeRecord:
    """L0 §10 per-kind record: process-local, never persisted, no payload."""

    failure_count: int = 0
    last_failure_outcome: DurableWriteResult | None = None
    last_failure_detected_at: EvidenceInstant | None = None
    retained_failed_work: bool = False
    last_commit_at: EvidenceInstant | None = None


def _utc_now() -> EvidenceInstant:
    return EvidenceInstant(datetime.now(UTC).isoformat(timespec="microseconds"))


class PersistenceHealth:
    """No payloads; one retained-failure flag per explicitly installed write kind.

    Outcomes arrive in actual writer settlement order on the serialized coordinator.
    This interface does not infer a write from a SQL return/queue retry and does not
    deduplicate arbitrary out-of-order outcomes. Host dispatch/receipts are future.
    """

    def __init__(
        self, write_kinds: tuple[str, ...], now: Callable[[], EvidenceInstant] = _utc_now
    ) -> None:
        for kind in write_kinds:
            _write_kind(kind)
        self._kinds = frozenset(write_kinds)
        self._now = now
        self._records: dict[str, WriteOutcomeRecord] = {}
        self._failure_without_commit = False

    @property
    def records(self) -> Mapping[str, WriteOutcomeRecord]:
        """Settled-outcome record per write kind; a kind without outcomes is absent."""
        return MappingProxyType(self._records)

    @property
    def write_failing(self) -> bool:
        return self._failure_without_commit or any(
            record.retained_failed_work for record in self._records.values()
        )

    def install_kind(self, kind: str) -> None:
        """Register a writer kind when its host first reports a settled outcome."""
        _write_kind(kind)
        self._kinds = self._kinds | {kind}

    def record(self, outcome: DurableWriteOutcome | None) -> None:
        """None is explicitly no outcome: never opens or clears a cause."""
        if outcome is None:
            return
        self._require_kind(outcome.kind)
        prior = self._records.get(outcome.kind, WriteOutcomeRecord())
        if outcome.outcome == "committed":
            self._records[outcome.kind] = replace(
                prior, retained_failed_work=False, last_commit_at=self._now()
            )
            self._failure_without_commit = False
        else:
            self._records[outcome.kind] = replace(
                prior,
                failure_count=prior.failure_count + 1,
                last_failure_outcome=outcome.outcome,
                last_failure_detected_at=self._now(),
                retained_failed_work=outcome.retained,
            )
            self._failure_without_commit = True

    def release_failed_work(self, kind: str) -> None:
        """Owner no longer retains failed work (e.g. loss), not a write outcome."""
        self._require_kind(kind)
        prior = self._records.get(kind)
        if prior is not None:
            self._records[kind] = replace(prior, retained_failed_work=False)

    def _require_kind(self, kind: str) -> None:
        _write_kind(kind)
        if kind not in self._kinds:
            raise ValueError("Write kind is not in the installed inventory")
