"""Layer-2 output contracts for fixed casa boolean claims."""

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .staging_error import StagingFailure

FIXED_CASA_BOOLEAN_FACT_TYPES = {
    "quiet_hours.active": "quiet_hours.v1",
    "environment.wind_hazard": "wind",
    "environment.precipitation_hazard": "precipitation",
}


def validate_fixed_casa_boolean_claim_contract(
    fact_type: str,
    contract: FactValueContract,
    path: str,
    where: Location,
) -> None:
    if fact_type == "privacy.active":
        if contract != FactValueContract("boolean"):
            raise StagingFailure(
                "invalid_value", path, "privacy.active needs a boolean output contract"
            )
        if where.scope != "room":
            raise StagingFailure("invalid_value", "/where", "privacy.active needs a Room")
        return
    capability = FIXED_CASA_BOOLEAN_FACT_TYPES.get(fact_type)
    if capability is None:
        return
    if contract != FactValueContract("boolean"):
        raise StagingFailure("invalid_value", path, f"{fact_type} needs a boolean output contract")
    if capability == "quiet_hours.v1":
        return
    if where != Location("casa"):
        raise StagingFailure("invalid_value", "/where", f"{fact_type} needs casa")
