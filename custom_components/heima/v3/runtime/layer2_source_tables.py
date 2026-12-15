"""Closed Layer-2 source tables shared by staging and presentation."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

# HA device class, slot and compatible source units. Identity units preserve the
# HA reading; no conversion or indoor/outdoor meaning is inferred here.
ENVIRONMENTAL_SLOTS: dict[str, tuple[str, frozenset[str]]] = {
    "temperature": ("temperature", frozenset({"°C", "°F", "K"})),
    "humidity": ("relative_humidity", frozenset({"%"})),
    "absolute_humidity": ("absolute_humidity", frozenset({"g/m³", "mg/m³"})),
    "atmospheric_pressure": (
        "pressure",
        frozenset(
            {
                "Pa",
                "hPa",
                "kPa",
                "mPa",
                "cbar",
                "mbar",
                "bar",
                "psi",
                "inHg",
                "inH₂O",
                "mmHg",
                "atm",
            }
        ),
    ),
    "pressure": (
        "pressure",
        frozenset(
            {
                "Pa",
                "hPa",
                "kPa",
                "mPa",
                "cbar",
                "mbar",
                "bar",
                "psi",
                "inHg",
                "inH₂O",
                "mmHg",
                "atm",
            }
        ),
    ),
    "carbon_dioxide": ("carbon_dioxide", frozenset({"ppm"})),
    "illuminance": ("illuminance", frozenset({"lx"})),
    "irradiance": ("irradiance", frozenset({"W/m²", "BTU/(h⋅ft²)"})),
    "pm25": ("pm25", frozenset({"μg/m³", "µg/m³"})),
    "wind_speed": (
        "wind",
        frozenset({"mm/s", "in/s", "ft/s", "m/s", "m/min", "km/h", "mph", "kn", "Beaufort"}),
    ),
    "precipitation": ("precipitation", frozenset({"mm", "cm", "in"})),
}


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
            ENVIRONMENTAL_SLOTS["wind_speed"][0],
            "wind_speed_unit",
            ENVIRONMENTAL_SLOTS["wind_speed"][1],
        ),
    )
)
