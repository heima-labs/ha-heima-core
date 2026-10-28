"""Shared declaration checks for named Layer-3 features."""

from ..contracts.canonical_json import canonical_json_bytes


def validate_feature_metadata(
    name: str,
    required: bool,
    missing_representation_id: str | None,
    *,
    missing_representation_ids: frozenset[str],
) -> None:
    if type(name) is not str or not name:
        raise ValueError("Feature name must be nonempty text")
    canonical_json_bytes(name)
    for representation_id in missing_representation_ids:
        if type(representation_id) is not str or not representation_id:
            raise ValueError("Registered missing representation id must be nonempty text")
        canonical_json_bytes(representation_id)
    if required:
        if missing_representation_id is not None:
            raise ValueError("A required feature cannot have a missing representation")
    elif missing_representation_id is None:
        raise ValueError("An optional feature needs a missing representation")
    elif (
        type(missing_representation_id) is not str
        or missing_representation_id not in missing_representation_ids
    ):
        raise ValueError("Optional feature needs a registered missing representation")
