"""One atomic Layer-2 candidate staging pass over frozen HA snapshots."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from dataclasses import field as dataclass_field

from ..contracts.location import Location
from .actuator_channel_state_claims import actuator_channel_state_claims
from .actuator_event_declarations import actuator_event_declarations
from .actuator_staging import (
    ActuatorDefaults,
    ActuatorDefinition,
    CoreChannelBinding,
    StagedActuatorInventory,
    stage_actuators,
)
from .core_household_producer_signatures import (
    CoreHouseholdProducerRecord,
    core_household_producer_records,
)
from .core_solar_sensors import core_solar_sensor_definitions
from .declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
    StagedDeclaredContext,
    stage_declared_context,
)
from .formula_registry import CoreFormulaRegistry
from .fusion_staging import (
    FormulaStrategy,
    FusionCandidate,
    FusionRule,
    Stability,
    stage_fusion_candidates,
)
from .ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationExclusion,
    HaInventorySnapshot,
    ReconciliationHold,
)
from .numeric_interpretation import CoreUnitConversionRegistry
from .person_producers import (
    HAPersonSource,
    PersonProducerPlan,
    derive_person_producers,
)
from .person_staging import Person, StagedPersonInventory, stage_persons
from .producer_staging import (
    CORE_FACT_TYPE_CLAIMS,
    ComposedFactProducers,
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)
from .read_binding_inventory import StateReadBinding
from .recovery_generation_handoff import (
    RecoveryGenerationHandoff,
    compose_recovery_generation_handoff,
)
from .room_staging import Room, StagedRoomInventory, stage_rooms
from .sensor_staging import SensorCandidate, SensorDefinition, stage_sensor_candidates
from .staging_error import StagingFailure
from .topology_staging import Opening, StagedTopology, stage_topology
from .zone_staging import StagedZoneInventory, Zone, ZoneRoleBinding, stage_zones


@dataclass(frozen=True, slots=True)
class RegistryDefinitions:
    rooms: tuple[Room, ...]
    zones: tuple[Zone, ...]
    zone_roles: tuple[ZoneRoleBinding, ...]
    openings: tuple[Opening, ...]
    persons: tuple[Person, ...]
    sensors: tuple[SensorDefinition, ...]
    fusions: tuple[FusionRule, ...]
    actuators: tuple[ActuatorDefinition, ...]
    declared_context_sources: tuple[DeclaredContextCalendarSource, ...]
    guest_stay_defaults: GuestStayDefaults
    generated_stability: Mapping[str, Stability] = dataclass_field(default_factory=dict)
    person_sources: tuple[HAPersonSource, ...] = ()
    actuator_defaults: ActuatorDefaults | None = None
    inventory_snapshot: HaInventorySnapshot = dataclass_field(default_factory=HaInventorySnapshot)
    derivation_answers: tuple[DerivationAnswer, ...] = ()
    reconciliation_holds: tuple[ReconciliationHold, ...] = ()
    derivation_exclusions: tuple[DerivationExclusion, ...] = ()


_SOLAR_FACT_TYPES = frozenset({"external.solar_elevation", "external.solar_azimuth"})


def _canonical_definitions(definitions: RegistryDefinitions) -> RegistryDefinitions:
    """Use stored object ids as the order of every staged Layer-2 tuple."""
    return replace(
        definitions,
        rooms=tuple(sorted(definitions.rooms, key=lambda item: item.room_id)),
        zones=tuple(sorted(definitions.zones, key=lambda item: item.zone_id)),
        zone_roles=tuple(sorted(definitions.zone_roles, key=lambda item: item.role)),
        openings=tuple(sorted(definitions.openings, key=lambda item: item.opening_id)),
        persons=tuple(sorted(definitions.persons, key=lambda item: item.ha_person_id)),
        sensors=tuple(sorted(definitions.sensors, key=lambda item: item.sensor_id)),
        fusions=tuple(sorted(definitions.fusions, key=lambda item: item.fusion_id)),
        actuators=tuple(sorted(definitions.actuators, key=lambda item: item.actuator_id)),
        declared_context_sources=tuple(
            sorted(definitions.declared_context_sources, key=lambda item: item.fact_type)
        ),
        person_sources=tuple(
            sorted(definitions.person_sources, key=lambda item: item.ha_person_id)
        ),
        derivation_answers=tuple(
            sorted(
                definitions.derivation_answers,
                key=lambda item: f"{item.key.source}:{item.key.source_id}",
            )
        ),
        reconciliation_holds=tuple(
            sorted(
                definitions.reconciliation_holds,
                key=lambda item: f"{item.object_kind}:{item.object_id}",
            )
        ),
        derivation_exclusions=tuple(
            sorted(
                definitions.derivation_exclusions,
                key=lambda item: f"{item.key.source}:{item.key.source_id}",
            )
        ),
    )


@dataclass(frozen=True, slots=True)
class RegistryHASnapshot:
    area_names: Mapping[str, str]
    person_sources: tuple[HAPersonSource, ...]
    user_ids: frozenset[str]
    calendar_ids: frozenset[str]
    actuator_entity_names: Mapping[str, str]
    sensor_state_units: Mapping[str, str] = dataclass_field(default_factory=dict)
    solar_observer_location_fingerprint: str | None = None
    person_user_links: Mapping[str, str | None] = dataclass_field(default_factory=dict)


@dataclass(frozen=True, slots=True, init=False)
class RegistryCandidate:
    generation_id: str
    rooms: StagedRoomInventory
    zones: StagedZoneInventory
    topology: StagedTopology
    persons: StagedPersonInventory
    person_producers: PersonProducerPlan
    sensors: SensorCandidate
    fusions: FusionCandidate
    actuators: StagedActuatorInventory
    declared_context: StagedDeclaredContext
    core_household_records: tuple[CoreHouseholdProducerRecord, ...]
    solar_observer_location_fingerprint: str | None
    recovery: RecoveryGenerationHandoff
    producers: ComposedFactProducers
    definition_bytes: bytes
    definition_fingerprint: str
    generated_ids: frozenset[str]
    actuator_defaults: ActuatorDefaults | None

    def __init__(self) -> None:
        raise TypeError("Stage one complete registry candidate")


def stage_registry_candidate(
    generation_id: str,
    definitions: RegistryDefinitions,
    snapshot: RegistryHASnapshot,
    *,
    core_channel_bindings: tuple[CoreChannelBinding, ...],
    formulas: CoreFormulaRegistry | None = None,
    core_unit_registry: CoreUnitConversionRegistry | None = None,
    bootstrap: bool = False,
) -> RegistryCandidate:
    """Resolve one candidate without installing pointers, running HA I/O or persisting."""
    if not generation_id:
        raise StagingFailure("required", None, "Registry candidate needs a nonempty generation id")
    definitions = _canonical_definitions(definitions)
    context_types = ("household.guest_stay", "household.planned_absence")
    if any(
        type(sensor) is SensorDefinition and sensor.fact_type in context_types
        for sensor in definitions.sensors
    ) or any(
        type(rule) is FusionRule and rule.produces in context_types for rule in definitions.fusions
    ):
        raise StagingFailure("unsupported", None, "Declared household context is core-derived")
    rooms = stage_rooms(
        definitions.rooms,
        inventory=definitions.inventory_snapshot,
        answers=definitions.derivation_answers,
        holds=definitions.reconciliation_holds,
        exclusions=definitions.derivation_exclusions,
    )
    zones = stage_zones(definitions.zones, definitions.zone_roles, rooms=rooms)
    topology = stage_topology(definitions.openings, rooms=rooms)
    persons = stage_persons(
        definitions.persons,
        ha_person_ids=frozenset(source.ha_person_id for source in snapshot.person_sources),
        ha_user_ids=snapshot.user_ids,
        bootstrap=bootstrap,
    )
    stored_sources = {source.ha_person_id: source for source in definitions.person_sources}
    live_sources = {source.ha_person_id: source for source in snapshot.person_sources}
    if bootstrap and not definitions.person_sources and definitions.persons:
        for person in definitions.persons:
            if person.ha_person_id not in live_sources:
                raise StagingFailure(
                    "unknown_reference",
                    "/ha_person_id",
                    "Classified Person is absent from HA Person/entity registry",
                ).bind("layer2", "person", person.ha_person_id)
    selected_sources_or_none = tuple(
        stored_sources.get(person.ha_person_id, live_sources.get(person.ha_person_id))
        for person in definitions.persons
    )
    selected_sources = tuple(source for source in selected_sources_or_none if source is not None)
    person_producers = derive_person_producers(
        persons, selected_sources, generated_stability=definitions.generated_stability
    )
    declared = stage_declared_context(
        definitions.declared_context_sources,
        definitions.guest_stay_defaults,
        rooms=rooms,
        ha_calendar_ids=snapshot.calendar_ids,
    )
    solar_required = any(
        type(rule) is FusionRule
        and type(rule.strategy) is FormulaStrategy
        and (
            rule.strategy.formula_id == "environment.solar_incidence.v1"
            or (
                rule.strategy.formula_id == "numeric.hysteresis_condition.v1"
                and rule.inputs[0].fact_type in _SOLAR_FACT_TYPES
            )
        )
        for rule in definitions.fusions
    )
    if solar_required:
        if type(core_unit_registry) is not CoreUnitConversionRegistry:
            raise StagingFailure(
                "unknown_reference",
                None,
                "Solar Formula needs the current core unit registry",
            )
        solar_sensors = core_solar_sensor_definitions(core_unit_registry)
    else:
        solar_sensors = None
    sensors = stage_sensor_candidates(
        definitions.sensors,
        rooms=rooms,
        zones=zones,
        topology=topology,
        person_plan=person_producers,
        core_solar_sensors=solar_sensors,
        solar_observer_fingerprint=(
            snapshot.solar_observer_location_fingerprint if solar_required else None
        ),
    )
    for sensor in sensors.sensors:
        unit = sensor.sensor_input.unit_contract
        if unit is None or unit.source_unit_authority != "ha_state_metadata":
            continue
        binding = sensor.sensor_input.read.binding
        if type(binding) is not StateReadBinding:
            raise StagingFailure(
                "invalid_value",
                "/entity_id",
                "HA state unit contract needs a state Sensor binding",
            ).bind("layer2", "sensor", sensor.sensor_id)
        if snapshot.sensor_state_units.get(binding.entity_id) != unit.source_unit:
            raise StagingFailure(
                "conflict",
                "/entity_id",
                "Sensor HA source unit differs from candidate snapshot",
            ).bind("layer2", "sensor", sensor.sensor_id)
    fusions = stage_fusion_candidates(
        definitions.fusions,
        generated_stability=definitions.generated_stability,
        sensors=sensors,
        rooms=rooms,
        zones=zones,
        topology=topology,
        formulas=formulas,
        person_plan=person_producers,
        core_context_claims=tuple(
            StaticStateClaim(fact_type, Location("casa"), "layer2.registry")
            for fact_type in context_types
        ),
    )
    generated_ids = fusions.generated_ids
    actuators = stage_actuators(
        definitions.actuators,
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names=snapshot.actuator_entity_names,
        core_bindings=core_channel_bindings,
    )
    producers = compose_fact_producers(
        type_claims=tuple(
            claim for claim in fusions.producers.type_claims if claim not in CORE_FACT_TYPE_CLAIMS
        ),
        state_claims=fusions.producers.state_claims + actuator_channel_state_claims(actuators),
        event_declarations=actuator_event_declarations(actuators)
        + (
            EventProducerDeclaration("system.health", Location("casa"), "layer6.system_health"),
            EventProducerDeclaration(
                "configuration.reconciled", Location("casa"), "layer6.configuration_reconciliation"
            ),
        ),
        room_ids=rooms.room_ids,
        zone_ids=zones.zone_ids,
    )
    recovery = compose_recovery_generation_handoff(
        generation_id, sensors, actuators.recovery_channels
    )
    core_household_records = core_household_producer_records(declared, person_producers, fusions)
    candidate = object.__new__(RegistryCandidate)
    for field, value in (
        ("generation_id", generation_id),
        ("rooms", rooms),
        ("zones", zones),
        ("topology", topology),
        ("persons", persons),
        ("person_producers", person_producers),
        ("sensors", sensors),
        ("fusions", fusions),
        ("actuators", actuators),
        ("actuator_defaults", definitions.actuator_defaults),
        ("declared_context", declared),
        ("core_household_records", core_household_records),
        (
            "solar_observer_location_fingerprint",
            snapshot.solar_observer_location_fingerprint if solar_required else None,
        ),
        ("recovery", recovery),
        ("producers", producers),
        ("generated_ids", generated_ids),
    ):
        object.__setattr__(candidate, field, value)
    retained_stability = {
        key: value for key, value in definitions.generated_stability.items() if key in generated_ids
    }
    from hashlib import sha256

    from ..contracts.canonical_json import canonical_json_bytes
    from .layer2_record import build_layer2_definition

    encoded = canonical_json_bytes(
        build_layer2_definition(
            replace(
                definitions,
                rooms=rooms.rooms,
                generated_stability=retained_stability,
                person_sources=selected_sources,
            ),
            candidate,
        )
    )
    fingerprint = sha256(encoded).hexdigest()
    object.__setattr__(candidate, "definition_bytes", encoded)
    object.__setattr__(candidate, "definition_fingerprint", fingerprint)
    return candidate
