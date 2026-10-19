"""Immutable Layer-2 read paths prepared by a candidate registry generation."""

from dataclasses import dataclass
from re import fullmatch
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import freeze_persisted_projection


def _identifier(value: str, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class StateReadBinding:
    entity_id: str
    source: Literal["state"] = "state"

    def __post_init__(self) -> None:
        _identifier(self.entity_id, "State entity id")
        if self.source != "state":
            raise ValueError("State binding has the wrong source")


@dataclass(frozen=True, slots=True)
class AttributeReadBinding:
    entity_id: str
    attribute: str
    source: Literal["attribute"] = "attribute"

    def __post_init__(self) -> None:
        _identifier(self.entity_id, "Attribute entity id")
        _identifier(self.attribute, "Attribute name")
        if self.source != "attribute":
            raise ValueError("Attribute binding has the wrong source")


@dataclass(frozen=True, slots=True)
class CalendarWindowReadBinding:
    entity_id: str
    source: Literal["calendar_windows"] = "calendar_windows"

    def __post_init__(self) -> None:
        _identifier(self.entity_id, "Calendar entity id")
        if fullmatch(r"calendar\.[a-z0-9_]+", self.entity_id) is None:
            raise ValueError("Calendar binding requires a calendar.* entity")
        if self.source != "calendar_windows":
            raise ValueError("Calendar binding has the wrong source")


type ReadBinding = StateReadBinding | AttributeReadBinding | CalendarWindowReadBinding


@dataclass(frozen=True, slots=True)
class StagedSensorRead:
    """One Sensor's stable identity and its exact staged HA read path."""

    sensor_id: str
    binding: ReadBinding

    def __post_init__(self) -> None:
        _identifier(self.sensor_id, "Sensor id")
        if type(self.binding) not in (
            StateReadBinding,
            AttributeReadBinding,
            CalendarWindowReadBinding,
        ):
            raise TypeError("Sensor requires a concrete read binding")
        self.binding.__post_init__()


@dataclass(frozen=True, slots=True)
class StagedReadBindingInventory:
    """Candidate snapshot; activation and complete Sensor staging belong to Layer 2.

    Multiple Sensors may read the same HA entity. Membership is by sensor_id,
    since each Sensor has its own availability and interpretation result.
    """

    generation_id: str
    sensors: tuple[StagedSensorRead, ...]

    def __post_init__(self) -> None:
        _identifier(self.generation_id, "Read inventory generation id")
        freeze_persisted_projection({"generation_id": self.generation_id})
        if type(self.sensors) is not tuple:
            raise TypeError("Read inventory requires an immutable tuple")
        seen: set[str] = set()
        for sensor in self.sensors:
            if type(sensor) is not StagedSensorRead:
                raise TypeError("Read inventory requires concrete Sensor reads")
            sensor.__post_init__()
            if sensor.sensor_id in seen:
                raise ValueError("Read inventory has a duplicate Sensor id")
            seen.add(sensor.sensor_id)

    @property
    def binding_ids(self) -> tuple[str, ...]:
        return tuple(sensor.sensor_id for sensor in self.sensors)
