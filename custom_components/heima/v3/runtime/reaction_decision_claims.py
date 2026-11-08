"""Exact state identities for staged Layer-5 Reaction decisions."""

import json
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from ..storage.sqlite_composed_generation import StagedLayerRecord
from .producer_staging import StaticStateClaim


def reaction_decision_claims(
    layer5: StagedLayerRecord, invalidated_ids: frozenset[str] = frozenset()
) -> tuple[StaticStateClaim, ...]:
    archive = json.loads(layer5.definition_bytes)
    claims = []
    for definition in archive.get("definitions", ()):
        reaction_id = definition["reaction_id"]
        if reaction_id in invalidated_ids:
            continue
        subject = definition["configuration"]["subject"]
        digest = sha256(canonical_json_bytes([reaction_id])).hexdigest()
        claims.append(
            StaticStateClaim(
                "reaction.decision." + digest,
                Location(subject["scope"], room_id=subject["room_id"]),
                "layer5.reaction_decision",
            )
        )
    if len({claim.fact_type for claim in claims}) != len(claims):
        raise ValueError("Duplicate Reaction decision claim")
    return tuple(sorted(claims, key=lambda item: item.fact_type))
