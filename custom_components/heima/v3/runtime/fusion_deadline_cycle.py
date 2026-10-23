"""Execute one delivered Fusion deadline under a Layer-0/1 cycle lease."""

from .cycle_runner import Layer01CycleRunner
from .fusion_cycle import FusionCycleOwner, FusionCycleResult
from .fusion_stability import FusionDeadline


def run_fusion_deadline_cycle(
    runner: Layer01CycleRunner,
    fusion: FusionCycleOwner,
    fusion_id: str,
    deadline: FusionDeadline,
    *,
    now_seconds: float,
    correlation_id: str,
) -> FusionCycleResult:
    """Reevaluate fresh in-memory inputs and seal one callback-only cycle.

    The outer adapter invokes this on the same serialized loop as AtJob
    dispatch. There is no HA read in a deadline-only cycle. The Fusion owner
    forwards changed facts inline before the lease can complete.
    """
    if type(runner) is not Layer01CycleRunner or type(fusion) is not FusionCycleOwner:
        raise TypeError("Fusion deadline needs the active cycle and DAG owners")
    if type(fusion_id) is not str or type(deadline) is not FusionDeadline:
        raise TypeError("Fusion deadline needs a staged rule id and captured intent")
    lease = runner.begin(correlation_id)
    try:
        runner.capture_after_intake(lease)
        reading = lease.tick.comparison.execution_clock
        assert reading is not None
        result = fusion.run(
            lease.state,
            lease.previous,
            now_seconds=now_seconds,
            clock=reading,
            callback=deadline,
            fusion_id=fusion_id,
        )
        runner.complete(lease, runner.final_state_facts(lease))
        return result
    except Exception:
        runner.abort(lease)
        raise
