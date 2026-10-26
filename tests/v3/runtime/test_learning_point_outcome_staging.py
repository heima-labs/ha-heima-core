"""Layer-3 PointOutcome source and horizon staging prerequisite."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_point_outcome_staging import (
    PointOutcome,
    StagedPointOutcome,
    stage_point_outcome,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = FactSlot("temperature.indoor", ROOM)
EVENT = FactSlot("motion.episode", ROOM)


def _producers():
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("temperature.indoor", "sensor.temp", "state"),
            FactTypeClaim("motion.episode", "semantic.motion", "event"),
        ),
        state_claims=(StaticStateClaim("temperature.indoor", ROOM, "sensor.temp"),),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )


def _stage(outcome):
    return stage_point_outcome(
        outcome,
        _producers(),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )


@pytest.mark.parametrize("horizon", [None, Window(0.001), Window(86_400)])
def test_point_outcome_stages_exact_state_source_and_horizon(horizon):
    outcome = PointOutcome(STATE, horizon)
    staged = _stage(outcome)
    assert staged.declaration is outcome
    assert staged.source.source == STATE
    assert staged.source.owner_id == "sensor.temp"


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (EVENT, "kind"),
        (FactSlot("temperature.indoor", Location("casa")), "exact state"),
        (FactSlot("humidity.indoor", ROOM), "no producer"),
    ],
)
def test_point_outcome_rejects_non_state_or_non_exact_claim(source, message):
    with pytest.raises(ValueError, match=message):
        _stage(PointOutcome(source, None))


@pytest.mark.parametrize("horizon", [0, 300, True, "300", object()])
def test_point_outcome_requires_window_type_or_none(horizon):
    with pytest.raises(TypeError, match="Window"):
        _stage(PointOutcome(STATE, horizon))


def test_point_outcome_revalidates_mutated_window():
    invalid = Window(300)
    object.__setattr__(invalid, "seconds", 0)
    with pytest.raises(ValueError, match="positive"):
        _stage(PointOutcome(STATE, invalid))


def test_staged_outcome_cannot_bypass_resolution():
    resolved = _stage(PointOutcome(STATE, None)).source
    with pytest.raises(TypeError, match="Stage a point outcome"):
        StagedPointOutcome(PointOutcome(EVENT, None), resolved)


def test_wrong_declaration_and_inventory_types_reject():
    with pytest.raises(TypeError, match="PointOutcome"):
        _stage(STATE)
    with pytest.raises(TypeError, match="frozen room and zone inventories"):
        stage_point_outcome(
            PointOutcome(STATE, None),
            _producers(),
            room_ids={"kitchen"},
            zone_ids=frozenset(),
        )


@settings(max_examples=30, derandomize=True)
@given(st.floats(min_value=0.001, max_value=1_000_000, allow_nan=False, allow_infinity=False))
def test_property_positive_horizons_preserve_exact_source(seconds):
    horizon = Window(seconds)
    staged = _stage(PointOutcome(STATE, horizon))
    assert staged.declaration.horizon is horizon
    assert staged.source.source == STATE
