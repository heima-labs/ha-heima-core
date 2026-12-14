"""Layer-2 output contracts for fixed casa boolean claims."""

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .staging_error import StagingFailure

FIXED_CASA_BOOLEAN_FACT_TYPES = {
    "quiet_hours.active": "quiet_hours.v1",
    "environment.wind_hazard": "wind",
    "environment.precipitation_hazard": "precipitation",
}


def validate_quiet_hours_contract(
    fact_type: str,
    contract: FactValueContract,
    path: str,
    *,
    where: Location | None = None,
) -> None:
    capability = FIXED_CASA_BOOLEAN_FACT_TYPES.get(fact_type)
    if capability is None:
        return
    if contract != FactValueContract("boolean"):
        raise StagingFailure("invalid_value", path, f"{fact_type} needs a boolean output contract")
    if capability == "quiet_hours.v1":
        return
    if where is None:
        return
    if where != Location("casa"):
        raise StagingFailure("invalid_value", "/where", f"{fact_type} needs casa")
