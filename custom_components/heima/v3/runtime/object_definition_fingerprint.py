"""Layer-8 fingerprint of one complete current object definition."""

from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from .layer2_definition_json import encode_layer2_definition
from .layer5_definition_json import encode_layer5_definition


def object_definition_fingerprint(kind: str, definition: object) -> str:
    """Use the same definition image for object queries and successor fences."""
    value = (
        encode_layer5_definition(kind, cast(dict[str, object], definition))
        if kind in ("reaction", "guard_profile")
        else encode_layer2_definition(kind, definition)
    )
    return sha256(canonical_json_bytes(value)).hexdigest()
