"""CA4-153 non-Formula Fusion contract rules over resolved input contracts."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FormulaStrategy,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)
from custom_components.heima.v3.runtime.fusion_value_contract import (
    resolve_nonformula_value_contract,
)

BOOLEAN = FactValueContract("boolean")
PRESENT = FactValueContract("categorical", ("absent", "present"))
ACTIVE = FactValueContract("categorical", ("active", "idle"))
CELSIUS = FactValueContract("numeric", canonical_unit="°C")
PERCENT = FactValueContract("numeric", canonical_unit="%")


@pytest.mark.parametrize("contract", [BOOLEAN, PRESENT, CELSIUS])
def test_direct_inherits_exact_single_input_contract(contract):
    assert resolve_nonformula_value_contract(DirectStrategy(), (contract,)) is contract
    with pytest.raises(ValueError, match="one input"):
        resolve_nonformula_value_contract(DirectStrategy(), (contract, contract))


@pytest.mark.parametrize("contract", [BOOLEAN, PRESENT, CELSIUS])
def test_precedence_requires_equal_contracts_and_inherits_them(contract):
    assert resolve_nonformula_value_contract(PrecedenceStrategy(), (contract, contract)) is contract


@pytest.mark.parametrize("left, right", [(BOOLEAN, CELSIUS), (PRESENT, ACTIVE), (CELSIUS, PERCENT)])
def test_precedence_rejects_mixed_kind_vocabulary_or_unit(left, right):
    with pytest.raises(ValueError, match="common input"):
        resolve_nonformula_value_contract(PrecedenceStrategy(), (left, right))


@pytest.mark.parametrize("strategy", [WeightedQuorumStrategy({}), UnanimityStrategy(1)])
def test_boolean_vote_requires_boolean_inputs(strategy):
    assert resolve_nonformula_value_contract(strategy, (BOOLEAN, BOOLEAN)) == BOOLEAN
    with pytest.raises(ValueError, match="boolean input"):
        resolve_nonformula_value_contract(strategy, (BOOLEAN, PRESENT))


def test_formula_and_empty_inputs_do_not_use_nonformula_resolver():
    with pytest.raises(ValueError, match="core validator"):
        resolve_nonformula_value_contract(FormulaStrategy("core.test"), (BOOLEAN,))
    with pytest.raises(ValueError, match="ordered input"):
        resolve_nonformula_value_contract(PrecedenceStrategy(), ())


@given(
    st.sampled_from([BOOLEAN, PRESENT, ACTIVE, CELSIUS, PERCENT]),
    st.integers(min_value=1, max_value=8),
)
@settings(max_examples=20)
def test_property_precedence_is_identity_for_identical_inputs(contract, count):
    assert resolve_nonformula_value_contract(PrecedenceStrategy(), (contract,) * count) is contract
