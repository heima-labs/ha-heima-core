"""Canonical identities for the supported, validated semantic definitions."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from .semantic_casa_definition_staging import SemanticResolverDefinition


def _fingerprint(payload: object) -> str:
    return sha256(canonical_json_bytes(payload)).hexdigest()


@dataclass(frozen=True, slots=True)
class ResolvedSemanticResolver:
    definition: SemanticResolverDefinition
    implementation_version: int
    zone_members: tuple[str, ...] | None
    execution_fingerprint: str
    definition_fingerprint: str


def resolve_semantic_fingerprints(
    definitions: tuple[SemanticResolverDefinition, ...],
    core_versions: Mapping[str, int],
    signal_bindings: Mapping[str, tuple[str, int]] | None = None,
) -> tuple[tuple[ResolvedSemanticResolver, ...], str]:
    """Resolve current core versions and hash validated definition inputs.

    The current static stagers support casa and room scopes. The exact routed
    signal contract, where installed, is supplied by the validated signal
    route stager. Zone scope requires its own membership-resolving stager.
    """
    if type(definitions) is not tuple or not isinstance(core_versions, Mapping):
        raise TypeError("Semantic fingerprints need definitions and a core version registry")
    if signal_bindings is None:
        signal_bindings = {}
    if not isinstance(signal_bindings, Mapping):
        raise TypeError("Semantic signal bindings need a mapping")
    resolved: list[ResolvedSemanticResolver] = []
    seen: set[str] = set()
    for definition in definitions:
        if type(definition) is not SemanticResolverDefinition:
            raise TypeError("Semantic fingerprints need validated definitions")
        SemanticResolverDefinition.__post_init__(definition)
        if definition.resolver_id in seen:
            raise ValueError("Duplicate semantic resolver id")
        seen.add(definition.resolver_id)
        version = core_versions.get(definition.resolver_kind_id)
        if type(version) is not int or version < 1:
            raise ValueError("Semantic resolver kind has no registered implementation version")
        if definition.scope.scope == "zone":
            raise ValueError("Zone semantic fingerprints need resolved staged zone members")
        binding_pairs: list[tuple[str, list[object]]] = [
            (binding.slot_id, [binding.fact_type, list(binding.where.key), binding.previous_cycle])
            for binding in sorted(definition.input_bindings, key=lambda item: item.slot_id)
        ]
        signal = signal_bindings.get(definition.resolver_id)
        if signal is not None:
            contract_id, contract_version = signal
            if (
                type(contract_id) is not str
                or not contract_id
                or type(contract_version) is not int
                or contract_version < 1
            ):
                raise ValueError("Semantic signal binding needs a versioned contract")
            binding_pairs.append(("signal", [contract_id, contract_version]))
            binding_pairs.sort(key=lambda item: item[0])
        if len({binding[0] for binding in binding_pairs}) != len(binding_pairs):
            raise ValueError("Duplicate semantic input slot id")
        bindings = [[slot_id, payload] for slot_id, payload in binding_pairs]
        execution_payload = [
            definition.resolver_kind_id,
            version,
            list(definition.scope.key),
            list(definition.claim_parameters),
            bindings,
            list(definition.parameters),
        ]
        execution = _fingerprint(execution_payload)
        full = _fingerprint([definition.resolver_id, definition.enabled, execution_payload])
        resolved.append(ResolvedSemanticResolver(definition, version, None, execution, full))
    resolved.sort(key=lambda item: item.definition.resolver_id)
    if set(signal_bindings) - seen:
        raise ValueError("Semantic signal binding has no resolver definition")
    generation = _fingerprint(
        [[item.definition.resolver_id, item.definition_fingerprint] for item in resolved]
    )
    return tuple(resolved), generation
