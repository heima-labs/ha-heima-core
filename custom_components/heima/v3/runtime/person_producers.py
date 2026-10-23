"""Core-derived Person Sensors and household presence Fusion rule."""

from dataclasses import dataclass
from re import fullmatch
from typing import Literal

from ..contracts.house_facts import FactBuildResult
from ..contracts.instants import EvidenceInstant
from ..contracts.location import Location
from ..contracts.timing import Window
from .fusion_staging import FactRef, FusionRule, Stability, WeightedQuorumStrategy
from .person_staging import StagedPersonInventory
from .person_state_interpretation import PersonStateInterpretation
from .producer_staging import StaticStateClaim
from .read_binding_inventory import StagedSensorRead, StateReadBinding
from .sensor_input_staging import stage_sensor_input
from .sensor_staging import SensorDefinition
from .state_producers import FixedSourceStateProducer, PreparedStateProducerGeneration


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
    initial_unavailable_claim: StaticStateClaim | None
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
    object.__setattr__(
        result,
        "initial_unavailable_claim",
        StaticStateClaim("presence.household", casa, "layer2.registry") if rule is None else None,
    )
    object.__setattr__(result, "untracked_resident_ids", tuple(untracked))
    return result


@dataclass(frozen=True, slots=True)
class InitialUnavailablePresence:
    built: FactBuildResult
    diagnostic: Literal["no_tracked_resident"] = "no_tracked_resident"


def build_initial_unavailable_presence(
    plan: PersonProducerPlan,
    producer: FixedSourceStateProducer,
    generation: PreparedStateProducerGeneration,
    *,
    when: EvidenceInstant,
    correlation_id: str,
) -> InitialUnavailablePresence:
    """Build once at activation; the lifecycle owner admits the returned fact."""
    if type(plan) is not PersonProducerPlan or plan.initial_unavailable_claim is None:
        raise ValueError("Initial unavailable presence requires no tracked resident")
    if type(producer) is not FixedSourceStateProducer:
        raise TypeError("Initial unavailable presence needs a fixed core producer")
    if producer.registration.claim != plan.initial_unavailable_claim:
        raise ValueError("Initial unavailable presence producer has the wrong claim")
    source = producer.registration.source
    if source.kind != "system" or source.source_id != "presence.household":
        raise ValueError("Initial unavailable presence needs its system source")
    producer.require_generation(generation)
    return InitialUnavailablePresence(
        producer.build(
            value=None,
            when=when,
            correlation_id=correlation_id,
            confidence=None,
            available=False,
        )
    )
