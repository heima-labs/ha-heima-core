"""Layer-8 fingerprint of one complete current object definition."""

from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from .registry_definition_fingerprint import project_registry_definition


def object_definition_fingerprint(kind: str, definition: object) -> str:
    """Use the same definition image for object queries and successor fences."""
    value = (
        definition
        if kind in ("reaction", "guard_profile")
        else project_registry_definition(definition)
    )
    return sha256(canonical_json_bytes(value)).hexdigest()
