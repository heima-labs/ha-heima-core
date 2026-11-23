"""Typed restart decode for Layer-2 Fusion declarations."""

from dataclasses import dataclass
from typing import cast

from ..contracts.location import Location, ScopeKind
from ..contracts.timing import Window
from ..runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    FusionStrategy,
    PrecedenceStrategy,
    Stability,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)
from ..runtime.registry_candidate import RegistryDefinitions
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedFusions:
    rules: tuple[FusionRule, ...]


def _record(value: object, kind: type[object], names: set[str]) -> dict[str, object]:
    if type(value) is not dict or value.keys() != {"$type", "$fields"}:
        raise ValueError("Fusion archive item needs a tagged record")
    if value["$type"] != f"{kind.__module__}.{kind.__qualname__}":
        raise ValueError("Fusion archive item has an unknown type")
    fields = value["$fields"]
    if type(fields) is not dict or fields.keys() != names:
        raise ValueError("Fusion archive item has an unknown field set")
    return cast(dict[str, object], fields)


def _location(value: object) -> Location:
    row = _record(value, Location, {"scope", "room_id", "zone_id", "room_ids"})
    raw_ids = row["room_ids"]
    room_ids: frozenset[str] | None = None
    if raw_ids is not None:
        if (
            type(raw_ids) is not dict
            or raw_ids.keys() != {"$set"}
            or type(raw_ids["$set"]) is not list
        ):
            raise ValueError("Fusion Location needs a tagged room set")
        ids = raw_ids["$set"]
        if any(type(item) is not str for item in ids) or ids != sorted(set(ids)):
            raise ValueError("Fusion Location needs canonical unique room ids")
        room_ids = frozenset(cast(list[str], ids))
    return Location(
        cast(ScopeKind, row["scope"]),
        cast(str | None, row["room_id"]),
        cast(str | None, row["zone_id"]),
        room_ids,
    )


def _window(value: object) -> Window | None:
    if value is None:
        return None
    row = _record(value, Window, {"seconds"})
    return Window(cast(float, row["seconds"]))


def _ref(value: object) -> FactRef:
    row = _record(value, FactRef, {"fact_type", "where", "previous_cycle"})
    if type(row["previous_cycle"]) is not bool:
        raise ValueError("Fusion temporal input flag must be boolean")
    return FactRef(cast(str, row["fact_type"]), _location(row["where"]), row["previous_cycle"])


def _formula_configuration(value: object, depth: int = 1) -> object:
    """Invert the canonical tagged map projection of a frozen Formula config."""
    if value is None or type(value) in (str, int, float, bool):
        return value
    if depth > 8:
        raise ValueError("Formula archive configuration exceeds nesting depth eight")
    if type(value) is list:
        return [_formula_configuration(item, depth + 1) for item in value]
    if type(value) is not dict or value.keys() != {"$map"} or type(value["$map"]) is not list:
        raise ValueError("Formula archive configuration needs tagged maps")
    result: dict[str, object] = {}
    for pair in value["$map"]:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not str:
            raise ValueError("Formula archive configuration needs text-key pairs")
        key = pair[0]
        if key in result:
            raise ValueError("Formula archive configuration has duplicate keys")
        result[key] = _formula_configuration(pair[1], depth + 1)
    return result


def _strategy(value: object) -> FusionStrategy:
    if type(value) is not dict:
        raise ValueError("Fusion archive needs a strategy")
    kind = value.get("$type")
    if kind == f"{DirectStrategy.__module__}.{DirectStrategy.__qualname__}":
        _record(value, DirectStrategy, set())
        return DirectStrategy()
    if kind == f"{FormulaStrategy.__module__}.{FormulaStrategy.__qualname__}":
        row = _record(value, FormulaStrategy, {"formula_id", "configuration"})
        return FormulaStrategy(
            cast(str, row["formula_id"]),
            cast(dict[str, object] | None, _formula_configuration(row["configuration"])),
        )
    if kind == f"{PrecedenceStrategy.__module__}.{PrecedenceStrategy.__qualname__}":
        _record(value, PrecedenceStrategy, set())
        return PrecedenceStrategy()
    if kind == f"{UnanimityStrategy.__module__}.{UnanimityStrategy.__qualname__}":
        row = _record(value, UnanimityStrategy, {"min_available"})
        return UnanimityStrategy(cast(int, row["min_available"]))
    if kind == f"{WeightedQuorumStrategy.__module__}.{WeightedQuorumStrategy.__qualname__}":
        row = _record(
            value, WeightedQuorumStrategy, {"weights", "threshold", "min_available_weight"}
        )
        raw = row["weights"]
        if type(raw) is not dict or raw.keys() != {"$map"} or type(raw["$map"]) is not list:
            raise ValueError("Fusion archive weights need tagged pairs")
        weights: dict[FactRef, float] = {}
        for pair in raw["$map"]:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError("Fusion archive weights need pairs")
            ref = _ref(pair[0])
            if ref in weights:
                raise ValueError("Fusion archive has duplicate weight refs")
            weights[ref] = cast(float, pair[1])
        return WeightedQuorumStrategy(
            weights, cast(float, row["threshold"]), cast(float, row["min_available_weight"])
        )
    raise ValueError("Fusion archive has an unsupported strategy")


def _stability(value: object) -> Window | Stability | None:
    if value is None:
        return None
    if type(value) is dict and value.get("$type") == f"{Window.__module__}.{Window.__qualname__}":
        return _window(value)
    row = _record(value, Stability, {"to_true", "to_false", "unavailable_grace"})
    return Stability(
        _window(row["to_true"]), _window(row["to_false"]), _window(row["unavailable_grace"])
    )


def _rule(value: object) -> FusionRule:
    row = _record(
        value, FusionRule, {"fusion_id", "inputs", "strategy", "produces", "where", "stability"}
    )
    raw_inputs = row["inputs"]
    if type(raw_inputs) is not list:
        raise ValueError("Fusion archive inputs need an array")
    return FusionRule(
        cast(str, row["fusion_id"]),
        tuple(_ref(item) for item in raw_inputs),
        _strategy(row["strategy"]),
        cast(str, row["produces"]),
        _location(row["where"]),
        _stability(row["stability"]),
    )


def decode_layer2_fusions(
    archive: Layer2DefinitionArchive,
) -> DecodedFusions:
    """Rebuild Fusion rules; fresh candidate staging checks bindings and DAG."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Fusion restart decode needs a Layer-2 archive")
    root = _decode(archive.definitions_bytes)
    if type(root) is not dict or root.keys() != {"$type", "$fields"}:
        raise ValueError("Fusion archive has an unknown definition wrapper")
    if root["$type"] != f"{RegistryDefinitions.__module__}.{RegistryDefinitions.__qualname__}":
        raise ValueError("Fusion archive has an unknown definition type")
    inventories = root["$fields"]
    if type(inventories) is not dict or type(inventories.get("fusions")) is not list:
        raise ValueError("Fusion archive has an invalid inventory")
    return DecodedFusions(tuple(_rule(item) for item in inventories["fusions"]))


def decode_layer2_nonformula_fusions(archive: Layer2DefinitionArchive) -> DecodedFusions:
    """Compatibility entry point for archives containing only non-Formula rules."""
    decoded = decode_layer2_fusions(archive)
    if any(type(rule.strategy) is FormulaStrategy for rule in decoded.rules):
        raise ValueError("Non-Formula archive decoder cannot accept a Formula strategy")
    return decoded


def decode_layer2_generated_stability(
    archive: Layer2DefinitionArchive,
) -> dict[str, Stability]:
    """Read only retained generated-rule edits from a validated archive."""
    root = cast(dict[str, object], _decode(archive.definitions_bytes))
    fields = cast(dict[str, object], root["$fields"])
    if "generated_stability" not in fields:
        return {}
    pairs = cast(dict[str, object], fields["generated_stability"])["$map"]
    if type(pairs) is not list:
        raise ValueError("Generated stability archive needs pairs")
    result: dict[str, Stability] = {}
    for pair in pairs:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not str:
            raise ValueError("Generated stability archive needs text-key pairs")
        key = pair[0]
        stability = _stability(pair[1])
        if not key or key in result or type(stability) is not Stability:
            raise ValueError("Generated stability archive has an invalid entry")
        result[key] = stability
    return result
