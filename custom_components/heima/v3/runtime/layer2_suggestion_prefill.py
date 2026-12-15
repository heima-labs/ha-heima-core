"""Layer-2 entity prefill shared by suggestions and purpose templates."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.timing import Window
from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS, CoreChannelBinding
from .suggestion_snapshot import EntitySnapshot


@dataclass(frozen=True, slots=True)
class EntityPrefill:
    object_kind: Literal["sensor", "actuator"]
    definition: dict[str, object]
    required_decisions: tuple[str, ...]
    template_id: str | None
    question: str | None = None
    grouping_key: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "required_decisions",
            empty_decisions(self.definition, self.required_decisions, self.question),
        )


def empty_decisions(
    definition: dict[str, object], decisions: tuple[str, ...], question: str | None = None
) -> tuple[str, ...]:
    """A prefilled value is confirmed by accepting the suggestion."""

    def empty(path: str) -> bool:
        if path == "/channels" and question is not None:
            return True
        value = definition.get(path.removeprefix("/"))
        if path == "/where" and isinstance(value, dict):
            scope = value.get("scope")
            if scope == "room":
                return not value.get("room_id")
            if scope == "zone":
                return not value.get("zone_id")
            if scope == "room_group":
                return not value.get("room_ids")
        return value is None or value == "" or value == []

    return tuple(path for path in decisions if empty(path))


def next_prefill_id(base: str, taken: set[str]) -> str:
    """Reserve one deterministic id among active and preceding prefills."""
    if base not in taken:
        taken.add(base)
        return base
    suffix = 2
    while f"{base}_{suffix}" in taken:
        suffix += 1
    result = f"{base}_{suffix}"
    taken.add(result)
    return result


# HA device class, slot and compatible source units. Identity units preserve the
# HA reading; no conversion or indoor/outdoor meaning is inferred here.
_ENVIRONMENTAL_SLOTS: dict[str, tuple[str, frozenset[str]]] = {
    "temperature": ("temperature", frozenset({"°C", "°F", "K"})),
    "humidity": ("relative_humidity", frozenset({"%"})),
    "absolute_humidity": ("absolute_humidity", frozenset({"g/m³", "mg/m³"})),
    "atmospheric_pressure": (
        "pressure",
        frozenset(
            {
                "Pa",
                "hPa",
                "kPa",
                "mPa",
                "cbar",
                "mbar",
                "bar",
                "psi",
                "inHg",
                "inH₂O",
                "mmHg",
                "atm",
            }
        ),
    ),
    "pressure": (
        "pressure",
        frozenset(
            {
                "Pa",
                "hPa",
                "kPa",
                "mPa",
                "cbar",
                "mbar",
                "bar",
                "psi",
                "inHg",
                "inH₂O",
                "mmHg",
                "atm",
            }
        ),
    ),
    "carbon_dioxide": ("carbon_dioxide", frozenset({"ppm"})),
    "illuminance": ("illuminance", frozenset({"lx"})),
    "irradiance": ("irradiance", frozenset({"W/m²", "BTU/(h⋅ft²)"})),
    "pm25": ("pm25", frozenset({"μg/m³", "µg/m³"})),
    "wind_speed": (
        "wind",
        frozenset({"mm/s", "in/s", "ft/s", "m/s", "m/min", "km/h", "mph", "kn", "Beaufort"}),
    ),
    "precipitation": ("precipitation", frozenset({"mm", "cm", "in"})),
}


def environmental_units() -> frozenset[str]:
    return frozenset(unit for _, units in _ENVIRONMENTAL_SLOTS.values() for unit in units)


def _where(room_id: str | None) -> dict[str, object] | None:
    return (
        None
        if room_id is None
        else {"scope": "room", "room_id": room_id, "zone_id": None, "room_ids": None}
    )


def _binding(entity_id: str) -> dict[str, object]:
    return {"kind": "state_read_binding", "entity_id": entity_id, "source": "state"}


def _sensor_base(entity: EntitySnapshot) -> dict[str, object]:
    return {
        "sensor_id": None,
        "binding": _binding(entity.entity_id),
        "where": None,
        "fact_type": None,
        "interpretation": None,
        "device_id": entity.device_id,
        "related_opening_id": None,
        "unit": None,
        "unit_contract": None,
        "max_source_age": None,
        "numeric_bounds": None,
        "expected_device_class": None,
        "expected_state_class": None,
        "reliability": 1.0,
        "physical_evidence_admission": None,
        "physical_evidence_vacancy": None,
        "recovery_observation": "none",
        "correlation_group": None,
        "display_name": None,
    }


def occupancy_prefill(
    entity: EntitySnapshot, room_id: str | None, taken_sensor_ids: set[str]
) -> EntityPrefill | None:
    if entity.domain != "binary_sensor" or entity.device_class not in (
        "motion",
        "occupancy",
        "presence",
    ):
        return None
    kind = "motion" if entity.device_class == "motion" else "presence"
    definition = _sensor_base(entity)
    definition["where"] = _where(room_id)
    if room_id is not None:
        sensor_id = next_prefill_id(f"{room_id}_{kind}", taken_sensor_ids)
        definition["sensor_id"] = sensor_id
        definition["fact_type"] = f"occupancy.evidence.{kind}.{sensor_id}"
        definition["correlation_group"] = (
            f"device:{entity.device_id}" if entity.device_id else f"sensor:{sensor_id}"
        )
    definition["interpretation"] = {
        "kind": "mapping_interpretation",
        "mapping": {"on": True, "off": False},
        "default": {"kind": "no_default"},
    }
    definition["physical_evidence_admission"] = "immediate"
    return EntityPrefill(
        "sensor",
        definition,
        ("/where", "/fact_type"),
        "layer2.occupancy_evidence",
    )


def boolean_state_prefill(entity: EntitySnapshot) -> EntityPrefill | None:
    """Prefill the generic Layer-2 boolean state source without claiming an identity."""
    if entity.domain not in ("binary_sensor", "input_boolean", "schedule"):
        return None
    definition = _sensor_base(entity)
    definition["interpretation"] = {
        "kind": "mapping_interpretation",
        "mapping": {"on": True, "off": False},
        "default": {"kind": "no_default"},
    }
    return EntityPrefill(
        "sensor",
        definition,
        ("/sensor_id", "/fact_type", "/where"),
        "layer2.boolean_state",
    )


def environmental_prefill(
    entity: EntitySnapshot, chosen_location: str | None, taken_sensor_ids: set[str]
) -> EntityPrefill | None:
    if entity.domain != "sensor" or entity.device_class not in _ENVIRONMENTAL_SLOTS:
        return None
    slot, units = _ENVIRONMENTAL_SLOTS[entity.device_class]
    allowed_state_classes = (
        (None, "measurement", "total", "total_increasing")
        if entity.device_class == "precipitation"
        else (None, "measurement")
    )
    if entity.unit not in units or entity.state_class not in allowed_state_classes:
        return None
    definition = _sensor_base(entity)
    definition.update(
        interpretation={"kind": "numeric_interpretation"},
        unit=entity.unit,
        expected_device_class=entity.device_class,
        expected_state_class=entity.state_class,
        unit_contract={
            "source_unit": entity.unit,
            "canonical_unit": entity.unit,
            "source_unit_authority": "ha_state_metadata",
            "conversion_ref": None,
        },
    )
    if chosen_location is not None:
        room_id = None if chosen_location == "casa" else chosen_location
        definition["where"] = (
            {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
            if room_id is None
            else _where(room_id)
        )
        sensor_id = next_prefill_id(
            f"outdoor_{slot}" if room_id is None else f"{room_id}_{slot}",
            taken_sensor_ids,
        )
        definition["sensor_id"] = sensor_id
        definition["fact_type"] = (
            f"external.{slot}.{sensor_id}" if room_id is None else f"room_signal.{slot}.{sensor_id}"
        )
    return EntityPrefill(
        "sensor",
        definition,
        ("/where",),
        f"layer2.environmental.{slot}",
    )


def attribute_prefill(
    entity: EntitySnapshot,
    attributes: dict[str, object] | None,
    chosen_location: str | None,
    taken_sensor_ids: set[str],
) -> EntityPrefill | None:
    from .attribute_rows import ATTRIBUTE_ROWS

    row = ATTRIBUTE_ROWS.get((entity.domain, "wind_speed"))
    if row is None:
        return None
    if attributes is None:
        return None
    unit = attributes.get(row.unit_attribute)
    if not isinstance(unit, str):
        return None
    if unit not in row.units:
        return None
    definition = _sensor_base(entity)
    definition.update(
        binding={
            "kind": "attribute_read_binding",
            "entity_id": entity.entity_id,
            "attribute": row.attribute,
            "source": "attribute",
        },
        interpretation={"kind": "numeric_interpretation"},
        unit=unit,
        unit_contract={
            "source_unit": unit,
            "canonical_unit": unit,
            "source_unit_authority": "declared_attribute_contract",
            "conversion_ref": None,
        },
    )
    if chosen_location is not None:
        room_id = None if chosen_location == "casa" else chosen_location
        definition["where"] = (
            {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
            if room_id is None
            else _where(room_id)
        )
        sensor_id = next_prefill_id(
            f"outdoor_{row.slot}" if room_id is None else f"{room_id}_{row.slot}",
            taken_sensor_ids,
        )
        definition["sensor_id"] = sensor_id
        definition["fact_type"] = (
            f"external.{row.slot}.{sensor_id}"
            if room_id is None
            else f"room_signal.{row.slot}.{sensor_id}"
        )
    return EntityPrefill("sensor", definition, ("/where",), row.template_id)


def actuator_prefill(
    entity: EntitySnapshot,
    room_id: str | None,
    taken_actuator_ids: set[str],
    bindings: tuple[CoreChannelBinding, ...] = INITIAL_CORE_CHANNEL_BINDINGS,
    hold_duration: Window = Window(1800),
) -> EntityPrefill | None:
    row = next(
        (item for item in bindings if entity.domain in item.ha_domains and item.suggestion_match),
        None,
    )
    if row is None:
        return None
    actuator_id = (
        None
        if room_id is None
        else next_prefill_id(f"{room_id}_{row.channel_kind}", taken_actuator_ids)
    )
    definition: dict[str, object] = {
        "actuator_id": actuator_id,
        "entity_id": entity.entity_id,
        "where": _where(room_id),
        "opening_id": None,
        "is_external": None,
        "display_name": None,
        "actuator_role": row.channel_kind,
        "channels": [
            {
                "controlled_channel": row.channel_kind,
                "channel_kind": row.channel_kind,
                "observable_state_contract_id": row.observable_state_contract_id,
                "actuation_adapter_id": row.actuation_adapter_id,
                "hold_scope": "channel",
            }
        ],
        "device_id": entity.device_id,
        "hold_duration": {"seconds": hold_duration.seconds},
        "power_recovery_policy": "never",
    }
    decisions = ["/where"]
    if room_id is None:
        decisions.append("/actuator_id")
    if row.suggestion_match == "review_required":
        decisions.append("/channels")
    return EntityPrefill(
        "actuator",
        definition,
        tuple(decisions),
        f"layer2.channel.{row.actuation_adapter_id}",
        row.suggestion_question,
        None if room_id is None else f"{room_id}:{row.actuation_adapter_id}",
    )


def device_sibling_prefill(entity: EntitySnapshot) -> EntityPrefill:
    definition = _sensor_base(entity)
    return EntityPrefill(
        "sensor",
        definition,
        ("/sensor_id", "/where", "/fact_type", "/interpretation"),
        None,
    )
