"""Restage genuine Layer-2 and Layer-4 records in dependency order."""

from collections.abc import Mapping
from dataclasses import dataclass

from ..runtime.actuator_staging import CoreChannelBinding
from ..runtime.formula_registry import CoreFormulaRegistry
from ..runtime.numeric_interpretation import CoreUnitConversionRegistry
from ..runtime.registry_candidate import RegistryCandidate, RegistryHASnapshot
from ..runtime.semantic_signal_route_staging import RegisteredIndirectRoute
from .layer2_definition_archive import read_layer2_definition_archive
from .read_composed_generation import StoredLayerDefinition
from .restage_layer4_archive import RestagedLayer4Archive, restage_layer4_archive
from .restage_supported_layer2_archive import restage_supported_layer2_archive


@dataclass(frozen=True, slots=True)
class RestagedLayer2Layer4Pair:
    layer2: RegistryCandidate
    layer4: RestagedLayer4Archive


def restage_layer2_layer4_pair(
    layer2_record: StoredLayerDefinition,
    layer4_record: StoredLayerDefinition,
    snapshot: RegistryHASnapshot,
    *,
    core_channel_bindings: tuple[CoreChannelBinding, ...],
    core_versions: Mapping[str, int],
    indirect_contracts: tuple[RegisteredIndirectRoute, ...],
    unit_registry: CoreUnitConversionRegistry | None = None,
    formulas: CoreFormulaRegistry | None = None,
) -> RestagedLayer2Layer4Pair:
    """Rebuild supported lower and semantic definitions without activation.

    Other layer records, consumer invalidations and the manifest remain the
    responsibility of the composed bootstrap owner.
    """
    archive = read_layer2_definition_archive(layer2_record)
    layer2 = restage_supported_layer2_archive(
        archive,
        snapshot,
        core_channel_bindings=core_channel_bindings,
        unit_registry=unit_registry,
        formulas=formulas,
    )
    layer4 = restage_layer4_archive(
        layer4_record,
        layer2,
        core_versions=core_versions,
        indirect_contracts=indirect_contracts,
    )
    return RestagedLayer2Layer4Pair(layer2, layer4)
