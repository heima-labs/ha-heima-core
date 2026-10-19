"""Layer-2 Sensor definitions staged against candidate spatial declarations."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import FactTypeClaim, validate_fact_type
from ..contracts.location import Location
from ..contracts.timing import Window
from .numeric_interpretation import NumericInterpretation
from .producer_staging import (
    ComposedFactProducers,
    StaticStateClaim,
    compose_fact_producers,
)
from .read_binding_inventory import AttributeReadBinding, StateReadBinding
from .room_staging import StagedRoomInventory, presentation_name_key
from .sensor_input_staging import StagedSensorInput

type PhysicalEvidenceAdmission = Literal["immediate", "corroborating"]
type OpeningKind = Literal["door", "window", "door_window", "passage"]
_SENSOR_OWNER = "layer2.registry"


def _identifier(value: object, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(float(cast(int | float, value)))
    except OverflowError:
        return False


@dataclass(frozen=True, slots=True)
class CandidateOpeningReference:
    """Resolved shape supplied by future staged Topology, not Topology proof."""

    opening_id: str
    room_id: str
    kind: OpeningKind

    def __post_init__(self) -> None:
        _identifier(self.opening_id, "Opening id")
        _identifier(self.room_id, "Opening room id")
        if type(self.kind) is not str or self.kind not in (
            "door",
            "window",
            "door_window",
            "passage",
        ):
            raise ValueError("Unknown candidate Opening kind")


@dataclass(frozen=True, slots=True)
class SensorDefinition:
    sensor_input: StagedSensorInput
    where: Location
    fact_type: str
    device_id: str | None = None
    related_opening_id: str | None = None
    max_source_age: Window | None = None
    numeric_bounds: tuple[float, float] | None = None
    expected_device_class: str | None = None
    expected_state_class: str | None = None
    reliability: float = 1.0
    physical_evidence_admission: PhysicalEvidenceAdmission | None = None
    correlation_group: str | None = None
    display_name: str | None = None

    @property
    def sensor_id(self) -> str:
        return self.sensor_input.read.sensor_id

    def __post_init__(self) -> None:
        if type(self.sensor_input) is not StagedSensorInput:
            raise TypeError("Sensor needs a staged input")
        if type(self.where) is not Location:
            raise TypeError("Sensor needs a concrete Location")
        Location.__post_init__(self.where)
        validate_fact_type(self.fact_type)
        for value, label in (
            (self.device_id, "Device id"),
            (self.related_opening_id, "Related opening id"),
            (self.expected_device_class, "Expected device class"),
            (self.expected_state_class, "Expected state class"),
        ):
            if value is not None:
                _identifier(value, label)
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        if not _finite_number(self.reliability):
            raise ValueError("Sensor reliability must be a finite non-boolean number")
        if not 0 <= self.reliability <= 1:
            raise ValueError("Sensor reliability must be within [0, 1]")
        if self.max_source_age is not None:
            if type(self.max_source_age) is not Window:
                raise TypeError("Source age gate requires a Window")
            Window.__post_init__(self.max_source_age)
            if type(self.sensor_input.read.binding) not in (StateReadBinding, AttributeReadBinding):
                raise ValueError("Source age gate requires a state or attribute binding")
        if self.numeric_bounds is not None:
            if type(self.sensor_input.interpretation) is not NumericInterpretation:
                raise ValueError("Numeric bounds require NumericInterpretation")
            bounds = self.numeric_bounds
            if (
                type(bounds) is not tuple
                or len(bounds) != 2
                or any(not _finite_number(number) for number in bounds)
            ):
                raise ValueError("Numeric bounds require two finite non-boolean numbers")
            if bounds[0] > bounds[1]:
                raise ValueError("Numeric bounds must be ordered")


@dataclass(frozen=True, slots=True, init=False)
class SensorCandidate:
    """Validated Sensor subset; Zone/Topology authenticity and downstream staging remain."""

    sensors: tuple[SensorDefinition, ...]
    by_id: Mapping[str, SensorDefinition]
    producers: ComposedFactProducers

    def __init__(self) -> None:
        raise TypeError("Stage Sensor definitions before composition")


def _physical_evidence(sensor: SensorDefinition) -> None:
    parts = sensor.fact_type.split(".")
    reserved = len(parts) >= 2 and parts[0] in ("occupancy", "presence") and parts[1] == "evidence"
    if not reserved:
        if sensor.physical_evidence_admission is not None or sensor.correlation_group is not None:
            raise ValueError("Non-evidence Sensor cannot declare physical evidence policy")
        return
    if len(parts) != 4 or parts[3] != sensor.sensor_id or "." in sensor.sensor_id:
        raise ValueError("Physical evidence namespace must end in the stable Sensor id")
    required_scope = "room" if parts[0] == "occupancy" else "casa"
    if sensor.where.scope != required_scope:
        raise ValueError("Physical evidence has the wrong Location scope")
    if "person" in parts[2]:
        raise ValueError("Person classification needs a reviewed normalization contract")
    if sensor.physical_evidence_admission not in ("immediate", "corroborating"):
        raise ValueError("Physical evidence needs explicit admission")
    _identifier(sensor.correlation_group, "Physical evidence correlation group")


def stage_sensor_candidates(
    sensors: tuple[SensorDefinition, ...],
    *,
    rooms: StagedRoomInventory,
    zone_ids: frozenset[str],
    openings: tuple[CandidateOpeningReference, ...],
) -> SensorCandidate:
    if type(sensors) is not tuple or type(rooms) is not StagedRoomInventory:
        raise TypeError("Sensor staging needs immutable definitions and staged Rooms")
    if type(zone_ids) is not frozenset or type(openings) is not tuple:
        raise TypeError("Sensor staging needs immutable spatial declarations")
    opening_by_id: dict[str, CandidateOpeningReference] = {}
    for opening in openings:
        if type(opening) is not CandidateOpeningReference:
            raise TypeError("Candidate opening must be a concrete reference")
        opening.__post_init__()
        if opening.opening_id in opening_by_id:
            raise ValueError("Duplicate candidate Opening id")
        if opening.room_id not in rooms.room_ids:
            raise ValueError("Candidate Opening room is not registered")
        opening_by_id[opening.opening_id] = opening
    by_id: dict[str, SensorDefinition] = {}
    name_keys: set[tuple[Location, str]] = set()
    claims: list[StaticStateClaim] = []
    for sensor in sensors:
        if type(sensor) is not SensorDefinition:
            raise TypeError("Sensor staging needs concrete definitions")
        sensor.__post_init__()
        if sensor.sensor_id in by_id:
            raise ValueError("Duplicate Sensor id")
        _physical_evidence(sensor)
        if sensor.related_opening_id is not None:
            matched_opening = opening_by_id.get(sensor.related_opening_id)
            if matched_opening is None:
                raise ValueError("Related Opening is not registered")
            if matched_opening.kind == "passage":
                raise ValueError("A passage has no state to observe")
            if sensor.where != Location("room", room_id=matched_opening.room_id):
                raise ValueError("Related Opening must belong to the Sensor room")
        if sensor.display_name is not None:
            key = (sensor.where, presentation_name_key(sensor.display_name, explicit=True))
            if key in name_keys:
                raise ValueError("Duplicate Sensor display name within Location")
            name_keys.add(key)
        by_id[sensor.sensor_id] = sensor
        claims.append(StaticStateClaim(sensor.fact_type, sensor.where, _SENSOR_OWNER))
    type_claims = tuple(
        FactTypeClaim(fact_type, _SENSOR_OWNER, "state")
        for fact_type in sorted({sensor.fact_type for sensor in sensors})
    )
    producers = compose_fact_producers(
        type_claims=type_claims,
        state_claims=tuple(claims),
        room_ids=rooms.room_ids,
        zone_ids=zone_ids,
    )
    result = object.__new__(SensorCandidate)
    object.__setattr__(result, "sensors", sensors)
    object.__setattr__(result, "by_id", MappingProxyType(by_id))
    object.__setattr__(result, "producers", producers)
    return result
