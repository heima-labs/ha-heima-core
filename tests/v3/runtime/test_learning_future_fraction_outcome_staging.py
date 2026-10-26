"""Layer-3 future state fraction outcome source and qualifying set."""

from types import MappingProxyType

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.fact_consumer_impact import ProducerValueSignature
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_future_fraction_outcome_staging import (
    FutureStateFractionOutcome,
    StagedFutureStateFractionOutcome,
    stage_future_state_fraction_outcome,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
BOOLEAN = FactSlot("occupancy.physical", ROOM)
CATEGORICAL = FactSlot("room.mode", ROOM)
NUMERIC = FactSlot("temperature.indoor", ROOM)
EVENT = FactSlot("motion.episode", ROOM)


def _producers():
    claims = (
        (BOOLEAN, "boolean", FactValueContract("boolean")),
        (CATEGORICAL, "categorical", FactValueContract("categorical", ("away", "home"))),
        (NUMERIC, "numeric", FactValueContract("numeric", canonical_unit="°C")),
    )
    composed = compose_fact_producers(
        type_claims=tuple(
            FactTypeClaim(slot.fact_type, kind, "state") for slot, kind, _contract in claims
        )
        + (FactTypeClaim(EVENT.fact_type, "event", "event"),),
        state_claims=tuple(
            StaticStateClaim(slot.fact_type, slot.where, kind) for slot, kind, _contract in claims
        ),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )
    signatures = MappingProxyType(
        {
            (slot.fact_type, slot.where): ProducerValueSignature(contract, "f" * 64)
            for slot, _kind, contract in claims
        }
    )
    return composed, signatures


def _stage(source=BOOLEAN, values=(True,), horizon=Window(300), *, signatures=None):
    composed, defaults = _producers()
    return stage_future_state_fraction_outcome(
        FutureStateFractionOutcome(source, horizon, values),
        composed,
        defaults if signatures is None else signatures,
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )


def test_boolean_and_categorical_subsets_stage_in_canonical_order():
    boolean = _stage(values=(True, False))
    assert boolean.qualifying_values == (False, True)
    assert boolean.source.source == BOOLEAN
    categorical = _stage(CATEGORICAL, ("home", "away"))
    assert categorical.qualifying_values == ("away", "home")
    assert categorical.value_contract.kind == "categorical"


@pytest.mark.parametrize(
    ("source", "values", "message"),
    [
        (EVENT, (True,), "kind"),
        (NUMERIC, (20,), "vocabulary"),
        (BOOLEAN, (), "nonempty"),
        (BOOLEAN, (True, True), "duplicate"),
        (BOOLEAN, (1,), "boolean"),
        (CATEGORICAL, ("visitor",), "registered"),
        (CATEGORICAL, (True,), "categorical"),
        (FactSlot("occupancy.physical", Location("casa")), (True,), "exact state"),
    ],
)
def test_invalid_claim_or_qualifying_values_reject(source, values, message):
    with pytest.raises((TypeError, ValueError), match=message):
        _stage(source, values)


def test_missing_contract_and_invalid_horizon_reject():
    with pytest.raises(ValueError, match="value contract"):
        _stage(signatures=MappingProxyType({}))
    with pytest.raises(TypeError, match="Window"):
        _stage(horizon=300)
    invalid = Window(300)
    object.__setattr__(invalid, "seconds", 0)
    with pytest.raises(ValueError, match="positive"):
        _stage(horizon=invalid)


def test_staged_result_cannot_bypass_source_validation():
    staged = _stage()
    with pytest.raises(TypeError, match="Stage a future fraction outcome"):
        StagedFutureStateFractionOutcome(staged.declaration, staged.source, (True,))


@settings(max_examples=30)
@given(st.floats(min_value=0.001, max_value=1_000_000, allow_nan=False, allow_infinity=False))
def test_property_positive_horizon_retains_boolean_subset(seconds):
    staged = _stage(horizon=Window(seconds))
    assert staged.declaration.horizon.seconds == seconds
    assert staged.qualifying_values == (True,)
