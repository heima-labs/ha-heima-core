"""CA4-153 non-Formula output contract from ordered input claim contracts."""

from ..contracts.fact_value_contract import FactValueContract
from .fusion_staging import (
    DirectStrategy,
    FormulaStrategy,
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
