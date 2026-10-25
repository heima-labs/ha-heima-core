"""CA4-153 non-Formula Fusion contract rules over resolved input contracts."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)
from custom_components.heima.v3.runtime.fusion_value_contract import (
    derive_nonformula_dag_contracts,
    resolve_nonformula_value_contract,
)

BOOLEAN = FactValueContract("boolean")
PRESENT = FactValueContract("categorical", ("absent", "present"))
ACTIVE = FactValueContract("categorical", ("active", "idle"))
CELSIUS = FactValueContract("numeric", canonical_unit="°C")
PERCENT = FactValueContract("numeric", canonical_unit="%")
STRUCTURED = FactValueContract("structured", schema_id="household.guest_stay.v1")
HOUSE = Location("casa")


def _rule(fusion_id, source_type, output_type, strategy=None):
    return FusionRule(
        fusion_id,
        (FactRef(source_type, HOUSE),),
        DirectStrategy() if strategy is None else strategy,
        output_type,
        HOUSE,
    )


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


@pytest.mark.parametrize(
    "strategy",
    [DirectStrategy(), PrecedenceStrategy(), WeightedQuorumStrategy({}), UnanimityStrategy(1)],
)
def test_no_nonformula_strategy_accepts_structured_input(strategy):
    with pytest.raises(ValueError, match="structured input"):
        resolve_nonformula_value_contract(strategy, (STRUCTURED,))


@given(
    st.sampled_from([BOOLEAN, PRESENT, ACTIVE, CELSIUS, PERCENT]),
    st.integers(min_value=1, max_value=8),
)
@settings(max_examples=20)
def test_property_precedence_is_identity_for_identical_inputs(contract, count):
    assert resolve_nonformula_value_contract(PrecedenceStrategy(), (contract,) * count) is contract


def test_dag_contract_pass_propagates_sensor_and_explicit_core_claims():
    first = _rule("first", "source.flag", "intermediate.flag")
    second = _rule("second", "intermediate.flag", "final.flag", UnanimityStrategy(1))
    source = {("source.flag", HOUSE): BOOLEAN, ("core.mode", HOUSE): PRESENT}
    result = derive_nonformula_dag_contracts(
        {"second": second, "first": first}, ("first", "second"), source
    )
    assert result[("final.flag", HOUSE)] == BOOLEAN
    assert result[("core.mode", HOUSE)] is PRESENT
    assert source == {("source.flag", HOUSE): BOOLEAN, ("core.mode", HOUSE): PRESENT}
    with pytest.raises(TypeError):
        result[("final.flag", HOUSE)] = CELSIUS


def test_dag_contract_pass_rejects_missing_input_wrong_order_and_output_collision():
    first = _rule("first", "source.flag", "intermediate.flag")
    second = _rule("second", "intermediate.flag", "final.flag")
    rules = {"first": first, "second": second}
    source = {("source.flag", HOUSE): BOOLEAN}
    with pytest.raises(ValueError, match="DAG order"):
        derive_nonformula_dag_contracts(rules, ("second", "first"), source)
    with pytest.raises(ValueError, match="unavailable"):
        derive_nonformula_dag_contracts(rules, ("first", "second"), {})
    with pytest.raises(ValueError, match="exact evaluation order"):
        derive_nonformula_dag_contracts(rules, ("first",), source)
    with pytest.raises(ValueError, match="collides"):
        derive_nonformula_dag_contracts(
            {"first": first}, ("first",), {**source, ("intermediate.flag", HOUSE): BOOLEAN}
        )


def test_dag_contract_pass_rejects_formula_and_mixed_precedence():
    formula = _rule("formula", "source.flag", "out.flag", FormulaStrategy("core.test"))
    with pytest.raises(ValueError, match="core validator"):
        derive_nonformula_dag_contracts(
            {"formula": formula}, ("formula",), {("source.flag", HOUSE): BOOLEAN}
        )
    mixed = FusionRule(
        "mixed",
        (FactRef("source.flag", HOUSE), FactRef("source.number", HOUSE)),
        PrecedenceStrategy(),
        "out.flag",
        HOUSE,
    )
    with pytest.raises(ValueError, match="common input"):
        derive_nonformula_dag_contracts(
            {"mixed": mixed},
            ("mixed",),
            {("source.flag", HOUSE): BOOLEAN, ("source.number", HOUSE): CELSIUS},
        )
    temporal = FusionRule(
        "temporal",
        (FactRef("source.flag", HOUSE, True),),
        DirectStrategy(),
        "out.temporal",
        HOUSE,
    )
    with pytest.raises(ValueError, match="previous-cycle"):
        derive_nonformula_dag_contracts(
            {"temporal": temporal}, ("temporal",), {("source.flag", HOUSE): BOOLEAN}
        )


@given(st.lists(st.integers(min_value=0, max_value=10), min_size=1, max_size=6, unique=True))
@settings(max_examples=20)
def test_property_independent_dag_rule_order_preserves_contract_map(ids):
    rules = {
        f"r{number}": _rule(f"r{number}", "source.flag", f"out.flag_{number}") for number in ids
    }
    source = {("source.flag", HOUSE): BOOLEAN}
    forward = derive_nonformula_dag_contracts(rules, tuple(rules), source)
    reverse = derive_nonformula_dag_contracts(rules, tuple(reversed(tuple(rules))), source)
    assert forward == reverse
