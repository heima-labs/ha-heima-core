"""One frozen catalog of all Initial V3 core Formula implementations."""

from .actuator_staging import CoreChannelBinding
from .core_solar_sensors import solar_angle_conversion
from .formula_registry import CoreFormulaRegistry
from .numeric_formula_binding import register_core_numeric_formulas
from .numeric_interpretation import (
    CoreUnitConversionRegistry,
    build_core_unit_conversion_registry,
)
from .physical_evidence_formula import register_physical_evidence_formula
from .registry_candidate import (
    RegistryCandidate,
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from .solar_incidence_formula import register_solar_incidence_formula


def build_core_formula_registry() -> CoreFormulaRegistry:
    registry = CoreFormulaRegistry()
    register_core_numeric_formulas(registry)
    register_physical_evidence_formula(registry)
    register_solar_incidence_formula(registry)
    registry.freeze()
    return registry


def build_initial_core_unit_registry() -> CoreUnitConversionRegistry:
    """Core units used by current formulas and environmental Sensor prefill."""
    from .layer2_suggestion_prefill import environmental_units

    return build_core_unit_conversion_registry(
        frozenset({"deg", "lx", "rad"}) | environmental_units(),
        (solar_angle_conversion(),),
    )


def stage_core_registry_candidate(
    generation_id: str,
    definitions: RegistryDefinitions,
    snapshot: RegistryHASnapshot,
    *,
    core_channel_bindings: tuple[CoreChannelBinding, ...],
    core_unit_registry: CoreUnitConversionRegistry,
) -> RegistryCandidate:
    """Stage the current core Formula catalog with one Layer-2 candidate.

    The lower-level stager keeps its explicit catalog argument for strict
    archive restage and tests of version changes. This entry point always
    supplies the frozen catalog and current core unit inventory.
    """
    return stage_registry_candidate(
        generation_id,
        definitions,
        snapshot,
        core_channel_bindings=core_channel_bindings,
        formulas=build_core_formula_registry(),
        core_unit_registry=core_unit_registry,
    )
