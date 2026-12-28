"""Restart restaging for the currently supported Layer-2 archive subset."""

from ..runtime.actuator_staging import CoreChannelBinding
from ..runtime.formula_registry import CoreFormulaRegistry
from ..runtime.layer2_record import Layer2Record, layer2_definitions
from ..runtime.numeric_interpretation import CoreUnitConversionRegistry
from ..runtime.registry_candidate import (
    RegistryCandidate,
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)


def restage_supported_layer2_archive(
    archive: Layer2Record,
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
    if (
        candidate.definition_bytes != archive.definition_bytes
        or candidate.definition_fingerprint != archive.ref.definition_fingerprint
    ):
        raise ValueError("Restaged Layer-2 execution differs from stored archive")
    return candidate


def stage_supported_layer2_archive(
    archive: Layer2Record,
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
    archive: Layer2Record,
    snapshot: RegistryHASnapshot,
    *,
    unit_registry: CoreUnitConversionRegistry | None = None,
) -> RegistryDefinitions:
    """Decode the declarations used by restart and system reconciliation."""
    return layer2_definitions(
        archive, staged_source_units=snapshot.sensor_state_units, unit_registry=unit_registry
    )
