"""Restart restaging for the currently supported Layer-2 archive subset."""

from ..contracts.canonical_json import canonical_json_bytes
from ..runtime.actuator_staging import CoreChannelBinding
from ..runtime.formula_registry import CoreFormulaRegistry
from ..runtime.numeric_interpretation import CoreUnitConversionRegistry
from ..runtime.registry_candidate import (
    RegistryCandidate,
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from .decode_layer2_actuator import decode_layer2_actuator_definitions
from .decode_layer2_context import decode_layer2_context_definitions
from .decode_layer2_fusion import (
    decode_layer2_fusions,
    decode_layer2_generated_stability,
)
from .decode_layer2_inventory import decode_layer2_inventory
from .decode_layer2_sensor_inventory import decode_layer2_sensor_inventory
from .decode_layer2_spatial import decode_layer2_spatial_definitions
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


def restage_supported_layer2_archive(
    archive: Layer2DefinitionArchive,
    snapshot: RegistryHASnapshot,
    *,
    core_channel_bindings: tuple[CoreChannelBinding, ...],
    unit_registry: CoreUnitConversionRegistry | None = None,
    formulas: CoreFormulaRegistry | None = None,
) -> RegistryCandidate:
    """Restage supported Layer-2 definitions and verify stored semantics.

    Unsupported archive variants reject in their typed decoders. This does not
    install an active generation or make a complete composed-generation claim.
    """
    candidate = stage_supported_layer2_archive(
        archive,
        snapshot,
        core_channel_bindings=core_channel_bindings,
        unit_registry=unit_registry,
        formulas=formulas,
    )
    archived_bytes = canonical_json_bytes(
        {
            "definitions": _decode(archive.definitions_bytes),
            "resolved_execution": _decode(archive.resolved_execution_bytes),
        }
    )
    if (
        candidate.definition_bytes != archived_bytes
        or candidate.definition_fingerprint != archive.ref.definition_fingerprint
    ):
        raise ValueError("Restaged Layer-2 execution differs from stored archive")
    return candidate


def stage_supported_layer2_archive(
    archive: Layer2DefinitionArchive,
    snapshot: RegistryHASnapshot,
    *,
    core_channel_bindings: tuple[CoreChannelBinding, ...],
    unit_registry: CoreUnitConversionRegistry | None = None,
    formulas: CoreFormulaRegistry | None = None,
) -> RegistryCandidate:
    """Stage archived declarations with the current core, including code upgrades."""
    definitions = decode_supported_layer2_definitions(
        archive, snapshot, unit_registry=unit_registry
    )
    return stage_registry_candidate(
        archive.ref.generation_id,
        definitions,
        snapshot,
        core_channel_bindings=core_channel_bindings,
        formulas=formulas,
        core_unit_registry=unit_registry,
        bootstrap=True,
    )


def decode_supported_layer2_definitions(
    archive: Layer2DefinitionArchive,
    snapshot: RegistryHASnapshot,
    *,
    unit_registry: CoreUnitConversionRegistry | None = None,
) -> RegistryDefinitions:
    """Decode the declarations used by restart and system reconciliation."""
    spatial = decode_layer2_spatial_definitions(archive)
    context = decode_layer2_context_definitions(archive)
    sensors = decode_layer2_sensor_inventory(
        archive,
        unit_registry=unit_registry,
        staged_source_units=snapshot.sensor_state_units,
    )
    fusions = decode_layer2_fusions(archive)
    actuators = decode_layer2_actuator_definitions(archive)
    inventory = decode_layer2_inventory(archive)
    return RegistryDefinitions(
        spatial.rooms,
        spatial.zones,
        spatial.zone_roles,
        spatial.openings,
        context.persons,
        sensors.sensors,
        fusions.rules,
        actuators.actuators,
        context.calendar_sources,
        context.guest_stay_defaults,
        decode_layer2_generated_stability(archive),
        context.person_sources,
        context.actuator_defaults,
        inventory.snapshot,
        inventory.answers,
        inventory.holds,
        inventory.exclusions,
    )
