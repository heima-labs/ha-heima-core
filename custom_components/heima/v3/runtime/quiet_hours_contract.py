"""Layer-2 output contract for the quiet-hours state claim."""

from ..contracts.fact_value_contract import FactValueContract
from .staging_error import StagingFailure


def validate_quiet_hours_contract(fact_type: str, contract: FactValueContract, path: str) -> None:
    if fact_type == "quiet_hours.active" and contract != FactValueContract("boolean"):
        raise StagingFailure(
            "invalid_value", path, "quiet_hours.active needs a boolean output contract"
        )
