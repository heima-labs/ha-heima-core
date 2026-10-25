"""CA4-153 non-Formula output contract from ordered input claim contracts."""

from collections.abc import Mapping
from types import MappingProxyType

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .fusion_staging import (
    DirectStrategy,
    FormulaStrategy,
    FusionRule,
    FusionStrategy,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)


def resolve_nonformula_value_contract(
    strategy: FusionStrategy, input_contracts: tuple[FactValueContract, ...]
) -> FactValueContract:
    """Apply the already validated strategy over staged input claim contracts."""
    if (
        type(input_contracts) is not tuple
        or not input_contracts
        or any(type(contract) is not FactValueContract for contract in input_contracts)
    ):
        raise ValueError("Fusion needs concrete ordered input value contracts")
    if any(contract.kind == "structured" for contract in input_contracts):
        raise ValueError("No Fusion strategy accepts a structured input")
    if type(strategy) is DirectStrategy:
        if len(input_contracts) != 1:
            raise ValueError("Direct Fusion needs one input value contract")
        return input_contracts[0]
    if type(strategy) is PrecedenceStrategy:
        first = input_contracts[0]
        if any(contract != first for contract in input_contracts[1:]):
            raise ValueError("Precedence Fusion needs one common input value contract")
        return first
    if type(strategy) in (WeightedQuorumStrategy, UnanimityStrategy):
        if any(contract.kind != "boolean" for contract in input_contracts):
            raise ValueError("Boolean vote Fusion needs boolean input value contracts")
        return FactValueContract("boolean")
    if type(strategy) is FormulaStrategy:
        raise ValueError("Formula output contract belongs to its core validator")
    raise TypeError("Unknown Fusion strategy")


def derive_nonformula_dag_contracts(
    rules: Mapping[str, FusionRule],
    evaluation_order: tuple[str, ...],
    source_contracts: Mapping[tuple[str, Location], FactValueContract],
) -> Mapping[tuple[str, Location], FactValueContract]:
    """Propagate claims once through a previously staged non-Formula DAG order.

    Core source contracts are an explicit input. The complete candidate owner
    must supply them after its core registrations are made authoritative.
    """
    if (
        type(evaluation_order) is not tuple
        or len(evaluation_order) != len(rules)
        or set(evaluation_order) != set(rules)
    ):
        raise ValueError("Fusion contract pass needs an exact evaluation order")
    contracts = dict(source_contracts)
    if any(type(value) is not FactValueContract for value in contracts.values()):
        raise TypeError("Fusion contract pass needs typed source claims")
    for fusion_id in evaluation_order:
        rule = rules[fusion_id]
        if type(rule) is not FusionRule or rule.fusion_id != fusion_id:
            raise TypeError("Fusion contract pass needs matching staged rules")
        if type(rule.strategy) is FormulaStrategy:
            raise ValueError("Formula contract pass needs its core validator")
        input_contracts = []
        for ref in rule.inputs:
            if ref.previous_cycle:
                raise ValueError("Non-Formula Fusion cannot read previous-cycle contracts")
            key = (ref.fact_type, ref.where)
            if key not in contracts:
                raise ValueError("Fusion input value contract is unavailable in DAG order")
            input_contracts.append(contracts[key])
        output = (rule.produces, rule.where)
        if output in contracts:
            raise ValueError("Fusion output value contract collides with a prior claim")
        contracts[output] = resolve_nonformula_value_contract(rule.strategy, tuple(input_contracts))
    return MappingProxyType(contracts)
