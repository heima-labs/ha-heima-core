"""Bridge Layer-2 Fusion deadline intents to Layer-0 elapsed AtJobs."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite

from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.timing import AtJob, Window
from .clock import ExecutionClockReading
from .fusion_stability import FusionDeadline, FusionStabilityDecision, FusionStabilityState
from .timing import AtJobScheduler

_OWNER = "layer2.fusion"
type FusionDeadlineCallback = Callable[[FusionDeadline], None]


@dataclass(frozen=True, slots=True)
class FusionDeadlineSettlement:
    state: FusionStabilityState
    unrepresentable: Unrepresentable | None = None


def plan_fusion_deadline_job(
    fusion_id: str,
    deadline: FusionDeadline,
    *,
    now_seconds: float,
    clock: ExecutionClockReading,
) -> AtJob | Unrepresentable:
    if type(fusion_id) is not str or not fusion_id:
        raise ValueError("Fusion deadline needs a rule id")
    if type(deadline) is not FusionDeadline or type(clock) is not ExecutionClockReading:
        raise TypeError("Fusion deadline needs a frozen intent and execution clock")
    if type(now_seconds) not in (int, float) or not isfinite(now_seconds):
        raise ValueError("Fusion deadline needs a finite monotonic instant")
    delay = deadline.due_seconds - now_seconds
    if not isfinite(delay) or delay <= 0:
        raise ValueError("Fusion deadline must be armed before its due time")
    due = derive_instant(clock.cycle_instant, Window(delay))
    if isinstance(due, Unrepresentable):
        return due
    return AtJob(fusion_id, _OWNER, due, deadline.kind, "elapsed")


def apply_fusion_deadline_decision(
    scheduler: AtJobScheduler,
    fusion_id: str,
    decision: FusionStabilityDecision,
    *,
    now_seconds: float,
    clock: ExecutionClockReading,
    callback: FusionDeadlineCallback,
) -> Unrepresentable | None:
    """Cancel old arm, install new arm, return any representability failure."""
    if type(scheduler) is not AtJobScheduler or type(decision) is not FusionStabilityDecision:
        raise TypeError("Fusion deadline adapter needs a scheduler and decision")
    if not callable(callback):
        raise TypeError("Fusion deadline adapter needs an owner callback")
    if decision.cancel_token is not None:
        scheduler.cancel(_OWNER, fusion_id)
    arm = decision.arm
    if arm is None:
        return None
    job = plan_fusion_deadline_job(fusion_id, arm, now_seconds=now_seconds, clock=clock)
    if isinstance(job, Unrepresentable):
        return job
    scheduler.register(job, clock, lambda _job: callback(arm))
    return None


def settle_fusion_deadline_decision(
    scheduler: AtJobScheduler,
    fusion_id: str,
    decision: FusionStabilityDecision,
    *,
    now_seconds: float,
    clock: ExecutionClockReading,
    callback: FusionDeadlineCallback,
) -> FusionDeadlineSettlement:
    """Never retain pending runtime state when its new deadline cannot arm."""
    failure = apply_fusion_deadline_decision(
        scheduler,
        fusion_id,
        decision,
        now_seconds=now_seconds,
        clock=clock,
        callback=callback,
    )
    if isinstance(failure, Unrepresentable):
        state = decision.state
        return FusionDeadlineSettlement(
            FusionStabilityState(state.generation_id, state.next_token), failure
        )
    return FusionDeadlineSettlement(decision.state)
