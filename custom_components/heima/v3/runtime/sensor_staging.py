"""Layer-2 Sensor definitions staged against candidate spatial declarations."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import FactTypeClaim, validate_fact_type
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from ..contracts.payloads import PreparedPayload
from ..contracts.timing import Window
from .calendar_interpretation import CalendarInterpretation
from .cooking_heat_source_staging import validate_cooking_heat_source_contract
from .layer2_source_tables import ATTRIBUTE_ROWS
from .mapping_interpretation import NO_DEFAULT, MappingInterpretation
from .numeric_interpretation import BucketInterpretation, NumericInterpretation
from .person_state_interpretation import PersonStateInterpretation
from .producer_staging import (
    ComposedFactProducers,
    StaticStateClaim,
    compose_fact_producers,
)
from .quiet_hours_contract import validate_fixed_casa_boolean_claim_contract
from .read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    ReadBinding,
    StateReadBinding,
)
from .room_staging import StagedRoomInventory, presentation_name_key
from .sensor_input_staging import StagedSensorInput
from .sensor_value_contract import derive_sensor_value_contract
from .staging_error import StagingErrorCode, StagingFailure
from .topology_staging import StagedTopology
from .zone_staging import StagedZoneInventory

if TYPE_CHECKING:
    from .person_producers import PersonProducerPlan

type PhysicalEvidenceAdmission = Literal["immediate", "corroborating"]
type PhysicalEvidenceVacancy = Literal["required", "sufficient"]
type RecoveryObservation = Literal["none", "observed", "power_evidence"]
_SENSOR_OWNER = "layer2.registry"
ALARM_MODES = frozenset(
    {
        "disarmed",
        "armed_home",
        "armed_away",
        "armed_night",
        "armed_vacation",
        "arming",
        "pending",
        "triggered",
    }
)


def _identifier(value: str, label: str, path: str | None = None) -> None:
    if not value:
        raise StagingFailure("required", path, f"{label} must be nonempty")
    try:
        canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, f"{label} is invalid") from error


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(float(cast(int | float, value)))
    except OverflowError:
        return False


def validate_alarm_mode_sensor_contract(
    sensor: "SensorDefinition", contract: FactValueContract
) -> None:
    """Layer 2 §2.10: one casa state Sensor with the complete alarm vocabulary."""
    if sensor.fact_type != "security.alarm_mode":
        return
    if sensor.where != Location("casa"):
        raise StagingFailure("invalid_value", "/where", "Alarm mode needs casa")
    if type(sensor.sensor_input.read.binding) is not StateReadBinding:
        raise StagingFailure("invalid_value", "/entity_id", "Alarm mode needs a state read")
    if type(sensor.sensor_input.interpretation) is not MappingInterpretation:
        raise StagingFailure("invalid_value", "/mapping", "Alarm mode needs a Mapping")
    if contract != FactValueContract(
        "categorical", tuple(sorted(ALARM_MODES, key=lambda value: value.encode("utf-16-be")))
    ):
        raise StagingFailure("invalid_value", "/mapping", "Alarm mode needs the exact eight values")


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
    recovery_observation: RecoveryObservation = "none"
    correlation_group: str | None = None
    display_name: str | None = None
    physical_evidence_vacancy: PhysicalEvidenceVacancy | None = None

    @property
    def sensor_id(self) -> str:
        return self.sensor_input.read.sensor_id

    def __post_init__(self) -> None:
        if (
            self.fact_type.startswith("occupancy.evidence.")
            and self.physical_evidence_vacancy is None
        ):
            object.__setattr__(self, "physical_evidence_vacancy", "required")
        try:
            Location.__post_init__(self.where)
        except (TypeError, ValueError) as error:
            raise StagingFailure("invalid_value", "/where", "Sensor Location is invalid") from error
        try:
            validate_fact_type(self.fact_type)
        except (TypeError, ValueError) as error:
            raise StagingFailure(
                "invalid_value", "/fact_type", "Sensor fact type is invalid"
            ) from error
        for value, label, path in (
            (self.device_id, "Device id", "/device_id"),
            (self.related_opening_id, "Related opening id", "/related_opening_id"),
            (
                self.expected_device_class,
                "Expected device class",
                "/expected_device_class",
            ),
            (
                self.expected_state_class,
                "Expected state class",
                "/expected_state_class",
            ),
        ):
            if value is not None:
                _identifier(value, label, path)
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        if self.recovery_observation not in ("none", "observed", "power_evidence"):
            raise StagingFailure(
                "invalid_value",
                "/recovery_observation",
                "Unknown Sensor recovery observation role",
            )
        if self.recovery_observation == "power_evidence":
            interpretation = self.sensor_input.interpretation
            boolean_default = type(interpretation) is MappingInterpretation and (
                interpretation.default is NO_DEFAULT
                or (
                    isinstance(interpretation.default, PreparedPayload)
                    and type(interpretation.default.value) is bool
                )
            )
            if (
                self.where.scope != "casa"
                or type(self.sensor_input.read.binding) is not StateReadBinding
                or type(interpretation) is not MappingInterpretation
                or not interpretation.mapping
                or any(type(value.value) is not bool for value in interpretation.mapping.values())
                or not boolean_default
            ):
                raise StagingFailure(
                    "invalid_value",
                    "/recovery_observation",
                    "Power-evidence Sensor requires a boolean state at casa",
                )
        if not _finite_number(self.reliability):
            raise StagingFailure(
                "invalid_type",
                "/reliability",
                "Sensor reliability must be a finite non-boolean number",
            )
        if not 0 <= self.reliability <= 1:
            raise StagingFailure(
                "out_of_range",
                "/reliability",
                "Sensor reliability must be within [0, 1]",
                {"min": 0, "max": 1},
            )
        if self.max_source_age is not None:
            try:
                Window.__post_init__(self.max_source_age)
            except (TypeError, ValueError) as error:
                raise StagingFailure(
                    "invalid_value", "/max_source_age", "Sensor source age is invalid"
                ) from error
            if type(self.sensor_input.read.binding) not in (
                StateReadBinding,
                AttributeReadBinding,
            ):
                raise StagingFailure(
                    "invalid_value",
                    "/max_source_age",
                    "Source age gate requires a state or attribute binding",
                )
        if self.numeric_bounds is not None:
            if type(self.sensor_input.interpretation) is not NumericInterpretation:
                raise StagingFailure(
                    "invalid_value",
                    "/numeric_bounds",
                    "Numeric bounds require NumericInterpretation",
                )
            bounds = self.numeric_bounds
            if (
                type(bounds) is not tuple
                or len(bounds) != 2
                or any(not _finite_number(number) for number in bounds)
            ):
                raise StagingFailure(
                    "invalid_type",
                    "/numeric_bounds",
                    "Numeric bounds require two finite non-boolean numbers",
                )
            if bounds[0] > bounds[1]:
                raise StagingFailure(
                    "out_of_range", "/numeric_bounds", "Numeric bounds must be ordered"
                )


WEATHER_GUARD_SLOTS = {"wind": "wind_speed", "precipitation": "precipitation"}


def qualifying_weather_sensor(sensor: SensorDefinition, capability_id: str) -> bool:
    """Whether one casa Sensor has the direct reading shape for a weather guard."""
    if sensor.where != Location("casa"):
        return False
    if not isinstance(sensor.sensor_input.interpretation, NumericInterpretation):
        return False
    if (
        sensor.expected_device_class == WEATHER_GUARD_SLOTS[capability_id]
        and sensor.expected_state_class == "measurement"
    ):
        return True
    binding = sensor.sensor_input.read.binding
    if not isinstance(binding, AttributeReadBinding):
        return False
    row = ATTRIBUTE_ROWS.get((binding.entity_id.partition(".")[0], binding.attribute))
    if row is None:
        return False
    return row.slot == capability_id


@dataclass(frozen=True, slots=True, init=False)
class SensorCandidate:
    """Validated Sensor subset; Zone/Topology authenticity and downstream staging remain."""

    sensors: tuple[SensorDefinition, ...]
    by_id: Mapping[str, SensorDefinition]
    producers: ComposedFactProducers
    semantic_fingerprints: Mapping[str, str]
    value_contracts: Mapping[tuple[str, Location], FactValueContract]

    def __init__(self) -> None:
        raise TypeError("Stage Sensor definitions before composition")


def _sensor_semantic_fingerprint(
    sensor: SensorDefinition,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
    *,
    solar_observer_fingerprint: str | None = None,
) -> str:
    """Hash the resolved read and fact semantics once during staging."""
    binding = sensor.sensor_input.read.binding
    if type(binding) is AttributeReadBinding:
        read: object = ("attribute", binding.entity_id, binding.attribute)
    elif type(binding) is CalendarWindowReadBinding:
        read = ("calendar_windows", binding.entity_id)
    else:
        read = ("state", binding.entity_id)
    interpretation = sensor.sensor_input.interpretation
    if type(interpretation) is MappingInterpretation:
        mapping = tuple(
            sorted((raw, prepared.value) for raw, prepared in interpretation.mapping.items())
        )
        default = interpretation.default
        default_projection = (
            ("value", default.value) if type(default) is PreparedPayload else ("absent",)
        )
        interpreted: object = (
            "mapping",
            mapping,
            default_projection,
        )
    elif type(interpretation) is CalendarInterpretation:
        classifier = interpretation.classifier
        interpreted = (
            "calendar",
            tuple(sorted(classifier._normalized_keywords.items())),
            classifier.priority_order,
        )
    elif type(interpretation) is BucketInterpretation:
        interpreted = (
            "bucket",
            tuple((bucket.label, bucket.upper_bound) for bucket in interpretation.buckets),
        )
    elif type(interpretation) is NumericInterpretation:
        interpreted = ("numeric",)
    else:
        interpreted = ("person_state",)
    contract = sensor.sensor_input.unit_contract
    units: object = None
    if contract is not None:
        ref = contract.conversion_ref
        units = (
            contract.source_unit,
            contract.canonical_unit,
            contract.source_unit_authority,
            (ref.conversion_id, ref.version) if ref is not None else None,
        )
    where = sensor.where
    if where.scope == "casa":
        covered = rooms.room_ids
    elif where.scope == "room":
        assert where.room_id is not None
        covered = frozenset({where.room_id})
    elif where.scope == "rooms":
        assert where.room_ids is not None
        covered = where.room_ids
    else:
        assert where.zone_id is not None
        covered = zones.by_id[where.zone_id].room_ids
    projection: tuple[object, ...] = (
        sensor.sensor_id,
        sensor.fact_type,
        where.key,
        tuple(sorted(covered)),
        read,
        interpreted,
        units,
        sensor.sensor_input.expected_unit,
        sensor.related_opening_id,
        sensor.max_source_age.seconds if sensor.max_source_age is not None else None,
        sensor.numeric_bounds,
        sensor.expected_device_class,
        sensor.expected_state_class,
        sensor.reliability,
        sensor.physical_evidence_admission,
        sensor.correlation_group,
    )
    if sensor.physical_evidence_vacancy is not None:
        projection = (*projection, sensor.physical_evidence_vacancy)
    if solar_observer_fingerprint is not None:
        projection = (*projection, ("ha_observer_location", solar_observer_fingerprint))
    return sha256(canonical_json_bytes(projection)).hexdigest()


def _physical_evidence(sensor: SensorDefinition, *, core_person: bool) -> None:
    parts = sensor.fact_type.split(".")
    if len(parts) >= 2 and parts[:2] == ["presence", "evidence"]:
        raise StagingFailure(
            "unsupported", "/fact_type", "Household person evidence is core-derived"
        )
    reserved = len(parts) >= 2 and parts[:2] == ["occupancy", "evidence"]
    if not reserved:
        if sensor.physical_evidence_vacancy is not None:
            raise StagingFailure(
                "invalid_value",
                "/physical_evidence_vacancy",
                "Non-evidence Sensor cannot declare physical evidence vacancy",
            )
        if sensor.physical_evidence_admission is not None or sensor.correlation_group is not None:
            raise StagingFailure(
                "invalid_value",
                "/physical_evidence_admission"
                if sensor.physical_evidence_admission is not None
                else "/correlation_group",
                "Non-evidence Sensor cannot declare physical evidence policy",
            )
        return
    if len(parts) != 4 or parts[3] != sensor.sensor_id or "." in sensor.sensor_id:
        raise StagingFailure(
            "invalid_value",
            "/fact_type",
            "Physical evidence namespace must end in the stable Sensor id",
        )
    if sensor.where.scope not in ("room", "casa"):
        raise StagingFailure(
            "invalid_value", "/where", "Physical evidence has the wrong Location scope"
        )
    if parts[2] == "person":
        if not core_person:
            raise StagingFailure("unsupported", "/fact_type", "HA Person evidence is core-derived")
    elif core_person:
        raise StagingFailure(
            "invalid_value",
            "/fact_type",
            "Core Person Sensor has the wrong evidence namespace",
        )
    elif (
        sensor.where.scope == "casa" and type(sensor.sensor_input.read.binding) is StateReadBinding
    ):
        entity_id = sensor.sensor_input.read.binding.entity_id
        if entity_id.startswith(("person.", "device_tracker.")):
            raise StagingFailure(
                "unsupported",
                "/entity_id",
                "Casa physical evidence cannot read an identity tracker",
            )
    if sensor.physical_evidence_admission not in ("immediate", "corroborating"):
        raise StagingFailure(
            "required",
            "/physical_evidence_admission",
            "Physical evidence needs explicit admission",
        )
    if sensor.physical_evidence_vacancy not in ("required", "sufficient"):
        raise StagingFailure(
            "invalid_value",
            "/physical_evidence_vacancy",
            "Unknown physical evidence vacancy",
        )
    if sensor.correlation_group is None:
        raise StagingFailure(
            "required",
            "/correlation_group",
            "Physical evidence correlation group must be nonempty",
        )
    _identifier(
        sensor.correlation_group,
        "Physical evidence correlation group",
        "/correlation_group",
    )


def stage_sensor_candidates(
    sensors: tuple[SensorDefinition, ...],
    *,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
    topology: StagedTopology,
    person_plan: "PersonProducerPlan | None" = None,
    core_solar_sensors: tuple[SensorDefinition, SensorDefinition] | None = None,
    solar_observer_fingerprint: str | None = None,
) -> SensorCandidate:
    from .person_producers import PersonProducerPlan

    if person_plan is not None and type(person_plan) is not PersonProducerPlan:
        raise StagingFailure(
            "invalid_type", None, "Core Person Sensors need a derived producer plan"
        )
    core_sensors = person_plan.sensors if person_plan is not None else ()
    if core_solar_sensors is None:
        if solar_observer_fingerprint is not None:
            raise StagingFailure(
                "conflict", None, "Solar observer fingerprint needs core Sun Sensors"
            )
        solar_sensors: tuple[SensorDefinition, ...] = ()
    else:
        if (
            type(core_solar_sensors) is not tuple
            or len(core_solar_sensors) != 2
            or tuple(sensor.sensor_id for sensor in core_solar_sensors)
            != ("solar_elevation", "solar_azimuth")
        ):
            raise StagingFailure(
                "invalid_value", None, "Core Sun Sensors need the exact reserved pair"
            )
        if (
            type(solar_observer_fingerprint) is not str
            or len(solar_observer_fingerprint) != 64
            or any(character not in "0123456789abcdef" for character in solar_observer_fingerprint)
        ):
            raise StagingFailure(
                "invalid_value",
                None,
                "Core Sun Sensors need an HA observer-location SHA-256 fingerprint",
            )
        solar_sensors = core_solar_sensors
    sensors = (*sensors, *core_sensors, *solar_sensors)
    if zones.rooms is not rooms or topology.rooms is not rooms:
        raise StagingFailure(
            "conflict", None, "Sensor spatial candidates must share one Room inventory"
        )
    by_id: dict[str, SensorDefinition] = {}
    seen_paths: set[ReadBinding] = set()
    name_keys: set[tuple[Location, str]] = set()
    claims: list[StaticStateClaim] = []
    value_contracts: dict[tuple[str, Location], FactValueContract] = {}
    power_evidence_seen = False
    alarm_seen = False
    for sensor in sensors:

        def sensor_failure(
            code: StagingErrorCode, path: str | None, message: str
        ) -> StagingFailure:
            return StagingFailure(code, path, message).bind("layer2", "sensor", sensor.sensor_id)

        try:
            sensor.__post_init__()
        except StagingFailure as failure:
            raise failure.bind("layer2", "sensor", sensor.sensor_id) from failure
        if sensor.fact_type == "presence.household":
            raise sensor_failure("unsupported", "/fact_type", "Household presence is core-derived")
        if sensor.fact_type == "security.alarm_mode":
            if alarm_seen:
                raise sensor_failure(
                    "duplicate", "/fact_type", "Generation permits one alarm Sensor"
                )
            alarm_seen = True
        if sensor.recovery_observation == "power_evidence":
            if power_evidence_seen:
                raise sensor_failure(
                    "duplicate",
                    "/recovery_observation",
                    "Generation permits one power-evidence Sensor",
                )
            power_evidence_seen = True
        if sensor.sensor_id in by_id:
            raise sensor_failure("duplicate", "/sensor_id", "Duplicate Sensor id")
        read_path = sensor.sensor_input.read.binding
        if read_path in seen_paths:
            raise sensor_failure("duplicate", "/entity_id", "Duplicate Sensor read path")
        seen_paths.add(read_path)
        core_person = any(sensor is generated for generated in core_sensors)
        if (
            type(sensor.sensor_input.interpretation) is PersonStateInterpretation
            and not core_person
        ):
            raise sensor_failure(
                "unsupported", "/mapping", "Person state interpretation is core-derived"
            )
        try:
            _physical_evidence(sensor, core_person=core_person)
        except StagingFailure as failure:
            raise failure.bind("layer2", "sensor", sensor.sensor_id) from failure
        if sensor.where.scope == "room" and sensor.where.room_id not in rooms.room_ids:
            raise sensor_failure(
                "unknown_reference", "/where/room_id", "Producer room is not registered"
            )
        if (
            sensor.where.scope == "rooms"
            and sensor.where.room_ids is not None
            and not sensor.where.room_ids.issubset(rooms.room_ids)
        ):
            raise sensor_failure(
                "unknown_reference", "/where/room_ids", "Sensor Rooms are not staged"
            )
        if sensor.where.scope == "zone" and sensor.where.zone_id not in zones.zone_ids:
            raise sensor_failure(
                "unknown_reference", "/where/zone_id", "Producer zone is not registered"
            )
        try:
            value_contract = derive_sensor_value_contract(sensor.sensor_input)
            validate_fixed_casa_boolean_claim_contract(
                sensor.fact_type, value_contract, "/mapping", where=sensor.where
            )
            validate_alarm_mode_sensor_contract(sensor, value_contract)
            validate_cooking_heat_source_contract(
                sensor.fact_type,
                sensor.sensor_id,
                sensor.where,
                value_contract,
                paths=("/fact_type", "/where", "/mapping"),
            )
        except StagingFailure as failure:
            raise failure.bind("layer2", "sensor", sensor.sensor_id) from failure
        if sensor.related_opening_id is not None:
            matched_opening = topology.by_opening_id.get(sensor.related_opening_id)
            if matched_opening is None:
                raise sensor_failure(
                    "unknown_reference",
                    "/related_opening_id",
                    "Related Opening is not registered",
                )
            if matched_opening.type == "passage":
                raise sensor_failure(
                    "invalid_value",
                    "/related_opening_id",
                    "A passage has no state to observe",
                )
            if sensor.where != Location("room", room_id=matched_opening.room_id):
                raise sensor_failure(
                    "conflict",
                    "/related_opening_id",
                    "Related Opening must belong to the Sensor room",
                )
        if sensor.display_name is not None:
            key = (
                sensor.where,
                presentation_name_key(sensor.display_name, explicit=True),
            )
            if key in name_keys:
                raise sensor_failure(
                    "duplicate",
                    "/display_name",
                    "Duplicate Sensor display name within Location",
                )
            name_keys.add(key)
        by_id[sensor.sensor_id] = sensor
        claims.append(StaticStateClaim(sensor.fact_type, sensor.where, _SENSOR_OWNER))
        value_contracts[(sensor.fact_type, sensor.where)] = value_contract
    type_claims = tuple(
        FactTypeClaim(fact_type, _SENSOR_OWNER, "state")
        for fact_type in sorted({sensor.fact_type for sensor in sensors})
    )
    producers = compose_fact_producers(
        type_claims=type_claims,
        state_claims=tuple(claims),
        room_ids=rooms.room_ids,
        zone_ids=zones.zone_ids,
    )
    result = object.__new__(SensorCandidate)
    object.__setattr__(result, "sensors", sensors)
    object.__setattr__(result, "by_id", MappingProxyType(by_id))
    object.__setattr__(result, "producers", producers)
    object.__setattr__(
        result,
        "semantic_fingerprints",
        MappingProxyType(
            {
                sensor.sensor_id: _sensor_semantic_fingerprint(
                    sensor,
                    rooms,
                    zones,
                    solar_observer_fingerprint=(
                        solar_observer_fingerprint
                        if any(sensor is core for core in solar_sensors)
                        else None
                    ),
                )
                for sensor in sensors
            }
        ),
    )
    object.__setattr__(
        result,
        "value_contracts",
        MappingProxyType(value_contracts),
    )
    return result
