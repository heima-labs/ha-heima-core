"""Core Layer-2 attribute rows with a live consumer."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .layer2_suggestion_prefill import _ENVIRONMENTAL_SLOTS


@dataclass(frozen=True, slots=True)
class AttributeRow:
    domain: str
    attribute: str
    slot: str
    unit_attribute: str
    units: frozenset[str]

    @property
    def template_id(self) -> str:
        return f"layer2.attribute.{self.domain}.{self.attribute}"


def _attribute_rows(rows: tuple[AttributeRow, ...]) -> Mapping[tuple[str, str], AttributeRow]:
    table: dict[tuple[str, str], AttributeRow] = {}
    for row in rows:
        identity = (row.domain, row.attribute)
        if identity in table:
            raise ValueError(f"Duplicate attribute row {identity}")
        table[identity] = row
    return MappingProxyType(table)


ATTRIBUTE_ROWS = _attribute_rows(
    (
        AttributeRow(
            "weather",
            "wind_speed",
            _ENVIRONMENTAL_SLOTS["wind_speed"][0],
            "wind_speed_unit",
            _ENVIRONMENTAL_SLOTS["wind_speed"][1],
        ),
    )
)
