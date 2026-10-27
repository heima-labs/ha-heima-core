"""CA4-160 reserved per-source cooking heat fact contract at Layer-2 staging."""

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location

_BASE = "appliance.cooking_heat_source_active"
_PREFIX = _BASE + "."
_BOOLEAN = FactValueContract("boolean")


def validate_cooking_heat_source_contract(
    fact_type: str,
    producer_id: str,
    where: Location,
    value_contract: FactValueContract,
) -> None:
    """Reject a reserved cooking-heat declaration that changes source identity.

    Ordinary fact types are outside this rule. Exact claim uniqueness remains
    owned by the Sensor/Fusion composed producer inventory.
    """
    if fact_type != _BASE and not fact_type.startswith(_PREFIX):
        return
    if fact_type == _BASE or fact_type != _PREFIX + producer_id:
        raise ValueError("Cooking heat source fact type must end in the stable producer id")
    if where.scope != "room":
        raise ValueError("Cooking heat source fact must have a Room Location")
    if value_contract != _BOOLEAN:
        raise ValueError("Cooking heat source value contract must be boolean")
