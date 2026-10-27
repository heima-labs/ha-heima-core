"""Prepare exact Layer-4 state ports inside a composed claim generation."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from ..contracts.fact_sources import FactSourceFingerprint
from ..contracts.fact_types import FactEmissionKind, FactTypeClaim
from ..contracts.generations import ComposedGenerationManifest
from .producer_staging import (
    CORE_FACT_TYPE_CLAIMS,
    ComposedFactProducers,
    StaticStateClaim,
    compose_fact_producers,
)
from .registry_candidate import RegistryCandidate
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .semantic_transition_event_declarations import casa_transition_event_declarations
from .state_producers import (
    FixedStateProducerRegistration,
    PreparedStateProducerGeneration,
    prepare_state_producer_generation,
)


@dataclass(frozen=True, slots=True)
class StagedSemanticStateGeneration:
    """Claim inventory and Layer-4 ports for later full-generation assembly."""

    composition: ComposedFactProducers
    semantic_claims: tuple[StaticStateClaim, ...]
    producers: PreparedStateProducerGeneration


def _digest(value: object) -> None:
    if (
        type(value) is not str
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise ValueError("Resolver execution fingerprint needs lowercase SHA-256 hex")


def stage_semantic_state_generation(
    layer2: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    manifest: ComposedGenerationManifest,
    *,
    semantic_generation_fingerprint: str,
    resolver_execution_fingerprints: Mapping[str, str],
) -> StagedSemanticStateGeneration:
    """Compose exact claims and prepare fenced ports without installing them.

    The trusted semantic definition owner supplies its generation and per-resolver
    fingerprints. This pass checks their identities and manifest binding; it does
    not calculate fingerprints, perform a durable commit, or activate pointers.
    The returned producer snapshot has only Layer-4 registrations. A later owner
    must assemble Layer-2 and Layer-4 registrations before a composed swap.
    """
    if type(layer2) is not RegistryCandidate or type(semantic) is not StagedSemanticStaticCandidate:
        raise TypeError("Semantic generation needs staged Layer-2 and Layer-4 candidates")
    if type(manifest) is not ComposedGenerationManifest:
        raise TypeError("Semantic generation needs a composed manifest")
    ComposedGenerationManifest.__post_init__(manifest)
    if manifest.layers[0].generation_id != layer2.generation_id:
        raise ValueError("Layer-2 generation id differs from candidate")
    if manifest.layers[0].definition_fingerprint != layer2.definition_fingerprint:
        raise ValueError("Layer-2 fingerprint differs from candidate")
    if manifest.layers[2].definition_fingerprint != semantic_generation_fingerprint:
        raise ValueError("Layer-4 fingerprint differs from candidate")
    _digest(semantic_generation_fingerprint)
    if not isinstance(resolver_execution_fingerprints, Mapping):
        raise TypeError("Resolver fingerprints need a mapping")

    nodes = semantic.dag.ordered_nodes
    resolver_ids = {node.resolver_id for node in nodes}
    if resolver_execution_fingerprints.keys() != resolver_ids:
        raise ValueError("Exact resolver fingerprints differ from semantic claims")
    for fingerprint in resolver_execution_fingerprints.values():
        _digest(fingerprint)
    claims = tuple(node.output for node in nodes)
    if (
        claims != semantic.state_claims
        or {(claim.fact_type, claim.where) for claim in claims} != semantic.value_contracts.keys()
    ):
        raise ValueError("Semantic claim, DAG and value-contract inventories differ")

    events = casa_transition_event_declarations(semantic.transition_adapters)
    owner = "layer4.semantic_resolver"
    if any(claim.owner_id != owner for claim in claims) or any(
        event.owner_id != owner for event in events
    ):
        raise ValueError("Semantic claims need the semantic resolver owner")
    semantic_types = tuple(
        FactTypeClaim(fact_type, owner, cast(FactEmissionKind, kind))
        for kind, fact_types in (
            ("state", {claim.fact_type for claim in claims}),
            ("event", {event.fact_type for event in events}),
        )
        for fact_type in sorted(fact_types)
    )
    composition = compose_fact_producers(
        type_claims=tuple(
            claim for claim in layer2.producers.type_claims if claim not in CORE_FACT_TYPE_CLAIMS
        )
        + semantic_types,
        state_claims=layer2.producers.state_claims + claims,
        event_declarations=layer2.producers.event_claims + events,
        room_ids=layer2.rooms.room_ids,
        zone_ids=layer2.zones.zone_ids,
    )
    registrations = tuple(
        FixedStateProducerRegistration(
            node.output,
            FactSourceFingerprint(
                "semantic_resolver",
                node.resolver_id,
                None,
                "heima",
                resolver_execution_fingerprints[node.resolver_id],
                None,
            ),
        )
        for node in nodes
    )
    producers = prepare_state_producer_generation(manifest, composition, registrations)
    return StagedSemanticStateGeneration(composition, claims, producers)
