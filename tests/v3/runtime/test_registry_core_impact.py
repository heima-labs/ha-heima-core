"""CA4-158 core household producers in the staged Layer-2 impact path."""

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
)
from custom_components.heima.v3.runtime.fact_consumer_impact import FactConsumerBinding
from custom_components.heima.v3.runtime.fact_consumer_inventory import (
    aggregate_fact_consumer_impacts,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.registry_impact import (
    compare_layer2_candidates,
    plan_layer2_cutover,
)
from custom_components.heima.v3.runtime.registry_producer_signatures import (
    registry_producer_signatures,
)
from custom_components.heima.v3.runtime.room_staging import Room
from tests.v3.support.room_builders import stage_test_registry_candidate

HOUSE = Location("casa")


def _stage(*, guest_keywords=("ospiti",), guest_rooms=("living",), tracked=False):
    definitions = RegistryDefinitions(
        rooms=(Room("living", "living", "Living", 0),),
        zones=(),
        zone_roles=(),
        openings=(),
        persons=(Person("resident", "resident", None),) if tracked else (),
        sensors=(),
        fusions=(),
        actuators=(),
        declared_context_sources=(
            DeclaredContextCalendarSource(
                "household.guest_stay", ("calendar.home",), guest_keywords
            ),
        ),
        guest_stay_defaults=GuestStayDefaults(guest_rooms),
    )
    snapshot = RegistryHASnapshot(
        {},
        (HAPersonSource("resident", "person.resident", 1),) if tracked else (),
        frozenset(),
        frozenset({"calendar.home"}),
        {},
    )
    return stage_test_registry_candidate("g1", definitions, snapshot, core_channel_bindings=())


def test_core_claim_signatures_are_available_to_exact_consumers():
    candidate = _stage()
    signatures = registry_producer_signatures(candidate)
    assert {record.core_producer_id for record in candidate.core_household_records} == {
        "layer2.household.guest_stay",
        "layer2.household.planned_absence",
        "layer2.presence_household.untracked",
        "layer2.casa_occupancy.no_input",
    }
    assert {key for key in signatures if key[1] == HOUSE} == {
        ("household.guest_stay", HOUSE),
        ("household.planned_absence", HOUSE),
        ("presence.household", HOUSE),
        ("occupancy.physical", HOUSE),
    }


def test_guest_configuration_change_impacts_only_its_core_producer():
    active = _stage()
    changed = _stage(guest_keywords=("ospiti", "visita"))
    impact = compare_layer2_candidates(active, changed)
    assert impact.directly_impacted == frozenset({("core", "layer2.household.guest_stay")})
    assert impact.force_rewrite_keys == frozenset(
        {state_identity_key("household.guest_stay", HOUSE)}
    )
    assert (
        plan_layer2_cutover(
            active,
            changed,
            previous_state_claims=active.producers.state_claims,
            candidate_state_claims=changed.producers.state_claims,
        ).terminal_unavailable_keys
        == frozenset()
    )
    assert (
        registry_producer_signatures(active)[("household.planned_absence", HOUSE)]
        == (registry_producer_signatures(changed)[("household.planned_absence", HOUSE)])
    )
    source = ("household.guest_stay", HOUSE)
    old = registry_producer_signatures(active)
    entries = aggregate_fact_consumer_impacts(
        (FactConsumerBinding("layer5", "plan.guest", source, old[source].value_contract),),
        old,
        registry_producer_signatures(changed),
    )
    assert len(entries) == 1
    assert entries[0].classification == "semantic_only"


def test_guest_room_defaults_change_only_guest_core_signature():
    active = _stage()
    changed = _stage(guest_rooms=())
    impact = compare_layer2_candidates(active, changed)
    assert impact.directly_impacted == frozenset({("core", "layer2.household.guest_stay")})


def test_first_tracked_resident_replaces_fixed_presence_producer():
    active = _stage()
    tracked = _stage(tracked=True)
    impact = compare_layer2_candidates(active, tracked)
    assert ("core", "layer2.presence_household.untracked") in impact.directly_impacted
    assert ("fusion", "presence.household") in impact.directly_impacted
    assert (
        state_identity_key("presence.household", HOUSE)
        not in plan_layer2_cutover(
            active,
            tracked,
            previous_state_claims=active.producers.state_claims,
            candidate_state_claims=tracked.producers.state_claims,
        ).terminal_unavailable_keys
    )
