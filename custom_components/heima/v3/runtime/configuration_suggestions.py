"""Pure on-demand configuration suggestions over a frozen HA snapshot."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, cast

from ..contracts.timing import Window
from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS, ActuatorDefaults, ActuatorDefinition
from .form_schema import form_schema
from .fusion_staging import FusionRule
from .layer2_definition_json import encode_layer2_definition
from .layer2_source_tables import ATTRIBUTE_ROWS
from .layer2_suggestion_prefill import (
    actuator_prefill,
    attribute_prefill,
    boolean_state_prefill,
    device_sibling_prefill,
    empty_decisions,
    environmental_prefill,
    next_prefill_id,
    occupancy_prefill,
)
from .object_definition_fingerprint import object_definition_fingerprint
from .person_staging import Person
from .room_staging import Room
from .sensor_staging import SensorDefinition
from .suggestion_snapshot import EntitySnapshot, FloorSnapshot, SuggestionHASnapshot
from .zone_staging import Zone

type SuggestionSource = Literal[
    "ha_area",
    "ha_label",
    "floor",
    "person_user",
    "actuator_entity",
    "discovery_entity",
    "device_sibling",
    "producer_requirement",
]


@dataclass(frozen=True, slots=True)
class SuggestionKey:
    source: SuggestionSource
    source_id: str


@dataclass(frozen=True, slots=True)
class SuggestionGeneration:
    rooms: tuple[Room, ...] = ()
    zones: tuple[Zone, ...] = ()
    persons: tuple[Person, ...] = ()
    sensors: tuple[SensorDefinition, ...] = ()
    actuators: tuple[ActuatorDefinition, ...] = ()
    actuator_defaults: ActuatorDefaults | None = None
    fusions: tuple[FusionRule, ...] = ()

    @property
    def hold_duration(self) -> Window:
        return (
            ActuatorDefaults() if self.actuator_defaults is None else self.actuator_defaults
        ).hold_duration


@dataclass(frozen=True, slots=True)
class ConfigurationSuggestion:
    key: SuggestionKey
    object_kind: Literal["room", "zone", "person", "sensor", "actuator"]
    definition: dict[str, object]
    required_decisions: tuple[str, ...]
    operation: Literal["add", "replace"] = "add"
    expected_fingerprint: str | None = None
    template_id: str | None = None
    device_id: str | None = None
    question: str | None = None
    grouping_key: str | None = None
    suggested_location: dict[str, object] | None = None
    room_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "required_decisions",
            empty_decisions(self.definition, self.required_decisions, self.question),
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "key": {"source": self.key.source, "source_id": self.key.source_id},
            "object_kind": self.object_kind,
            "definition": self.definition,
            "required_decisions": list(self.required_decisions),
            "operation": self.operation,
            "expected_fingerprint": self.expected_fingerprint,
            "template_id": self.template_id,
            "device_id": self.device_id,
            "question": self.question,
            "grouping_key": self.grouping_key,
            "suggested_location": self.suggested_location,
            "room_id": self.room_id,
        }


def _rooms_by_area(rooms: tuple[Room, ...]) -> dict[str, str]:
    return {room.ha_area_id: room.room_id for room in rooms if room.ha_area_id is not None}


def is_group_entity(attributes: Mapping[str, object]) -> bool:
    """Recognize HA group membership attributes on the configuration path."""
    for key in ("entity_id", "group_entities"):
        members = attributes.get(key)
        if (
            isinstance(members, (tuple, list, set, frozenset))
            and members
            and all(isinstance(member, str) and "." in member for member in members)
        ):
            return True
    return False


def template_prefill(
    template_id: str,
    entity: EntitySnapshot,
    generation: SuggestionGeneration,
    snapshot: SuggestionHASnapshot,
) -> ConfigurationSuggestion | None:
    """Apply only the chosen Layer-2 rule to one detached HA entity."""
    templates = (*form_schema("sensor").templates, *form_schema("actuator").templates)
    template = next(item for item in templates if item.template_id == template_id)
    if entity.domain not in template.picker.domains or (
        template.picker.device_classes and entity.device_class not in template.picker.device_classes
    ):
        return None
    rooms_by_area = _rooms_by_area(generation.rooms)
    devices_by_id = {device.device_id: device for device in snapshot.devices}
    device = None if entity.device_id is None else devices_by_id.get(entity.device_id)
    room_id = (None if entity.area_id is None else rooms_by_area.get(entity.area_id)) or (
        None if device is None or device.area_id is None else rooms_by_area.get(device.area_id)
    )
    sensor_ids = {sensor.sensor_id for sensor in generation.sensors}
    actuator_ids = {actuator.actuator_id for actuator in generation.actuators}
    if template_id == "layer2.occupancy_evidence":
        prefill = occupancy_prefill(entity, room_id, sensor_ids)
    elif template_id == "layer2.boolean_state":
        prefill = boolean_state_prefill(entity)
    elif template_id.startswith("layer2.environmental."):
        prefill = environmental_prefill(entity, room_id, sensor_ids)
    elif template_id.startswith("layer2.attribute."):
        attribute_row = next(
            (row for row in ATTRIBUTE_ROWS.values() if row.template_id == template_id), None
        )
        if attribute_row is None:
            return None
        state = next(
            (state for state in snapshot.states if state.entity_id == entity.entity_id), None
        )
        prefill = attribute_prefill(
            entity,
            attribute_row,
            None if state is None else dict(state.attributes),
            room_id,
            sensor_ids,
        )
    else:
        row = next(
            row
            for row in INITIAL_CORE_CHANNEL_BINDINGS
            if template_id == f"layer2.channel.{row.actuation_adapter_id}"
        )
        prefill = actuator_prefill(
            entity,
            room_id,
            actuator_ids,
            bindings=(row,),
            hold_duration=generation.hold_duration,
        )
    if prefill is None or prefill.template_id != template_id:
        return None
    return ConfigurationSuggestion(
        SuggestionKey("discovery_entity", f"{entity.entity_id}:state"),
        prefill.object_kind,
        prefill.definition,
        prefill.required_decisions,
        template_id=prefill.template_id,
        device_id=entity.device_id,
        question=prefill.question,
        grouping_key=prefill.grouping_key,
        suggested_location=(
            None
            if room_id is None
            else {
                "scope": "room",
                "room_id": room_id,
                "zone_id": None,
                "room_ids": None,
            }
        ),
        room_id=room_id,
    )


def compute_configuration_suggestions(
    generation: SuggestionGeneration, snapshot: SuggestionHASnapshot
) -> tuple[ConfigurationSuggestion, ...]:
    """Derive on-demand suggestions; never mutate a generation or HA snapshot."""
    result: list[ConfigurationSuggestion] = []
    floors_by_id: dict[str | None, FloorSnapshot] = {
        floor.floor_id: floor for floor in snapshot.floors
    }
    floor_names = {floor.level: floor.name for floor in snapshot.floors if floor.level is not None}
    linked_areas = {room.ha_area_id for room in generation.rooms if room.ha_area_id is not None}
    room_ids = {room.room_id for room in generation.rooms}
    zone_ids = {zone.zone_id for zone in generation.zones}
    zone_memberships = {zone.room_ids for zone in generation.zones}

    for area in sorted(snapshot.areas, key=lambda item: item.area_id):
        if area.area_id in linked_areas:
            continue
        floor = floors_by_id.get(area.floor_id)
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("ha_area", area.area_id),
                "room",
                {
                    "room_id": next_prefill_id(area.area_id, room_ids),
                    "ha_area_id": area.area_id,
                    "display_name": area.name,
                    "floor": None if floor is None else floor.level,
                    "enclosure": None,
                },
                ("/enclosure",)
                if floor is not None and floor.level is not None
                else ("/floor", "/enclosure"),
            )
        )

    rooms_by_area = _rooms_by_area(generation.rooms)
    for label in sorted(snapshot.labels, key=lambda item: item.label_id):
        members = frozenset(
            rooms_by_area[area.area_id]
            for area in snapshot.areas
            if label.label_id in area.labels and area.area_id in rooms_by_area
        )
        if not members or members in zone_memberships:
            continue
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("ha_label", label.label_id),
                "zone",
                {
                    "zone_id": next_prefill_id(label.label_id, zone_ids),
                    "display_name": label.name,
                    "room_ids": sorted(members),
                },
                (),
            )
        )

    rooms_by_floor: dict[int, set[str]] = {}
    for room in generation.rooms:
        if room.enclosure == "interior" and room.floor is not None:
            rooms_by_floor.setdefault(room.floor, set()).add(room.room_id)
    for level, floor_members in sorted(rooms_by_floor.items()):
        if len(floor_members) < 2:
            continue
        name = floor_names.get(level)
        if frozenset(floor_members) in zone_memberships:
            continue
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("floor", str(level)),
                "zone",
                {
                    "zone_id": next_prefill_id(f"floor_{level}", zone_ids),
                    "display_name": name,
                    "room_ids": sorted(floor_members),
                },
                () if name is not None else ("/display_name",),
            )
        )

    ha_persons = {person.person_id: person for person in snapshot.persons}
    for person in generation.persons:
        ha_person = ha_persons.get(person.ha_person_id)
        if ha_person is None or ha_person.linked_user_id is None:
            continue
        if person.ha_user_id == ha_person.linked_user_id:
            continue
        definition = encode_layer2_definition("person", person)
        definition["ha_user_id"] = ha_person.linked_user_id
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("person_user", person.ha_person_id),
                "person",
                definition,
                (),
                "replace",
                object_definition_fingerprint("person", person),
            )
        )
    rooms_by_area = _rooms_by_area(generation.rooms)
    devices_by_id = {device.device_id: device for device in snapshot.devices}
    sensor_entities = {sensor.sensor_input.read.binding.entity_id for sensor in generation.sensors}
    actuator_entities = {actuator.entity_id for actuator in generation.actuators}
    registered_devices = {
        device_id
        for device_id in (
            *(sensor.device_id for sensor in generation.sensors),
            *(actuator.device_id for actuator in generation.actuators),
        )
        if device_id is not None
    }
    sensor_ids = {sensor.sensor_id for sensor in generation.sensors}
    actuator_ids = {actuator.actuator_id for actuator in generation.actuators}
    states_by_entity = {state.entity_id: state for state in snapshot.states}
    for entity in sorted(snapshot.entities, key=lambda item: item.entity_id):
        if not entity.suggestible:
            continue
        if entity.entity_id in actuator_entities:
            continue
        state = states_by_entity.get(entity.entity_id)
        if state is not None and is_group_entity(state.attributes):
            continue
        row = next(
            (row for row in INITIAL_CORE_CHANNEL_BINDINGS if entity.domain in row.ha_domains),
            None,
        )
        if row is not None and row.suggestion_match == "review_required":
            continue
        device = None if entity.device_id is None else devices_by_id.get(entity.device_id)
        room_id = (None if entity.area_id is None else rooms_by_area.get(entity.area_id)) or (
            None if device is None or device.area_id is None else rooms_by_area.get(device.area_id)
        )
        prefill = actuator_prefill(
            entity,
            room_id,
            actuator_ids,
            hold_duration=generation.hold_duration,
        )
        if prefill is not None:
            source: SuggestionSource = "actuator_entity"
            source_id = (
                f"{entity.entity_id}:"
                f"{cast(str, prefill.template_id).removeprefix('layer2.channel.')}"
            )
        else:
            if entity.entity_id in sensor_entities:
                continue
            prefill = occupancy_prefill(entity, room_id, sensor_ids)
            if prefill is None:
                prefill = environmental_prefill(entity, room_id, sensor_ids)
            if prefill is not None:
                source = "discovery_entity"
                source_id = f"{entity.entity_id}:state"
            elif entity.device_id in registered_devices:
                prefill = device_sibling_prefill(entity)
                source = "device_sibling"
                source_id = f"{entity.device_id}:{entity.entity_id}"
            else:
                continue
        result.append(
            ConfigurationSuggestion(
                SuggestionKey(source, source_id),
                prefill.object_kind,
                prefill.definition,
                prefill.required_decisions,
                template_id=prefill.template_id,
                device_id=entity.device_id,
                question=prefill.question,
                grouping_key=prefill.grouping_key,
                suggested_location=(
                    None
                    if room_id is None
                    else {
                        "scope": "room",
                        "room_id": room_id,
                        "zone_id": None,
                        "room_ids": None,
                    }
                ),
                room_id=room_id,
            )
        )
    return tuple(sorted(result, key=lambda item: (item.key.source, item.key.source_id)))
