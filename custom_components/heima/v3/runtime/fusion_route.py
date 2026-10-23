"""Stable source-route identity for a resolved Fusion input sequence."""

from collections.abc import Sequence
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import fact_source_fingerprint
from ..contracts.house_facts import HouseFact
from .fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)


def _route_entry(ref: FactRef, fact: HouseFact) -> dict[str, object]:
    return {
        "ref": {
            "fact_type": ref.fact_type,
            "where": ref.where,
            "previous_cycle": ref.previous_cycle,
        },
        "source": fact_source_fingerprint(fact.how.source),
    }


def fusion_route_fingerprint(rule: FusionRule, inputs: Sequence[HouseFact]) -> str:
    """Hash selected/considered source identities, excluding observation data."""
    if type(rule) is not FusionRule or len(inputs) != len(rule.inputs):
        raise ValueError("Fusion route requires the staged input sequence")
    for ref, fact in zip(rule.inputs, inputs, strict=True):
        if (
            type(fact) is not HouseFact
            or fact.fact_type != ref.fact_type
            or fact.where != ref.where
        ):
            raise ValueError("Fusion route input does not match its staged FactRef")
    strategy = rule.strategy
    selected: list[tuple[FactRef, HouseFact]]
    if type(strategy) is DirectStrategy:
        selected = [(rule.inputs[0], inputs[0])] if inputs[0].how.available else []
    elif type(strategy) is PrecedenceStrategy:
        selected = []
        for ref, fact in zip(rule.inputs, inputs, strict=True):
            if fact.how.available:
                selected.append((ref, fact))
                break
    elif type(strategy) in (UnanimityStrategy, WeightedQuorumStrategy, FormulaStrategy):
        selected = [
            (ref, fact) for ref, fact in zip(rule.inputs, inputs, strict=True) if fact.how.available
        ]
        selected.sort(key=lambda pair: canonical_json_bytes(_route_entry(*pair)["ref"]))
    else:
        raise TypeError("Unknown Fusion strategy")
    projection = [_route_entry(ref, fact) for ref, fact in selected]
    return sha256(canonical_json_bytes(projection)).hexdigest()
