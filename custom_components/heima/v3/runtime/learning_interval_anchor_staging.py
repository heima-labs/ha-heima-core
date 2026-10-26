"""Stage a slow-path Layer-3 interval anchor with its five-minute floor."""

from dataclasses import dataclass

from ..contracts.timing import Window

_MIN_SAMPLING_INTERVAL_SECONDS = 5 * 60


@dataclass(frozen=True, slots=True)
class IntervalAnchor:
    sampling_interval: Window


@dataclass(frozen=True, slots=True, init=False)
class StagedIntervalAnchor:
    declaration: IntervalAnchor
    sampling_interval: Window

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage an interval anchor before use")


def stage_interval_anchor(anchor: IntervalAnchor) -> StagedIntervalAnchor:
    """Validate a cadence; this does not schedule an engine-cycle timer."""
    if type(anchor) is not IntervalAnchor:
        raise TypeError("Interval anchor needs a concrete declaration")
    if type(anchor.sampling_interval) is not Window:
        raise TypeError("Interval anchor sampling interval must be a Window")
    window = Window(anchor.sampling_interval.seconds)
    if window.seconds < _MIN_SAMPLING_INTERVAL_SECONDS:
        raise ValueError("Interval anchor sampling interval must be at least five minutes")
    staged = object.__new__(StagedIntervalAnchor)
    object.__setattr__(staged, "declaration", anchor)
    object.__setattr__(staged, "sampling_interval", window)
    return staged
