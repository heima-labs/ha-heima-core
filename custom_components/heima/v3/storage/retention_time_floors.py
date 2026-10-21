"""Effective per-type time-retention floor from staged needs and prior pruning."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.timing import Window

DEFAULT_RETENTION_SECONDS = 14 * 24 * 60 * 60


def effective_retention_window(requirements: tuple[Window, ...]) -> Window:
    """Use the larger of the system-wide 14 days and declared durations."""
    if type(requirements) is not tuple:
        raise TypeError("Retention needs require an immutable staged snapshot")
    longest = Window(DEFAULT_RETENTION_SECONDS)
    for requirement in requirements:
        if not isinstance(requirement, Window):
            raise TypeError("Retention need requires Window")
        validated = Window(requirement.seconds)
        if validated.seconds > longest.seconds:
            longest = validated
    return longest


def effective_retention_floor(
    now: EvidenceInstant,
    requirements: tuple[Window, ...],
    last_time_prune_cutoff: EvidenceInstant | None,
) -> EvidenceInstant:
    """A longer new declaration cannot restore already time-pruned history.

    `last_time_prune_cutoff` is the durable high-water cutoff applied by the
    maintenance transaction. It advances only in that transaction and may
    conservatively limit a new longer retention requirement.
    """
    current = parse_instant(now)
    duration = effective_retention_window(requirements)
    numerator, denominator = Decimal(
        canonical_json_bytes(duration.seconds).decode("ascii")
    ).as_integer_ratio()
    # now is on the microsecond grid. The first representable instant at or
    # after now - exact duration subtracts only whole duration microseconds.
    whole_microseconds = (numerator * 1_000_000) // denominator
    elapsed = current - datetime.min.replace(tzinfo=UTC)
    available = (elapsed.days * 86_400 + elapsed.seconds) * 1_000_000 + elapsed.microseconds
    target = (
        datetime.min.replace(tzinfo=UTC)
        if whole_microseconds >= available
        else current - timedelta(microseconds=whole_microseconds)
    )
    target_instant = format_instant(target)
    if last_time_prune_cutoff is None:
        return target_instant
    parse_instant(last_time_prune_cutoff)
    if last_time_prune_cutoff > now:
        raise ValueError("Time-pruning cutoff follows the read instant")
    return max(target_instant, last_time_prune_cutoff)
