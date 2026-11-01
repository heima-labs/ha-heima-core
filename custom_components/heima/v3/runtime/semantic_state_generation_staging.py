"""Prepare exact Layer-4 state ports inside a composed claim generation."""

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
    semantic_registrations: tuple[FixedStateProducerRegistration, ...]
    reaction_registrations: tuple[FixedStateProducerRegistration, ...]
    producers: PreparedStateProducerGeneration


def stage_semantic_state_generation(
    layer2: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    manifest: ComposedGenerationManifest,
    decision_claims: tuple[StaticStateClaim, ...] = (),
) -> StagedSemanticStateGeneration:
    """Compose exact claims and prepare fenced ports without installing them.

    The static candidate owns the resolved kind versions and canonical
    fingerprints. This pass binds them to the manifest; it does not perform a
    durable commit or activate pointers.
    The returned producer snapshot has only Layer-4 registrations. A later owner
    must assemble Layer-2 and Layer-4 registrations before a composed swap.
    """
    ComposedGenerationManifest.__post_init__(manifest)
    if manifest.layers[0].generation_id != layer2.generation_id:
        raise ValueError("Layer-2 generation id differs from candidate")
    if manifest.layers[0].definition_fingerprint != layer2.definition_fingerprint:
        raise ValueError("Layer-2 fingerprint differs from candidate")
    if manifest.layers[2].definition_fingerprint != semantic.generation_fingerprint:
        raise ValueError("Layer-4 fingerprint differs from candidate")

    nodes = semantic.dag.ordered_nodes
    resolver_ids = {node.resolver_id for node in nodes}
    resolved = {item.definition.resolver_id: item for item in semantic.resolved_definitions}
    if not resolver_ids <= resolved.keys():
        raise ValueError("Resolved resolver fingerprints differ from semantic claims")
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
    reaction_types = tuple(
        FactTypeClaim(claim.fact_type, "layer5.reaction_decision", "state")
        for claim in decision_claims
    )
    composition = compose_fact_producers(
        type_claims=tuple(
            claim for claim in layer2.producers.type_claims if claim not in CORE_FACT_TYPE_CLAIMS
        )
        + semantic_types
        + reaction_types,
        state_claims=layer2.producers.state_claims + claims + decision_claims,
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
                resolved[node.resolver_id].execution_fingerprint,
                None,
            ),
        )
        for node in nodes
    )
    reaction_registrations = tuple(
        FixedStateProducerRegistration(
            claim,
            FactSourceFingerprint(
                "system",
                "layer5.reaction_decision",
                None,
                "heima",
                manifest.layers[3].definition_fingerprint,
                None,
            ),
        )
        for claim in decision_claims
    )
    producers = prepare_state_producer_generation(
        manifest, composition, registrations + reaction_registrations
    )
    return StagedSemanticStateGeneration(
        composition, claims, registrations, reaction_registrations, producers
    )
