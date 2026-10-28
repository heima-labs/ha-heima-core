"""Rebuild a stored semantic candidate through the current Layer-4 stager."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from ..contracts.location import Location, ScopeKind
from ..runtime.registry_candidate import RegistryCandidate
from ..runtime.semantic_casa_definition_staging import (
    InputOrigin,
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from ..runtime.semantic_signal_route_staging import RegisteredIndirectRoute
from ..runtime.semantic_static_candidate import (
    StagedSemanticStaticCandidate,
    stage_semantic_static_candidate,
)
from .read_composed_generation import StoredLayerDefinition, _fields, _verify_layer4_archive

_LOCATION_FIELDS = frozenset({"scope", "room_id", "zone_id", "room_ids"})
_DEFINITION_FIELDS = frozenset(
    {
        "resolver_id",
        "resolver_kind_id",
        "scope",
        "claim_parameters",
        "input_bindings",
        "parameters",
        "enabled",
    }
)
_BINDING_FIELDS = frozenset({"slot_id", "origin", "fact_type", "where", "previous_cycle"})


def _location(raw: object) -> Location:
    data = _fields(raw, _LOCATION_FIELDS)
    room_ids = data["room_ids"]
    if room_ids is not None:
        if type(room_ids) is not list or any(type(item) is not str for item in room_ids):
            raise ValueError("Layer-4 archive has invalid room ids")
        if len(room_ids) != len(set(room_ids)):
            raise ValueError("Layer-4 archive has duplicate room ids")
    result = Location(
        cast(ScopeKind, data["scope"]),
        cast(str | None, data["room_id"]),
        cast(str | None, data["zone_id"]),
        None if room_ids is None else frozenset(room_ids),
    )
    if room_ids is not None and room_ids != sorted(room_ids):
        raise ValueError("Layer-4 archive has noncanonical room ids")
    return result


def _pairs(raw: object) -> tuple[tuple[str, str], ...]:
    if type(raw) is not list:
        raise ValueError("Layer-4 archive claim parameters must be an array")
    pairs: list[tuple[str, str]] = []
    for pair in raw:
        if (
            type(pair) is not list
            or len(pair) != 2
            or any(type(value) is not str for value in pair)
        ):
            raise ValueError("Layer-4 archive has invalid claim parameters")
        pairs.append((pair[0], pair[1]))
    return tuple(pairs)


def _definition(raw: object) -> SemanticResolverDefinition:
    data = _fields(raw, _DEFINITION_FIELDS)
    bindings = data["input_bindings"]
    parameters = data["parameters"]
    if type(bindings) is not list or type(parameters) is not list:
        raise ValueError("Layer-4 archive has invalid definition arrays")
    typed_bindings: list[SemanticInputBinding] = []
    for raw_binding in bindings:
        binding = _fields(raw_binding, _BINDING_FIELDS)
        typed_bindings.append(
            SemanticInputBinding(
                cast(str, binding["slot_id"]),
                cast(InputOrigin, binding["origin"]),
                cast(str, binding["fact_type"]),
                _location(binding["where"]),
                cast(bool, binding["previous_cycle"]),
            )
        )
    return SemanticResolverDefinition(
        cast(str, data["resolver_id"]),
        cast(str, data["resolver_kind_id"]),
        _location(data["scope"]),
        _pairs(data["claim_parameters"]),
        tuple(typed_bindings),
        tuple(parameters),
        cast(bool, data["enabled"]),
    )


@dataclass(frozen=True, slots=True)
class RestagedLayer4Archive:
    candidate: StagedSemanticStaticCandidate
    changed_resolver_ids: tuple[str, ...]


def restage_layer4_archive(
    stored: StoredLayerDefinition,
    layer2: RegistryCandidate,
    *,
    core_versions: Mapping[str, int],
    indirect_contracts: tuple[RegisteredIndirectRoute, ...],
) -> RestagedLayer4Archive:
    """Validate archived definitions against current core and staged lower inputs.

    A changed fingerprint identifies code/contract impact for the composed
    bootstrap owner; this function neither invalidates consumers nor activates.
    """
    if type(stored) is not StoredLayerDefinition or stored.ref.layer != "layer4":
        raise TypeError("Layer-4 restage needs a stored Layer-4 definition")
    _verify_layer4_archive(stored.definition_bytes, stored.ref)
    envelope = json.loads(stored.definition_bytes)
    archived = envelope["resolved_definitions"]
    definitions: list[SemanticResolverDefinition] = []
    old_fingerprints: dict[str, str] = {}
    for raw in archived:
        item = _fields(
            raw,
            frozenset(
                {
                    "definition",
                    "implementation_version",
                    "zone_members",
                    "execution_fingerprint",
                    "definition_fingerprint",
                }
            ),
        )
        version = item["implementation_version"]
        execution_fingerprint = item["execution_fingerprint"]
        definition_fingerprint = item["definition_fingerprint"]
        if type(version) is not int or version < 1 or item["zone_members"] is not None:
            raise ValueError("Layer-4 archive has unsupported resolved metadata")
        if any(
            type(value) is not str
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
            for value in (execution_fingerprint, definition_fingerprint)
        ):
            raise ValueError("Layer-4 archive has invalid resolved fingerprints")
        definition = _definition(item["definition"])
        if definition.resolver_id in old_fingerprints:
            raise ValueError("Layer-4 archive has duplicate resolver ids")
        definitions.append(definition)
        old_fingerprints[definition.resolver_id] = cast(str, definition_fingerprint)
    if [item.resolver_id for item in definitions] != sorted(old_fingerprints):
        raise ValueError("Layer-4 archive resolver order is not canonical")
    candidate = stage_semantic_static_candidate(
        layer2,
        tuple(definitions),
        core_versions=core_versions,
        indirect_contracts=indirect_contracts,
    )
    changed = tuple(
        item.definition.resolver_id
        for item in candidate.resolved_definitions
        if item.definition_fingerprint != old_fingerprints[item.definition.resolver_id]
    )
    return RestagedLayer4Archive(candidate, changed)
