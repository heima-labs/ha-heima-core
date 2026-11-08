"""Classify active direct Reaction bindings against a staged composition."""

import json
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import StagedLayerRecord
from .composed_impact import ComposedImpactEntry, ImpactClassification
from .fact_consumer_impact import ProducerValueSignature
from .registry_candidate import RegistryCandidate
from .semantic_static_candidate import StagedSemanticStaticCandidate


def _semantic_signatures(
    semantic: StagedSemanticStaticCandidate,
) -> dict[tuple[str, Location], ProducerValueSignature]:
    resolved = {item.definition.resolver_id: item for item in semantic.resolved_definitions}
    return {
        (node.output.fact_type, node.output.where): ProducerValueSignature(
            semantic.value_contracts[(node.output.fact_type, node.output.where)],
            resolved[node.resolver_id].execution_fingerprint,
        )
        for node in semantic.dag.ordered_nodes
    }


def compare_reaction_consumer_impacts(
    active_layer5: StoredLayerDefinition | StagedLayerRecord,
    active_registry: RegistryCandidate,
    active_semantic: StagedSemanticStaticCandidate,
    candidate_registry: RegistryCandidate,
    candidate_semantic: StagedSemanticStaticCandidate,
    *,
    directly_edited_ids: frozenset[str],
    impacted_layer4_ids: frozenset[str],
) -> tuple[ComposedImpactEntry, ...]:
    """Index the exact trigger, guard and channel uses of active Reactions."""
    old_claims = _semantic_signatures(active_semantic)
    new_claims = _semantic_signatures(candidate_semantic)
    claim_owners = {
        (node.output.fact_type, node.output.where): node.resolver_id
        for node in active_semantic.dag.ordered_nodes
    }
    archive = json.loads(active_layer5.definition_bytes)
    definitions = archive["definitions"]
    entries: list[ComposedImpactEntry] = []
    guard_key = ("occupancy", Location("casa"))
    for profile in archive.get("guard_profiles", ()):
        old = old_claims.get(guard_key)
        new = new_claims.get(guard_key)
        if old is None:
            raise ValueError("Active guard profile has no occupancy claim")
        classification: ImpactClassification | None = None
        if new is None or new.value_contract != old.value_contract:
            classification = "breaking"
        elif (
            new.execution_fingerprint != old.execution_fingerprint
            or claim_owners[guard_key] in impacted_layer4_ids
        ):
            classification = "semantic_only"
        if classification is not None:
            entries.append(
                ComposedImpactEntry(
                    "layer5",
                    "guard_profile:" + profile["guard_profile_id"],
                    classification,
                    "occupancy guard",
                )
            )
    for item in definitions:
        reaction_id = cast(str, item["reaction_id"])
        if reaction_id in directly_edited_ids:
            continue
        config = item["configuration"]
        trigger = config["trigger"]
        where = Location(**trigger["where"])
        keys = ((trigger["fact_type"], where), ("occupancy", Location("casa")))
        breaking: set[str] = set()
        semantic: set[str] = set()
        for index, key in enumerate(keys):
            cause = "trigger" if index == 0 else "guard"
            old = old_claims.get(key)
            new = new_claims.get(key)
            if old is None:
                raise ValueError("Active Reaction has an undeclared fact binding")
            if new is None or new.value_contract != old.value_contract:
                breaking.add(cause)
            elif (
                new.execution_fingerprint != old.execution_fingerprint
                or claim_owners[key] in impacted_layer4_ids
            ):
                semantic.add(cause)
        for member in config["bundle"]:
            actuator_id = member["actuator_id"]
            channel_id = member["controlled_channel"]
            old_actuator = active_registry.actuators.by_id[actuator_id]
            new_actuator = candidate_registry.actuators.by_id.get(actuator_id)
            old_channel = next(
                channel
                for channel in old_actuator.channels
                if channel.controlled_channel == channel_id
            )
            new_channel = (
                next(
                    (
                        channel
                        for channel in new_actuator.channels
                        if channel.controlled_channel == channel_id
                    ),
                    None,
                )
                if new_actuator is not None
                else None
            )
            cause = f"channel:{actuator_id}:{channel_id}"
            if (
                new_actuator is None
                or new_actuator.where != old_actuator.where
                or new_actuator.hold_duration is None
                or new_channel != old_channel
            ):
                breaking.add(cause)
            elif (
                active_registry.actuators.semantic_fingerprints[actuator_id]
                != candidate_registry.actuators.semantic_fingerprints[actuator_id]
            ):
                semantic.add(cause)
        if breaking or semantic:
            causes = sorted(breaking or semantic)
            entries.append(
                ComposedImpactEntry(
                    "layer5",
                    reaction_id,
                    "breaking" if breaking else "semantic_only",
                    causes[0] if len(causes) == 1 else canonical_json_bytes(causes).decode(),
                )
            )
    return tuple(entries)
