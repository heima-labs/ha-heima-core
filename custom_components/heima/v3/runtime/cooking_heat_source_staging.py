"""CA4-160 reserved per-source cooking heat fact contract at Layer-2 staging."""

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .staging_error import StagingFailure

_BASE = "appliance.cooking_heat_source_active"
_PREFIX = _BASE + "."
_BOOLEAN = FactValueContract("boolean")


def validate_cooking_heat_source_contract(
    fact_type: str,
    producer_id: str,
    where: Location,
    value_contract: FactValueContract,
    *,
    paths: tuple[str | None, str | None, str | None],
) -> None:
    """Reject a reserved cooking-heat declaration that changes source identity.

    Ordinary fact types are outside this rule. Exact claim uniqueness remains
    owned by the Sensor/Fusion composed producer inventory. `paths` are the caller's payload
    pointers for the fact type, the Location and the field that determines the value contract.
    """
    fact_type_path, where_path, value_path = paths
    if fact_type != _BASE and not fact_type.startswith(_PREFIX):
        return
    if fact_type == _BASE or fact_type != _PREFIX + producer_id:
        raise StagingFailure(
            "invalid_value",
            fact_type_path,
            "Cooking heat source fact type must end in the stable producer id",
        )
    if where.scope != "room":
        raise StagingFailure(
            "invalid_value", where_path, "Cooking heat source fact must have a Room Location"
        )
    if value_contract != _BOOLEAN:
        raise StagingFailure(
            "invalid_value", value_path, "Cooking heat source value contract must be boolean"
        )
