"""Canonical audit projection of a validated Layer-2 registry candidate."""

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from hashlib import sha256
from typing import TYPE_CHECKING, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import PreparedPayload
from .core_household_producer_signatures import CoreHouseholdProducerRecord

if TYPE_CHECKING:
    from .registry_candidate import RegistryCandidate, RegistryDefinitions


def _project(value: object, ancestors: set[int]) -> object:
    if value is None or type(value) in (str, int, float, bool):
        return value
    identity = id(value)
    if identity in ancestors:
        raise ValueError("Registry definition contains a cyclic value")
    ancestors.add(identity)
    try:
        if type(value) is bytes:
            return {"$bytes": value.hex()}
        if isinstance(value, (tuple, list)):
            return [_project(item, ancestors) for item in value]
        if isinstance(value, frozenset):
            members = [_project(item, ancestors) for item in value]
            return {"$set": sorted(members, key=canonical_json_bytes)}
        if isinstance(value, Mapping):
            entries = [
                (_project(key, ancestors), _project(item, ancestors)) for key, item in value.items()
            ]
            return {"$map": sorted(entries, key=lambda entry: canonical_json_bytes(entry[0]))}
        if type(value) is PreparedPayload:
            return {
                "$type": "PreparedPayload",
                "value": _project(value.value, ancestors),
            }
        if is_dataclass(value) and not isinstance(value, type):
            record = {
                field.name: _project(getattr(value, field.name), ancestors)
                for field in fields(value)
                if not field.name.startswith("_")
            }
            return {
                "$type": f"{type(value).__module__}.{type(value).__qualname__}",
                "$fields": record,
            }
        raise TypeError("Registry definition has an unsupported value")
    finally:
        ancestors.remove(identity)


def project_registry_definition(value: object) -> object:
    """Return the validated registry's JSON-safe definition projection."""
    return _project(value, set())


def canonical_registry_definition(
    definitions: "RegistryDefinitions", candidate: "RegistryCandidate"
) -> tuple[bytes, str]:
    """Include all declared fields and resolved core execution versions."""
    from .registry_candidate import RegistryCandidate, RegistryDefinitions

    if type(definitions) is not RegistryDefinitions or type(candidate) is not RegistryCandidate:
        raise TypeError("Registry fingerprint needs validated definitions and candidate")
    core_producers: dict[str, str] = {}
    for record in candidate.core_household_records:
        if type(record) is not CoreHouseholdProducerRecord:
            raise TypeError("Registry core producer needs a staged record")
        producer_id = record.core_producer_id
        digest = record.signature.execution_fingerprint
        if type(producer_id) is not str:
            raise TypeError("Registry core producer id must be text")
        if not producer_id:
            raise ValueError("Registry core producer id must be nonempty text")
        canonical_json_bytes(producer_id)
        if producer_id in core_producers:
            raise ValueError("Registry core producer id is duplicated")
        if type(digest) is not str:
            raise TypeError("Registry core producer fingerprint must be text")
        if len(digest) != 64:
            raise ValueError("Registry core producer fingerprint must be SHA-256 hex")
        if any(character not in "0123456789abcdef" for character in digest):
            raise ValueError("Registry core producer fingerprint must be SHA-256 hex")
        core_producers[producer_id] = digest
    definition_projection = cast(dict[str, dict[str, object]], _project(definitions, set()))
    if not definitions.generated_stability:
        definition_projection["$fields"].pop("generated_stability")
    if not definitions.persons:
        definition_projection["$fields"].pop("person_sources")
    if definitions.actuator_defaults is None:
        definition_projection["$fields"].pop("actuator_defaults")
    projection = {
        "definitions": definition_projection,
        "resolved_execution": {
            "persons": candidate.persons.semantic_fingerprints,
            "sensors": candidate.sensors.semantic_fingerprints,
            "fusions": candidate.fusions.semantic_fingerprints,
            "actuators": candidate.actuators.semantic_fingerprints,
            "core_producers": core_producers,
        },
    }
    encoded = canonical_json_bytes(projection)
    return encoded, sha256(encoded).hexdigest()
