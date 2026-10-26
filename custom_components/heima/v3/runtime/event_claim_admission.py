"""O(1) CA4-159 event claim check and bounded producer diagnostics."""

from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Mapping

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import validate_fact_type
from ..contracts.instants import EvidenceInstant, validate_instant
from ..contracts.location import Location, location_key_json
from .producer_staging import ComposedFactProducers

_EVENT_CLAIM_CODE = "event_claim_violation"


@dataclass(frozen=True, slots=True)
class ProducerDiagnostic:
    producer_id: str
    code: str
    offending_ref: str
    count: int
    last_at: EvidenceInstant


class ProducerDiagnosticLedger:
    """Coordinator-owned memory ledger; no fact, storage write or callback."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], ProducerDiagnostic] = {}

    def record(
        self, *, producer_id: str, code: str, offending_ref: str, when: EvidenceInstant
    ) -> None:
        if type(producer_id) is not str or not producer_id:
            raise ValueError("Producer diagnostic needs a nonempty producer id")
        if type(code) is not str or not code:
            raise ValueError("Producer diagnostic needs a nonempty code")
        if type(offending_ref) is not str or len(offending_ref) > 64:
            raise ValueError("Producer diagnostic needs a bounded reference")
        instant = validate_instant(when)
        key = (producer_id, code)
        prior = self._entries.get(key)
        self._entries[key] = ProducerDiagnostic(
            producer_id,
            code,
            offending_ref,
            1 if prior is None else prior.count + 1,
            instant,
        )

    def snapshot(self) -> Mapping[tuple[str, str], ProducerDiagnostic]:
        return MappingProxyType(dict(self._entries))


class EventClaimAdmission:
    """Guard one event emission before its buffer/queue append owner is invoked.

    The caller still owns actor/source authority, generation selection, event
    family deduplication, order allocation and loss-free buffer/queue delivery.
    """

    def __init__(
        self, producers: ComposedFactProducers, diagnostics: ProducerDiagnosticLedger
    ) -> None:
        if type(producers) is not ComposedFactProducers:
            raise TypeError("Event admission needs composed producers")
        if type(diagnostics) is not ProducerDiagnosticLedger:
            raise TypeError("Event admission needs a producer diagnostic ledger")
        self._composition = producers
        self._claims = producers.event_by_key
        self._diagnostics = diagnostics

    @property
    def composition(self) -> ComposedFactProducers:
        """The staged snapshot whose exact keys this gate checks."""
        return self._composition

    def check(
        self, *, fact_type: str, where: Location, producer_id: str, when: EvidenceInstant
    ) -> bool:
        """Reject an undeclared exact key or wrong owner with one indexed lookup."""
        validate_fact_type(fact_type)
        if type(where) is not Location:
            raise TypeError("Event admission needs an exact Location")
        Location.__post_init__(where)
        if type(producer_id) is not str or not producer_id:
            raise ValueError("Event admission needs a nonempty producer id")
        canonical_json_bytes(producer_id)
        instant = validate_instant(when)
        claim = self._claims.get((fact_type, where))
        if claim is not None and claim.owner_id == producer_id:
            return True
        reference = sha256(canonical_json_bytes([fact_type, location_key_json(where)])).hexdigest()
        self._diagnostics.record(
            producer_id=producer_id,
            code=_EVENT_CLAIM_CODE,
            offending_ref=reference,
            when=instant,
        )
        return False
