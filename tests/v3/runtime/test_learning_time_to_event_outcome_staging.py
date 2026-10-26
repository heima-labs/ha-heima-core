"""Layer-3 time-to-event outcome requires an exact declared event stream."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_time_to_event_outcome_staging import (
    StagedTimeToEventOutcome,
    TimeToEventOutcome,
    stage_time_to_event_outcome,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="living")
OTHER = Location("room", room_id="bed")
EVENT = FactSlot("motion.arrived", ROOM)


def _producers(*, exact=True):
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("motion.arrived", "motion.owner", "event"),
            FactTypeClaim("room.occupied", "state.owner", "state"),
        ),
        state_claims=(StaticStateClaim("room.occupied", ROOM, "state.owner"),),
        event_declarations=(EventProducerDeclaration(EVENT.fact_type, ROOM, "motion.owner"),)
        if exact
        else (),
        room_ids=frozenset(("living", "bed")),
        zone_ids=frozenset(),
    )


def _stage(source=EVENT, horizon=Window(300), values=None, *, exact=True):
    return stage_time_to_event_outcome(
        TimeToEventOutcome(source, horizon, values),
        _producers(exact=exact),
        room_ids=frozenset(("living", "bed")),
        zone_ids=frozenset(),
    )


def test_exact_event_with_positive_horizon_and_optional_filter_stages():
    unfiltered = _stage()
    assert unfiltered.source.source == EVENT
    assert unfiltered.source.owner_id == "motion.owner"
    assert unfiltered.values is None
    filtered = _stage(values=("home", True))
    assert filtered.values == ("home", True)


@pytest.mark.parametrize(
    ("source", "exact", "message"),
    [
        (EVENT, False, "exact event"),
        (FactSlot(EVENT.fact_type, OTHER), True, "exact event"),
        (FactSlot("room.occupied", ROOM), True, "kind"),
        (FactSlot("unknown.arrived", ROOM), True, "no producer"),
    ],
)
def test_type_claim_or_registered_room_alone_does_not_prove_event_stream(source, exact, message):
    with pytest.raises(ValueError, match=message):
        _stage(source, exact=exact)


@pytest.mark.parametrize("invalid", (None, 300, True, "300"))
def test_horizon_requires_positive_window(invalid):
    with pytest.raises(TypeError, match="Window"):
        _stage(horizon=invalid)
    window = Window(300)
    object.__setattr__(window, "seconds", 0)
    with pytest.raises(ValueError, match="positive"):
        _stage(horizon=window)


def test_filter_detaches_mutable_evidence_and_invalid_values_reject():
    source = {"kind": ["home"]}
    staged = _stage(values=(source,))
    source["kind"].append("changed")
    assert staged.values[0]["kind"] == ("home",)
    with pytest.raises(TypeError, match="tuple"):
        _stage(values=["home"])
    with pytest.raises(ValueError, match="EvidenceValue"):
        _stage(values=(object(),))


def test_staged_result_cannot_bypass_exact_source_resolution():
    with pytest.raises(TypeError, match="Stage a time-to-event outcome"):
        StagedTimeToEventOutcome(TimeToEventOutcome(EVENT, Window(300)), None, None)


@settings(max_examples=30)
@given(st.floats(min_value=0.001, max_value=86_400, allow_nan=False, allow_infinity=False))
def test_property_positive_horizon_retains_exact_event_source(seconds):
    staged = _stage(horizon=Window(seconds))
    assert staged.declaration.horizon.seconds == seconds
    assert staged.source.source == EVENT
