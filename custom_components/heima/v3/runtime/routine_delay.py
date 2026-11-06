"""One process-local delayed vacancy action per current routine activation."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.timing import AtJob
from .clock import ExecutionClockReading
from .routine_decision import RoutinePlan
from .timing import AtJobScheduler

_OWNER = "layer5.delayed_action"


@dataclass(slots=True)
class _Occurrence:
    action_id: str
    anchor: EvidenceInstant
    due: EvidenceInstant
    job_id: str
    revision: int
    armed: bool = False
    suspended: bool = False
    executed: bool = False
    last_veto_signature: tuple[object, ...] | None = None


class RoutineDelayOwner:
    """Retain only the live anchor; each callback requests a fresh decision."""

    def __init__(
        self,
        scheduler: AtJobScheduler,
        read_execution: Callable[[], ExecutionClockReading],
        request_cycle: Callable[[], None],
    ) -> None:
        self._scheduler = scheduler
        self._read_execution = read_execution
        self._request_cycle = request_cycle
        self._occurrences: dict[tuple[str, str], _Occurrence] = {}

    def cancel(self, plan: RoutinePlan, generation_id: str) -> None:
        current = self._occurrences.pop((plan.reaction_id, generation_id), None)
        if current is not None:
            self._scheduler.cancel(_OWNER, current.job_id)

    def retain_automatic(self, current_pairs: frozenset[tuple[str, str]]) -> None:
        """Retire occurrences without current automatic authority."""
        for key, occurrence in tuple(self._occurrences.items()):
            if key not in current_pairs:
                self._scheduler.cancel(_OWNER, occurrence.job_id)
                del self._occurrences[key]

    def cancel_reactions(self, reaction_ids: frozenset[str]) -> None:
        """Cancel predecessor jobs at a committed Reaction configuration swap."""
        for key, occurrence in tuple(self._occurrences.items()):
            if key[0] in reaction_ids:
                self._scheduler.cancel(_OWNER, occurrence.job_id)
                del self._occurrences[key]

    def observe(
        self,
        plan: RoutinePlan,
        generation_id: str,
        *,
        state: str | None,
        available: bool,
        now: EvidenceInstant,
        signature: tuple[object, ...],
    ) -> str | None:
        """Return the one due action id only after fresh qualifying state."""
        if plan.delay_window is None:
            return None
        key = plan.reaction_id, generation_id
        if available and state != "absent":
            self.cancel(plan, generation_id)
            return None
        current = self._occurrences.get(key)
        if not available:
            if current is not None and not current.suspended:
                current.suspended = True
                current.armed = False
                current.revision += 1
                current.last_veto_signature = None
                self._scheduler.cancel(_OWNER, current.job_id)
            return None
        if current is None:
            anchor = now
            due = format_instant(
                parse_instant(anchor) + timedelta(seconds=plan.delay_window.seed.seconds)
            )
            action_id = sha256(
                canonical_json_bytes((plan.reaction_id, generation_id, anchor, "delayed_action"))
            ).hexdigest()
            job_id = sha256(
                canonical_json_bytes((plan.reaction_id, generation_id, action_id, "delayed_action"))
            ).hexdigest()
            current = _Occurrence(action_id, anchor, due, job_id, 1)
            self._occurrences[key] = current
        if current.executed:
            return None
        current.suspended = False
        if parse_instant(now) >= parse_instant(current.due):
            if current.last_veto_signature == signature:
                return None
            current.armed = False
            self._scheduler.cancel(_OWNER, current.job_id)
            return current.action_id
        if not current.armed:
            self._arm(key, current)
        return None

    def veto(self, plan: RoutinePlan, generation_id: str, signature: tuple[object, ...]) -> None:
        current = self._occurrences.get((plan.reaction_id, generation_id))
        if current is not None:
            current.last_veto_signature = signature

    def consume(self, plan: RoutinePlan, generation_id: str) -> None:
        current = self._occurrences.get((plan.reaction_id, generation_id))
        if current is not None:
            current.executed = True
            self._scheduler.cancel(_OWNER, current.job_id)

    def _arm(self, key: tuple[str, str], current: _Occurrence) -> None:
        current.revision += 1
        revision = current.revision
        current.armed = True
        self._scheduler.register(
            AtJob(current.job_id, _OWNER, current.due, "vacancy_action", "elapsed"),
            self._read_execution(),
            lambda _job: self._due(key, current.action_id, current.due, revision),
        )

    def _due(
        self, key: tuple[str, str], action_id: str, due: EvidenceInstant, revision: int
    ) -> None:
        current = self._occurrences.get(key)
        if (
            current is None
            or current.action_id != action_id
            or current.due != due
            or current.revision != revision
            or current.executed
            or current.suspended
            or not current.armed
        ):
            return
        current.armed = False
        self._request_cycle()
