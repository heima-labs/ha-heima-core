"""Conservative §7.2 labels for an established checkpoint difference."""

from typing import Literal

type RecoveryEntityLabel = Literal["unknown_during_downtime", "power_restore_candidate"]


def classify_recovery_difference(
    *, differed_from_checkpoint: bool, matches_known_power_on_behavior: bool
) -> RecoveryEntityLabel | None:
    """A plausible reset labels ambiguity; it never proves a power event."""
    if (
        type(differed_from_checkpoint) is not bool
        or type(matches_known_power_on_behavior) is not bool
    ):
        raise TypeError("Recovery difference inputs must be boolean")
    if not differed_from_checkpoint:
        return None
    if matches_known_power_on_behavior:
        return "power_restore_candidate"
    return "unknown_during_downtime"
