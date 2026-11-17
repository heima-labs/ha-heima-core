"""CA4-158 semantic signatures for core household facts without ordinary rules."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .declared_context_staging import (
    StagedDeclaredContext,
    declared_context_value_contracts,
)
from .fact_consumer_impact import ProducerValueSignature
from .fusion_staging import FusionCandidate
from .person_producers import PersonProducerPlan

_GUEST_VERSION = "1"
_ABSENCE_VERSION = "1"
_UNTRACKED_PRESENCE_VERSION = "1"
_GUEST_TYPE = "household.guest_stay"
_ABSENCE_TYPE = "household.planned_absence"


@dataclass(frozen=True, slots=True, init=False)
class CoreHouseholdProducerRecord:
    core_producer_id: str
    claim: tuple[str, Location]
    signature: ProducerValueSignature

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a core household producer before use")


def _record(
    producer_id: str,
    claim: tuple[str, Location],
    signature: ProducerValueSignature,
) -> CoreHouseholdProducerRecord:
    result = object.__new__(CoreHouseholdProducerRecord)
    object.__setattr__(result, "core_producer_id", producer_id)
    object.__setattr__(result, "claim", claim)
    object.__setattr__(result, "signature", signature)
    return result


def _signature(
    producer_id: str,
    version: str,
    contract: FactValueContract,
    inputs: dict[str, list[str]],
) -> ProducerValueSignature:
    projection = [producer_id, version, contract.schema_id, inputs]
    return ProducerValueSignature(
        contract,
        sha256(canonical_json_bytes(projection)).hexdigest(),
    )


def _source_inputs(staged: StagedDeclaredContext, fact_type: str) -> dict[str, list[str]]:
    source = staged.by_fact_type.get(fact_type)
    if source is None:
        return {"calendar_entity_ids": [], "keywords": []}
    classifier = staged.classifiers[fact_type]
    normalized = classifier._normalized_keywords[source.category]
    return {
        "calendar_entity_ids": list(source.calendar_entity_ids),
        "keywords": sorted(set(normalized), key=lambda value: value.encode("utf-16-be")),
    }


def core_household_producer_records(
    staged: StagedDeclaredContext,
    person_plan: PersonProducerPlan,
    fusions: FusionCandidate | None = None,
) -> tuple[CoreHouseholdProducerRecord, ...]:
    """Extract exact core signatures without runtime data or presentation metadata.

    A generated household FusionRule uses the ordinary Fusion signature instead.
    This projection is constructed once at staging, before the evaluation cycle.
    """
    house = Location("casa")
    contracts = declared_context_value_contracts()
    guest_inputs = _source_inputs(staged, _GUEST_TYPE)
    guest_inputs["guest_room_ids"] = list(staged.defaults.guest_room_ids)
    records = [
        _record(
            "layer2.household.guest_stay",
            (_GUEST_TYPE, house),
            _signature(
                "layer2.household.guest_stay",
                _GUEST_VERSION,
                contracts[(_GUEST_TYPE, house)],
                guest_inputs,
            ),
        ),
        _record(
            "layer2.household.planned_absence",
            (_ABSENCE_TYPE, house),
            _signature(
                "layer2.household.planned_absence",
                _ABSENCE_VERSION,
                contracts[(_ABSENCE_TYPE, house)],
                _source_inputs(staged, _ABSENCE_TYPE),
            ),
        ),
    ]
    if person_plan.initial_unavailable_claim is not None:
        records.append(
            _record(
                "layer2.presence_household.untracked",
                ("presence.household", house),
                _signature(
                    "layer2.presence_household.untracked",
                    _UNTRACKED_PRESENCE_VERSION,
                    FactValueContract("boolean"),
                    {"tracked_ha_person_ids": []},
                ),
            )
        )
    if fusions is not None and fusions.initial_casa_unavailable_claim is not None:
        records.append(
            _record(
                "layer2.casa_occupancy.no_input",
                ("occupancy.physical", house),
                _signature(
                    "layer2.casa_occupancy.no_input",
                    "1",
                    FactValueContract("boolean"),
                    {"diagnostics": list(fusions.casa_diagnostics)},
                ),
            )
        )
    return tuple(records)


def core_household_producer_signatures(
    staged: StagedDeclaredContext,
    person_plan: PersonProducerPlan,
) -> Mapping[tuple[str, Location], ProducerValueSignature]:
    """Index the core records by their exact claim for consumer comparisons."""
    return MappingProxyType(
        {
            record.claim: record.signature
            for record in core_household_producer_records(staged, person_plan)
        }
    )
