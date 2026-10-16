"""Read-only runtime health transitions, outside the house-fact DAG (L0 §10.1)."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal, Protocol, get_args

from .canonical_json import canonical_json_bytes
from .instants import EvidenceInstant, parse_instant

type RuntimeErrorCause = Literal["no_active_manifest", "persistence_write_failing"]
type RuntimeHealthPhase = Literal["error_opened", "causes_changed", "restored"]
_CAUSES = get_args(RuntimeErrorCause.__value__)
_PHASES = get_args(RuntimeHealthPhase.__value__)


def _identity_text(value: str) -> None:
    if type(value) is not str:
        raise TypeError("Health identity requires a primitive string")
    if not value:
        raise ValueError("Health identity must be nonempty")
    canonical_json_bytes(value)


def _sequence(value: int) -> None:
    if type(value) is not int:
        raise TypeError("Health sequence requires a primitive integer")
    if value < 1:
        raise ValueError("Health sequences start at one")
    canonical_json_bytes(value)


def canonical_error_causes(causes: tuple[RuntimeErrorCause, ...]) -> tuple[RuntimeErrorCause, ...]:
    if type(causes) is not tuple:
        raise TypeError("Health causes require an immutable tuple")
    for cause in causes:
        if type(cause) is not str:
            raise TypeError("Health cause requires a primitive string")
        if cause not in _CAUSES:
            raise ValueError("Unknown runtime error cause")
    return tuple(sorted(set(causes)))


def runtime_health_operation_id(run_id: str, transition_sequence: int) -> str:
    _identity_text(run_id)
    _sequence(transition_sequence)
    return sha256(
        b"system.health.operation.v1:" + canonical_json_bytes([run_id, transition_sequence])
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class RuntimeHealthOccurrence:
    operation_id: str
    transition_sequence: int
    phase: RuntimeHealthPhase
    causes: tuple[RuntimeErrorCause, ...]
    detected_at: EvidenceInstant

    def __post_init__(self) -> None:
        _identity_text(self.operation_id)
        if len(self.operation_id) != 64:
            raise ValueError("Health operation id must be a SHA-256 hex digest")
        if any(char not in "0123456789abcdef" for char in self.operation_id):
            raise ValueError("Health operation id must use lowercase hexadecimal")
        _sequence(self.transition_sequence)
        if type(self.phase) is not str:
            raise TypeError("Health phase requires a primitive string")
        if self.phase not in _PHASES:
            raise ValueError("Unknown runtime health phase")
        canonical = canonical_error_causes(self.causes)
        if not canonical:
            raise ValueError("An occurrence always carries nonempty causes")
        if canonical != self.causes:
            raise ValueError("Occurrence causes must be distinct and in ASCII order")
        parse_instant(self.detected_at)


def build_runtime_health_occurrence(
    run_id: str,
    transition_sequence: int,
    phase: RuntimeHealthPhase,
    causes: tuple[RuntimeErrorCause, ...],
    detected_at: EvidenceInstant,
) -> RuntimeHealthOccurrence:
    return RuntimeHealthOccurrence(
        runtime_health_operation_id(run_id, transition_sequence),
        transition_sequence,
        phase,
        canonical_error_causes(causes),
        detected_at,
    )


class RuntimeHealthConsumer(Protocol):
    """Host fan-out boundary for Layer 6 and Layer 8; no cycle or action input."""

    def on_runtime_health(self, occurrence: RuntimeHealthOccurrence) -> None: ...
