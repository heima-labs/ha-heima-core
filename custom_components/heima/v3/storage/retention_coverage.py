"""Pure stream-scoped retention assessment from explicit durable evidence."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import EvidenceInstant, parse_instant
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings

type RetentionCoverage = Literal["complete", "truncated"]


@dataclass(frozen=True, slots=True)
class RetentionStreamEvidence:
    """One required stream's time floor, early prune and state predecessor.

    These are supplied by a durable reader, not inferred from record absence.
    A missing predecessor is normal for a state stream but truncates its read.
    """

    binding: LossStreamBinding
    effective_time_floor: EvidenceInstant | None
    last_early_pruning_at: EvidenceInstant | None
    predecessor_when: EvidenceInstant | None

    def __post_init__(self) -> None:
        if type(self.binding) is not LossStreamBinding:
            raise TypeError("Retention evidence requires a declared stream")
        LossStreamBinding.__post_init__(self.binding)
        for instant in (
            self.effective_time_floor,
            self.last_early_pruning_at,
            self.predecessor_when,
        ):
            if instant is not None:
                parse_instant(instant)
        if self.binding.kind == "event" and self.predecessor_when is not None:
            raise ValueError("Event retention has no predecessor")


def assess_retention_coverage(
    request: HistoryInterval,
    required: tuple[RetentionStreamEvidence, ...],
    *,
    metadata_trustworthy: bool,
) -> RetentionCoverage:
    """Require every stream's independent time and pruning proof.

    The caller must obtain the effective floor and last early-pruning marker
    from durable retention metadata, and a state predecessor from retained
    committed records. An absent floor or untrusted metadata cannot certify.
    """
    if not isinstance(request, HistoryInterval):
        raise TypeError("Retention coverage requires a bounded request")
    HistoryInterval.__post_init__(request)
    if type(required) is not tuple:
        raise TypeError("Retention streams require an immutable tuple")
    if type(metadata_trustworthy) is not bool:
        raise TypeError("Retention metadata trust requires a boolean")
    for stream in required:
        if type(stream) is not RetentionStreamEvidence:
            raise TypeError("Retention requires concrete stream evidence")
        RetentionStreamEvidence.__post_init__(stream)
    validate_loss_stream_bindings(tuple(stream.binding for stream in required))
    if not metadata_trustworthy:
        return "truncated"
    for stream in required:
        floor = stream.effective_time_floor
        if floor is None or request.start < floor:
            return "truncated"
        marker = stream.last_early_pruning_at
        if stream.binding.kind == "event":
            if marker is not None and request.start <= marker:
                return "truncated"
            continue
        predecessor = stream.predecessor_when
        if predecessor is None or predecessor > request.start:
            return "truncated"
        if marker is not None and marker >= predecessor:
            return "truncated"
    return "complete"
