"""Layer-3 state FactSlot resolution from composed producer claims."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.learning_fact_slot import (
    FactSlot,
    ResolvedFactSlot,
    resolve_event_fact_slot,
    resolve_state_fact_slot,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)


def inventory():
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("temperature.indoor", "sensor.temp", "state"),
            FactTypeClaim("motion.episode", "semantic.motion", "event"),
        ),
        state_claims=(
            StaticStateClaim(
                "temperature.indoor", Location("room", room_id="kitchen"), "sensor.temp"
            ),
        ),
        room_ids=frozenset({"kitchen"}),
        zone_ids=frozenset({"downstairs"}),
    )


def resolve(slot, *, room_ids=frozenset({"kitchen"}), zone_ids=frozenset({"downstairs"})):
    return resolve_state_fact_slot(slot, inventory(), room_ids=room_ids, zone_ids=zone_ids)


@pytest.mark.parametrize("fact_type", ["security.alarm_mode", "security.lock"])
@pytest.mark.parametrize("resolver", [resolve_state_fact_slot, resolve_event_fact_slot])
def test_security_fact_slots_are_reserved_for_layer5(fact_type, resolver):
    with pytest.raises(ValueError, match="reserved for Layer-5"):
        resolver(
            FactSlot(fact_type, Location("casa")),
            inventory(),
            room_ids=frozenset({"kitchen"}),
            zone_ids=frozenset({"downstairs"}),
        )


def test_exact_state_slot_resolves_with_owner():
    resolved = resolve(FactSlot("temperature.indoor", Location("room", room_id="kitchen")))
    assert resolved.owner_id == "sensor.temp"
    assert resolved.emission_kind == "state"


def test_resolved_state_slot_cannot_be_fabricated_without_claim_validation():
    slot = FactSlot("temperature.indoor", Location("room", room_id="kitchen"))
    with pytest.raises(TypeError, match="Resolve a FactSlot"):
        ResolvedFactSlot(slot, "unverified.owner")


@pytest.mark.parametrize(
    ("slot", "message"),
    [
        (FactSlot("temperature.indoor", Location("casa")), "exact state producer"),
        (
            FactSlot("temperature.indoor", Location("room", room_id="bedroom")),
            "unknown room",
        ),
        (FactSlot("missing.fact", Location("casa")), "no producer"),
        (FactSlot("motion.episode", Location("room", room_id="kitchen")), "kind"),
        (
            FactSlot("temperature.indoor", Location("zone", zone_id="unknown")),
            "unknown zone",
        ),
        (
            FactSlot(
                "temperature.indoor",
                Location("rooms", room_ids=frozenset({"kitchen", "bedroom"})),
            ),
            "unknown rooms",
        ),
    ],
)
def test_rejects_missing_wrong_kind_or_location(slot, message):
    with pytest.raises(ValueError, match=message):
        resolve(slot)


def test_registered_location_alone_does_not_create_state_producer():
    with pytest.raises(ValueError, match="exact state producer"):
        resolve(
            FactSlot("temperature.indoor", Location("room", room_id="bedroom")),
            room_ids=frozenset({"kitchen", "bedroom"}),
        )


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
def test_unclaimed_state_location_never_resolves(room_id):
    if room_id == "kitchen":
        return
    with pytest.raises(ValueError, match="exact state producer"):
        resolve(
            FactSlot("temperature.indoor", Location("room", room_id=room_id)),
            room_ids=frozenset({"kitchen", room_id}),
        )
