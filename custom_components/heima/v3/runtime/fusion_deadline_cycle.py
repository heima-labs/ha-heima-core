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
