"""Canonical audit projection of a validated Layer-2 registry candidate."""

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from hashlib import sha256
from typing import TYPE_CHECKING

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import PreparedPayload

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
            return {"$type": "PreparedPayload", "value": _project(value.value, ancestors)}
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


def canonical_registry_definition(
    definitions: "RegistryDefinitions", candidate: "RegistryCandidate"
) -> tuple[bytes, str]:
    """Include all declared fields and resolved core execution versions."""
    from .registry_candidate import RegistryCandidate, RegistryDefinitions

    if type(definitions) is not RegistryDefinitions or type(candidate) is not RegistryCandidate:
        raise TypeError("Registry fingerprint needs validated definitions and candidate")
    projection = {
        "definitions": _project(definitions, set()),
        "resolved_execution": {
            "persons": candidate.persons.semantic_fingerprints,
            "sensors": candidate.sensors.semantic_fingerprints,
            "fusions": candidate.fusions.semantic_fingerprints,
            "actuators": candidate.actuators.semantic_fingerprints,
        },
    }
    encoded = canonical_json_bytes(projection)
    return encoded, sha256(encoded).hexdigest()
