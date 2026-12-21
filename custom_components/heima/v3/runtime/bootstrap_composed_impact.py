"""Classify stored bootstrap consumers against the current staged producers."""

from collections.abc import Callable, Mapping
from typing import cast

from ..contracts.location import Location, ScopeKind
from ..storage.decode_layer2_fusion import decode_layer2_fusions
from ..storage.decode_layer2_sensor_inventory import (
    archived_state_source_units,
    decode_layer2_sensor_inventory,
)
from ..storage.layer2_definition_archive import Layer2DefinitionArchive
from ..storage.read_composed_generation import StoredLayerDefinition, _decode
from ..storage.sqlite_composed_generation import stage_layer_record
from .composed_impact import ComposedImpactEntry, ImpactClassification
from .core_formula_bootstrap import build_initial_core_unit_registry
from .fact_consumer_impact import ProducerValueSignature
from .light_state_translation import ROOM_VACANCY_RETURN_DELAY
from .reaction_guard_capabilities import validate_opening_security_binding, validate_weather_binding
from .registry_candidate import RegistryCandidate
from .registry_producer_signatures import registry_producer_signatures
from .routine_decision import load_routine_plans
from .routine_reaction_staging import validate_routine_channel_member
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .staging_error import StagingFailure


def _location(raw: object) -> Location:
    item = cast(dict[str, object], raw)
    return Location(
        cast(ScopeKind, item["scope"]),
        room_id=cast(str | None, item["room_id"]),
        zone_id=cast(str | None, item.get("zone_id")),
        room_ids=(
            None if item.get("room_ids") is None else frozenset(cast(list[str], item["room_ids"]))
        ),
    )


def _old_layer2_fingerprints(
    archive: Layer2DefinitionArchive, current: RegistryCandidate
) -> Mapping[tuple[str, Location], str]:
    execution = cast(dict[str, dict[str, str]], _decode(archive.resolved_execution_bytes))
    old: dict[tuple[str, Location], str] = {}
    for sensor in decode_layer2_sensor_inventory(
        archive,
        unit_registry=build_initial_core_unit_registry(),
        staged_source_units=archived_state_source_units(archive),
    ).sensors:
        old[(sensor.fact_type, sensor.where)] = execution["sensors"][sensor.sensor_id]
    declared = {rule.fusion_id: rule for rule in decode_layer2_fusions(archive).rules}
    current_rules = current.fusions.by_id
    for rule_id, fingerprint in execution["fusions"].items():
        rule = declared.get(rule_id) or current_rules.get(rule_id)
        if rule is not None:
            old[(rule.produces, rule.where)] = fingerprint
    core_claims = {
        record.core_producer_id: record.claim for record in current.core_household_records
    }
    for producer_id, fingerprint in execution["core_producers"].items():
        claim = core_claims.get(producer_id)
        if claim is not None:
            old[claim] = fingerprint
    return old


def _opening_security_bootstrap_impact(
    binding: dict[str, object],
    registry: RegistryCandidate,
    old_layer2: Mapping[tuple[str, Location], str],
    new_layer2: Mapping[tuple[str, Location], ProducerValueSignature],
    classify_semantic: Callable[[tuple[str, Location]], ImpactClassification | None],
) -> ImpactClassification | None:
    try:
        validate_opening_security_binding(binding, "/bindings/0", registry)
    except StagingFailure:
        return "breaking"
    result = classify_semantic(("occupancy", Location("casa")))
    if binding["alarm_mode"] is None or result == "breaking":
        return result
    alarm_source = ("security.alarm_mode", Location("casa"))
    alarm = new_layer2.get(alarm_source)
    if alarm is None or alarm.value_contract.kind != "categorical":
        return "breaking"
    if old_layer2.get(alarm_source) != alarm.execution_fingerprint:
        return "semantic_only"
    return result


def classify_bootstrap_impacts(
    archive: Layer2DefinitionArchive,
    old_layer4: StoredLayerDefinition,
    old_layer5: StoredLayerDefinition,
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    *,
    current_invalidated: frozenset[str],
) -> tuple[ComposedImpactEntry, ...]:
    """Use stored execution identities, including producers rejected by new code."""
    old_layer2 = _old_layer2_fingerprints(archive, registry)
    new_layer2 = registry_producer_signatures(registry)
    layer4_archive = cast(dict[str, object], _decode(old_layer4.definition_bytes))
    old_resolvers = cast(list[dict[str, object]], layer4_archive["resolved_definitions"])
    layer4_entries: list[ComposedImpactEntry] = []
    old_semantic: dict[tuple[str, Location], tuple[str, str]] = {}
    for item in old_resolvers:
        definition = cast(dict[str, object], item["definition"])
        resolver_id = cast(str, definition["resolver_id"])
        kind = cast(str, definition["resolver_kind_id"])
        if kind in ("room_occupancy", "casa_occupancy"):
            old_semantic[("occupancy", _location(definition["scope"]))] = (
                resolver_id,
                cast(str, item["execution_fingerprint"]),
            )
        causes: list[tuple[str, str]] = []
        for binding in cast(list[dict[str, object]], definition["input_bindings"]):
            if binding["origin"] != "layer2":
                continue
            source = (cast(str, binding["fact_type"]), _location(binding["where"]))
            prior = old_layer2.get(source)
            current = new_layer2.get(source)
            if current is None:
                causes.append(("breaking", "producer missing"))
            elif prior is None:
                causes.append(("semantic_only", "producer replaced"))
            elif prior != current.execution_fingerprint:
                causes.append(("semantic_only", "execution semantic changed"))
        if causes:
            classification: ImpactClassification = (
                "breaking" if any(kind == "breaking" for kind, _ in causes) else "semantic_only"
            )
            layer4_entries.append(
                ComposedImpactEntry(
                    "layer4",
                    resolver_id,
                    classification,
                    sorted(reason for _, reason in causes)[0],
                )
            )

    new_semantic = {
        (node.output.fact_type, node.output.where): (
            node.resolver_id,
            next(
                item.execution_fingerprint
                for item in semantic.resolved_definitions
                if item.definition.resolver_id == node.resolver_id
            ),
        )
        for node in semantic.dag.ordered_nodes
    }
    impacted_resolvers = {entry.consumer_id for entry in layer4_entries}
    layer5_archive = cast(dict[str, object], _decode(old_layer5.definition_bytes))
    profiles = cast(list[dict[str, object]], layer5_archive.get("guard_profiles", []))
    profile_impacts: dict[str, ImpactClassification] = {}
    entries: list[ComposedImpactEntry] = list(layer4_entries)

    def classify_semantic(source: tuple[str, Location]) -> ImpactClassification | None:
        previous = old_semantic.get(source)
        if previous is None:
            raise ValueError("Stored Reaction has no archived semantic producer")
        current = new_semantic.get(source)
        if current is None:
            return "breaking"
        if current[1] != previous[1] or previous[0] in impacted_resolvers:
            return "semantic_only"
        return None

    for profile in profiles:
        profile_id = cast(str, profile["guard_profile_id"])
        if "layer5:guard_profile:" + profile_id in current_invalidated:
            continue
        definition = cast(dict[str, object], profile["definition"])
        profile_causes: list[tuple[ImpactClassification, str]] = []
        subject = _location(definition["subject"])
        if subject.scope == "room" and subject.room_id not in registry.rooms.by_id:
            profile_causes.append(("breaking", "subject room missing"))
        for binding in cast(list[dict[str, object]], definition["bindings"]):
            if binding["capability_id"] == "occupancy":
                result = classify_semantic(
                    (cast(str, binding["fact_type"]), _location(binding["where"]))
                )
            elif binding["capability_id"] == "opening_security":
                result = _opening_security_bootstrap_impact(
                    binding, registry, old_layer2, new_layer2, classify_semantic
                )
            else:
                source = (cast(str, binding["fact_type"]), _location(binding["where"]))
                prior = old_layer2.get(source)
                current = new_layer2.get(source)
                if current is None:
                    result = "breaking"
                elif binding["capability_id"] == "quiet_hours.v1":
                    if current.value_contract.kind != "boolean":
                        result = "breaking"
                    elif prior != current.execution_fingerprint:
                        result = "semantic_only"
                    else:
                        result = None
                elif binding["capability_id"] in ("wind", "precipitation"):
                    try:
                        validate_weather_binding(
                            binding,
                            "/bindings/0",
                            binding["capability_id"],
                            registry,
                        )
                        valid_weather = True
                    except StagingFailure:
                        valid_weather = False
                    if not valid_weather:
                        result = "breaking"
                    elif prior != current.execution_fingerprint:
                        result = "semantic_only"
                    else:
                        result = None
                elif prior != current.execution_fingerprint:
                    result = "semantic_only"
                else:
                    result = None
            if result is not None:
                profile_causes.append((result, cast(str, binding["capability_id"])))
        if profile_causes:
            profile_classification: ImpactClassification = (
                "breaking"
                if any(kind == "breaking" for kind, _ in profile_causes)
                else "semantic_only"
            )
            profile_impacts[profile_id] = profile_classification
            entries.append(
                ComposedImpactEntry(
                    "layer5",
                    "guard_profile:" + profile_id,
                    profile_classification,
                    profile_causes[0][1] + " guard",
                )
            )

    plans = load_routine_plans(stage_layer_record(old_layer5.ref, layer5_archive))
    definitions = cast(list[dict[str, object]], layer5_archive["definitions"])
    old_execution = cast(dict[str, dict[str, str]], _decode(archive.resolved_execution_bytes))
    for plan, item in zip(
        plans, sorted(definitions, key=lambda row: cast(str, row["reaction_id"]))
    ):
        if "layer5:" + plan.reaction_id in current_invalidated:
            continue
        reaction_impacts: list[ImpactClassification | None] = [
            classify_semantic((plan.trigger_key.fact_type, plan.trigger_key.where))
        ]
        if plan.guard_key is not None:
            reaction_impacts.append(
                classify_semantic((plan.guard_key.fact_type, plan.guard_key.where))
            )
        configuration = cast(dict[str, object], item["configuration"])
        reaction_impacts.append(profile_impacts.get(cast(str, configuration["guard_profile_id"])))
        compiled_bundle = cast(list[dict[str, object]], item["compiled_bundle"])
        for index, member in enumerate(plan.members):
            old_fingerprint = old_execution["actuators"].get(member.actuator_id)
            new_fingerprint = registry.actuators.semantic_fingerprints.get(member.actuator_id)
            if new_fingerprint is None:
                reaction_impacts.append("breaking")
                continue
            try:
                validate_routine_channel_member(
                    cast(dict[str, object], compiled_bundle[index]["member"]),
                    registry,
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
                reaction_impacts.append("breaking")
            else:
                if old_fingerprint != new_fingerprint:
                    reaction_impacts.append("semantic_only")
        if "breaking" in reaction_impacts or "semantic_only" in reaction_impacts:
            entries.append(
                ComposedImpactEntry(
                    "layer5",
                    plan.reaction_id,
                    "breaking" if "breaking" in reaction_impacts else "semantic_only",
                    "stored producer change",
                )
            )
    return tuple(entries)
