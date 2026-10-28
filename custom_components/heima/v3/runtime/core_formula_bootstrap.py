"""One frozen catalog of all Initial V3 core Formula implementations."""

from .formula_registry import CoreFormulaRegistry
from .numeric_formula_binding import register_core_numeric_formulas
from .physical_evidence_formula import register_physical_evidence_formula
from .solar_incidence_formula import register_solar_incidence_formula


def build_core_formula_registry() -> CoreFormulaRegistry:
    registry = CoreFormulaRegistry()
    register_core_numeric_formulas(registry)
    register_physical_evidence_formula(registry)
    register_solar_incidence_formula(registry)
    registry.freeze()
    return registry
