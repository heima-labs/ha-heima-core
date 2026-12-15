"""Classify active direct Reaction bindings against a staged composition."""

import json
from collections.abc import Mapping, Set
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import StagedLayerRecord, stage_layer_record
from .composed_impact import ComposedImpactEntry, ImpactClassification
from .fact_consumer_impact import ProducerValueSignature
from .layer2_impacted_sources import impacted_layer2_fact_sources
from .layer5_invalidations import layer5_invalidations
from .light_state_translation import ROOM_VACANCY_RETURN_DELAY
from .reaction_guard_capabilities import (
    ambient_dark_key,
    quiet_hours_key,
    validate_ambient_dark_binding,
    validate_opening_security_binding,
    validate_quiet_hours_binding,
    validate_weather_binding,
    weather_key,
)
from .registry_candidate import RegistryCandidate
from .registry_producer_signatures import registry_producer_signatures
from .routine_decision import load_routine_plans
from .routine_reaction_staging import validate_routine_channel_member
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .staging_error import StagingFailure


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


def _ambient_dark_impact(
    binding: dict[str, object],
    subject: dict[str, object],
    active: RegistryCandidate,
    candidate: RegistryCandidate,
) -> ImpactClassification | None:
    """Restage the binding on the candidate; a changed producer is semantic only."""
    where = Location("room", room_id=cast(str, subject["room_id"]))
    try:
        validate_ambient_dark_binding(binding, "/bindings/0", where, candidate)
    except StagingFailure:
        return "breaking"
    key = ambient_dark_key(binding)
    claim = (key.fact_type, key.where)
    old = registry_producer_signatures(active)[claim]
    new = registry_producer_signatures(candidate)[claim]
    if new.value_contract != old.value_contract:
        return "breaking"
    if new.execution_fingerprint != old.execution_fingerprint:
        return "semantic_only"
    if claim in impacted_layer2_fact_sources(active, candidate):
        return "semantic_only"
    return None


def _quiet_hours_impact(
    binding: dict[str, object], active: RegistryCandidate, candidate: RegistryCandidate
) -> ImpactClassification | None:
    try:
        validate_quiet_hours_binding(binding, "/bindings/0", candidate)
    except StagingFailure:
        return "breaking"
    key = quiet_hours_key(binding)
    claim = (key.fact_type, key.where)
    old = registry_producer_signatures(active)[claim]
    new = registry_producer_signatures(candidate)[claim]
    if new.value_contract != old.value_contract:
        return "breaking"
    if new.execution_fingerprint != old.execution_fingerprint:
        return "semantic_only"
    if claim in impacted_layer2_fact_sources(active, candidate):
        return "semantic_only"
    return None


def _optional_axis_impact(
    key: tuple[str, Location],
    old_producers: Mapping[tuple[str, Location], ProducerValueSignature],
    new_producers: Mapping[tuple[str, Location], ProducerValueSignature],
    impacted_sources: Set[tuple[str, Location]],
) -> ImpactClassification | None:
    old = old_producers[key]
    new = new_producers.get(key)
    if new is None:
        return "breaking"
    if new.value_contract != old.value_contract:
        return "breaking"
    if new.execution_fingerprint != old.execution_fingerprint:
        return "semantic_only"
    if key in impacted_sources:
        return "semantic_only"
    return None


def _weather_impact(
    binding: dict[str, object],
    capability_id: str,
    active: RegistryCandidate,
    candidate: RegistryCandidate,
) -> ImpactClassification | None:
    try:
        validate_weather_binding(binding, "/bindings/0", capability_id, candidate)
    except StagingFailure:
        return "breaking"
    key = weather_key(binding)
    claim = (key.fact_type, key.where)
    old = registry_producer_signatures(active)[claim]
    new = registry_producer_signatures(candidate)[claim]
    if new.value_contract != old.value_contract:
        return "breaking"
    if (
        new.execution_fingerprint != old.execution_fingerprint
        or claim in impacted_layer2_fact_sources(active, candidate)
    ):
        return "semantic_only"
    return None


def _opening_security_impact(
    binding: dict[str, object],
    active_registry: RegistryCandidate,
    candidate_registry: RegistryCandidate,
    old_claims: dict[tuple[str, Location], ProducerValueSignature],
    new_claims: dict[tuple[str, Location], ProducerValueSignature],
    claim_owners: dict[tuple[str, Location], str],
    impacted_layer4_ids: frozenset[str],
) -> ImpactClassification | None:
    try:
        validate_opening_security_binding(binding, "/bindings/0", candidate_registry)
    except StagingFailure:
        return "breaking"
    occupancy_key = ("occupancy", Location("casa"))
    old_occupancy = old_claims.get(occupancy_key)
    new_occupancy = new_claims.get(occupancy_key)
    if (
        old_occupancy is None
        or new_occupancy is None
        or new_occupancy.value_contract != old_occupancy.value_contract
    ):
        return "breaking"
    result: ImpactClassification | None = None
    if (
        new_occupancy.execution_fingerprint != old_occupancy.execution_fingerprint
        or claim_owners[occupancy_key] in impacted_layer4_ids
    ):
        result = "semantic_only"
    if binding["alarm_mode"] is None:
        return result
    alarm_key = ("security.alarm_mode", Location("casa"))
    old_alarm = registry_producer_signatures(active_registry).get(alarm_key)
    new_alarm = registry_producer_signatures(candidate_registry).get(alarm_key)
    if (
        old_alarm is None
        or new_alarm is None
        or old_alarm.value_contract != new_alarm.value_contract
    ):
        return "breaking"
    if (
        new_alarm.execution_fingerprint != old_alarm.execution_fingerprint
        or alarm_key in impacted_layer2_fact_sources(active_registry, candidate_registry)
    ):
        return "semantic_only"
    return result


def compare_reaction_consumer_impacts(
    active_layer5: StoredLayerDefinition | StagedLayerRecord,
    active_registry: RegistryCandidate,
    active_semantic: StagedSemanticStaticCandidate,
    candidate_registry: RegistryCandidate,
    candidate_semantic: StagedSemanticStaticCandidate,
    *,
    directly_edited_ids: frozenset[str],
    impacted_layer4_ids: frozenset[str],
    invalidated_ids: frozenset[str] = frozenset(),
    replaced_guard_profiles: dict[str, dict[str, object]] | None = None,
) -> tuple[ComposedImpactEntry, ...]:
    """Index the exact trigger, guard and channel uses of active Reactions."""
    old_claims = _semantic_signatures(active_semantic)
    new_claims = _semantic_signatures(candidate_semantic)
    claim_owners = {
        (node.output.fact_type, node.output.where): node.resolver_id
        for node in active_semantic.dag.ordered_nodes
    }
    archive = json.loads(active_layer5.definition_bytes)
    invalidated = layer5_invalidations(invalidated_ids)
    definitions = archive["definitions"]
    entries: list[ComposedImpactEntry] = []
    guard_profiles: dict[str, ImpactClassification | None] = {}
    for profile in archive.get("guard_profiles", ()):
        if profile["guard_profile_id"] in invalidated.guard_profiles:
            continue
        bindings = {item["capability_id"]: item for item in profile["definition"]["bindings"]}
        classification: ImpactClassification | None = None
        if "occupancy" in bindings:
            binding = bindings["occupancy"]
            where = binding["where"]
            guard_key = (
                binding["fact_type"],
                Location(where["scope"], room_id=where["room_id"]),
            )
            old = old_claims.get(guard_key)
            new = new_claims.get(guard_key)
            if old is None:
                raise ValueError("Active guard profile has no occupancy claim")
            if new is None or new.value_contract != old.value_contract:
                classification = "breaking"
            elif (
                new.execution_fingerprint != old.execution_fingerprint
                or claim_owners[guard_key] in impacted_layer4_ids
            ):
                classification = "semantic_only"
        opening = (
            _opening_security_impact(
                bindings["opening_security"],
                active_registry,
                candidate_registry,
                old_claims,
                new_claims,
                claim_owners,
                impacted_layer4_ids,
            )
            if "opening_security" in bindings
            else None
        )
        dark = (
            _ambient_dark_impact(
                bindings["ambient_dark"],
                profile["definition"]["subject"],
                active_registry,
                candidate_registry,
            )
            if "ambient_dark" in bindings
            else None
        )
        quiet = (
            _quiet_hours_impact(bindings["quiet_hours.v1"], active_registry, candidate_registry)
            if "quiet_hours.v1" in bindings
            else None
        )
        weather = {
            capability_id: _weather_impact(
                bindings[capability_id],
                capability_id,
                active_registry,
                candidate_registry,
            )
            for capability_id in ("precipitation", "wind")
            if capability_id in bindings
        }
        changes = tuple(
            item
            for item in (classification, opening, dark, quiet, *weather.values())
            if item is not None
        )
        if changes:
            cause = (
                "opening_security"
                if opening is not None
                else "occupancy"
                if classification is not None
                else "ambient_dark"
                if dark is not None
                else "quiet_hours.v1"
                if quiet is not None
                else next(
                    capability_id for capability_id, result in weather.items() if result is not None
                )
            )
            entries.append(
                ComposedImpactEntry(
                    "layer5",
                    "guard_profile:" + profile["guard_profile_id"],
                    "breaking" if "breaking" in changes else "semantic_only",
                    cause + " guard",
                )
            )
        guard_changes = tuple(
            item for item in (opening, dark, quiet, *weather.values()) if item is not None
        )
        guard_profiles[profile["guard_profile_id"]] = (
            "breaking"
            if "breaking" in guard_changes
            else "semantic_only"
            if guard_changes
            else None
        )
    plans = load_routine_plans(stage_layer_record(active_layer5.ref, archive))
    old_producers = registry_producer_signatures(active_registry)
    new_producers = registry_producer_signatures(candidate_registry)
    impacted_sources = impacted_layer2_fact_sources(active_registry, candidate_registry)
    for plan, item in zip(plans, sorted(definitions, key=lambda row: row["reaction_id"])):
        reaction_id = plan.reaction_id
        if reaction_id in directly_edited_ids or reaction_id in invalidated.reactions:
            continue
        profile_id = item["configuration"]["guard_profile_id"]
        replacement = (replaced_guard_profiles or {}).get(profile_id)
        if (
            replacement is not None
            and sha256(canonical_json_bytes(replacement)).hexdigest()
            != item["guard_profile_definition_fingerprint"]
        ):
            entries.append(ComposedImpactEntry("layer5", reaction_id, "breaking", "guard profile"))
            continue
        keys = [(plan.trigger_key.fact_type, plan.trigger_key.where)]
        if plan.guard_key is not None:
            keys.append((plan.guard_key.fact_type, plan.guard_key.where))
        breaking: set[str] = set()
        semantic: set[str] = set()
        for axis in plan.optional_direct_axes:
            key = (axis.key.fact_type, axis.key.where)
            axis_impact = _optional_axis_impact(key, old_producers, new_producers, impacted_sources)
            if axis_impact == "breaking":
                breaking.add(axis.slot_id)
            elif axis_impact == "semantic_only":
                semantic.add(axis.slot_id)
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
        dark = guard_profiles.get(item["configuration"]["guard_profile_id"])
        if dark == "breaking":
            breaking.add("guard")
        elif dark == "semantic_only":
            semantic.add("guard")
        for index, plan_member in enumerate(plan.members):
            member = item["compiled_bundle"][index]["member"]
            actuator_id = plan_member.actuator_id
            channel_id = plan_member.controlled_channel
            cause = f"channel:{actuator_id}:{channel_id}"
            try:
                validate_routine_channel_member(
                    member,
                    candidate_registry,
                    plan.subject,
                    member_path=f"/bundle/{index}",
                    timing_path_id=(
                        ROOM_VACANCY_RETURN_DELAY if plan.delay_window is not None else None
                    ),
                    maximum_delay_seconds=(
                        plan.delay_window.maximum.seconds if plan.delay_window is not None else None
                    ),
                )
            except StagingFailure:
                breaking.add(cause)
            else:
                if (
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
