"""Core-derived Person Sensors and household presence Fusion rule."""

from dataclasses import dataclass
from re import fullmatch

from ..contracts.location import Location
from ..contracts.timing import Window
from .fusion_staging import FactRef, FusionRule, Stability, WeightedQuorumStrategy
from .person_staging import StagedPersonInventory
from .person_state_interpretation import PersonStateInterpretation
from .read_binding_inventory import StagedSensorRead, StateReadBinding
from .sensor_input_staging import stage_sensor_input
from .sensor_staging import SensorDefinition


@dataclass(frozen=True, slots=True)
class HAPersonSource:
    """Snapshot fields read from HA at candidate staging, keyed by registry id."""

    ha_person_id: str
    entity_id: str
    device_tracker_count: int

    def __post_init__(self) -> None:
        if type(self.ha_person_id) is not str or not self.ha_person_id or "." in self.ha_person_id:
            raise ValueError("HA person source needs an unsuffixed stable registry id")
        if (
            type(self.entity_id) is not str
            or fullmatch(r"person\.[a-z0-9_]+", self.entity_id) is None
        ):
            raise ValueError("HA person source needs a person.* entity id")
        if type(self.device_tracker_count) is not int or self.device_tracker_count < 0:
            raise ValueError("HA person tracker count must be nonnegative")


@dataclass(frozen=True, slots=True, init=False)
class PersonProducerPlan:
    sensors: tuple[SensorDefinition, ...]
    household_rule: FusionRule | None
    untracked_resident_ids: tuple[str, ...]

    def __init__(self) -> None:
        raise TypeError("Derive Person producers from staged HA snapshots")


def derive_person_producers(
    persons: StagedPersonInventory, sources: tuple[HAPersonSource, ...]
) -> PersonProducerPlan:
    if type(persons) is not StagedPersonInventory or type(sources) is not tuple:
        raise TypeError("Person producers need staged classifications and an immutable HA snapshot")
    by_id: dict[str, HAPersonSource] = {}
    entity_ids: set[str] = set()
    for source in sources:
        if type(source) is not HAPersonSource:
            raise TypeError("Person source snapshot needs concrete entries")
        source.__post_init__()
        if source.ha_person_id in by_id or source.entity_id in entity_ids:
            raise ValueError("HA person source snapshot has a duplicate id or read path")
        by_id[source.ha_person_id] = source
        entity_ids.add(source.entity_id)
    sensors: list[SensorDefinition] = []
    tracked_refs: list[FactRef] = []
    untracked: list[str] = []
    casa = Location("casa")
    for person in persons.persons:
        person_source = by_id.get(person.ha_person_id)
        if person_source is None:
            raise ValueError("Classified Person is absent from the HA source snapshot")
        sensor_input = stage_sensor_input(
            StagedSensorRead(person.ha_person_id, StateReadBinding(person_source.entity_id)),
            PersonStateInterpretation(),
        )
        fact_type = f"occupancy.evidence.person.{person.ha_person_id}"
        sensors.append(
            SensorDefinition(
                sensor_input,
                casa,
                fact_type,
                physical_evidence_admission="corroborating",
                correlation_group=f"person.{person.ha_person_id}",
            )
        )
        if person.household_role == "resident":
            if person_source.device_tracker_count:
                tracked_refs.append(FactRef(fact_type, casa))
            else:
                untracked.append(person.ha_person_id)
    rule = None
    if tracked_refs:
        rule = FusionRule(
            "presence.household",
            tuple(tracked_refs),
            WeightedQuorumStrategy(
                {}, threshold=1.0, min_available_weight=float(len(tracked_refs))
            ),
            "presence.household",
            casa,
            Stability(Window(120), Window(600), Window(300)),
        )
    result = object.__new__(PersonProducerPlan)
    object.__setattr__(result, "sensors", tuple(sensors))
    object.__setattr__(result, "household_rule", rule)
    object.__setattr__(result, "untracked_resident_ids", tuple(untracked))
    return result
