"""Apply a prepared Layer-2 Fusion stability cutover between cycles."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.deadlines import Unrepresentable
from .clock import ExecutionClockReading
from .fusion_deadline_jobs import rearm_rebased_fusion_deadline
from .fusion_stability import (
    FusionDeadline,
    FusionStabilityState,
    rebase_unaffected_fusion_stability,
)
from .registry_impact import Layer2CutoverPlan
from .timing import AtJobScheduler

type DeadlineDelivery = Callable[[str, FusionDeadline], None]


@dataclass(frozen=True, slots=True)
class FusionCutoverState:
    runtime: Mapping[str, FusionStabilityState]
    unrepresentable: tuple[tuple[str, Unrepresentable], ...]


def apply_fusion_stability_cutover(
    old_runtime: Mapping[str, FusionStabilityState],
    plan: Layer2CutoverPlan,
    scheduler: AtJobScheduler,
    new_generation_id: str,
    *,
    now_seconds: float,
    clock: ExecutionClockReading,
    on_deadline: DeadlineDelivery,
) -> FusionCutoverState:
    """Cancel changed rules and rearm only unaffected old elapsed deadlines."""
    if not isinstance(old_runtime, Mapping) or type(plan) is not Layer2CutoverPlan:
        raise TypeError("Fusion cutover needs old states and a prepared Layer-2 plan")
    if type(scheduler) is not AtJobScheduler or not callable(on_deadline):
        raise TypeError("Fusion cutover needs a scheduler and delivery port")
    if type(new_generation_id) is not str or not new_generation_id:
        raise ValueError("Fusion cutover needs a new generation id")
    if plan.cancel_old_fusion_ids & plan.retain_fusion_ids:
        raise ValueError("Fusion cutover cannot cancel a retained rule")
    if not old_runtime.keys() <= plan.cancel_old_fusion_ids | plan.retain_fusion_ids:
        raise ValueError("Fusion cutover plan omits an old runtime rule")
    for fusion_id, state in old_runtime.items():
        if type(fusion_id) is not str or type(state) is not FusionStabilityState:
            raise TypeError("Fusion cutover needs concrete keyed runtime states")
    for fusion_id in sorted(plan.cancel_old_fusion_ids):
        scheduler.cancel("layer2.fusion", fusion_id)
    retained: dict[str, FusionStabilityState] = {}
    failures: list[tuple[str, Unrepresentable]] = []
    for fusion_id in sorted(plan.retain_fusion_ids):
        old_state = old_runtime.get(fusion_id)
        if old_state is None:
            scheduler.cancel("layer2.fusion", fusion_id)
            continue
        rebased = rebase_unaffected_fusion_stability(old_state, new_generation_id)

        def deliver(deadline: FusionDeadline, selected_id: str = fusion_id) -> None:
            on_deadline(selected_id, deadline)

        settled = rearm_rebased_fusion_deadline(
            scheduler,
            fusion_id,
            rebased,
            now_seconds=now_seconds,
            clock=clock,
            callback=deliver,
        )
        retained[fusion_id] = settled.state
        if settled.unrepresentable is not None:
            failures.append((fusion_id, settled.unrepresentable))
    return FusionCutoverState(MappingProxyType(retained), tuple(failures))
