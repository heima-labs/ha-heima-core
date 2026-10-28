"""Reserved Layer-2 Sun attribute Sensor definitions for solar consumers."""

from math import pi

from ..contracts.location import Location
from ..contracts.timing import Window
from .numeric_interpretation import (
    CoreUnitConversionRegistry,
    NumericInterpretation,
    RegisteredUnitConversion,
    UnitConversionRef,
    stage_quantitative_unit_contract,
)
from .read_binding_inventory import AttributeReadBinding, StagedSensorRead
from .sensor_input_staging import stage_sensor_input
from .sensor_staging import SensorDefinition

_SOLAR_CONVERSION = UnitConversionRef("angle.degrees_to_radians.v1", "1")


def solar_angle_conversion() -> RegisteredUnitConversion:
    """Register with the shared core unit inventory before Sensor staging."""
    return RegisteredUnitConversion(
        _SOLAR_CONVERSION, "deg", "rad", lambda degrees: degrees * pi / 180
    )


def core_solar_sensor_definitions(
    units: CoreUnitConversionRegistry,
) -> tuple[SensorDefinition, SensorDefinition]:
    """Return exact casa claims; composition controls when these are required."""
    contract = stage_quantitative_unit_contract(
        source_unit="deg",
        canonical_unit="rad",
        source_unit_authority="declared_attribute_contract",
        conversion_ref=_SOLAR_CONVERSION,
        registry=units,
    )

    def sensor(sensor_id: str, attribute: str, bounds: tuple[float, float]) -> SensorDefinition:
        return SensorDefinition(
            stage_sensor_input(
                StagedSensorRead(sensor_id, AttributeReadBinding("sun.sun", attribute)),
                NumericInterpretation(),
                unit_contract=contract,
            ),
            Location("casa"),
            f"external.solar_{attribute}",
            max_source_age=Window(seconds=1800),
            numeric_bounds=bounds,
            reliability=1.0,
        )

    return (
        sensor("solar_elevation", "elevation", (-pi / 2, pi / 2)),
        sensor("solar_azimuth", "azimuth", (0.0, 2 * pi)),
    )
