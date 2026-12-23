"""Strict immutable envelope for a persisted Layer-2 registry definition."""

from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from .read_composed_generation import StoredLayerDefinition, _decode

_DEFINITION_TAG = "custom_components.heima.v3.runtime.registry_candidate.RegistryDefinitions"
_DEFINITION_FIELDS = frozenset(
    {
        "rooms",
        "zones",
        "zone_roles",
        "openings",
        "persons",
        "sensors",
        "fusions",
        "actuators",
        "declared_context_sources",
        "guest_stay_defaults",
    }
)
_EXECUTION_FIELDS = frozenset({"persons", "sensors", "fusions", "actuators", "core_producers"})


@dataclass(frozen=True, slots=True)
class Layer2DefinitionArchive:
    """Canonical sections; neither section is a validated runtime candidate."""

    ref: LayerGenerationRef
    definitions_bytes: bytes
    resolved_execution_bytes: bytes


def read_layer2_definition_archive(
    stored: StoredLayerDefinition,
) -> Layer2DefinitionArchive:
    """Reject an unknown archive envelope before typed restaging at bootstrap."""
    if type(stored.ref) is not LayerGenerationRef:
        raise ValueError("Layer-2 archive needs a stored layer definition")
    LayerGenerationRef.__post_init__(stored.ref)
    if stored.ref.layer != "layer2":
        raise ValueError("Layer-2 archive needs a Layer-2 reference")
    raw = _decode(stored.definition_bytes)
    if sha256(stored.definition_bytes).hexdigest() != stored.ref.definition_fingerprint:
        raise ValueError("Layer-2 archive fingerprint differs from its bytes")
    if type(raw) is not dict or raw.keys() != {"definitions", "resolved_execution"}:
        raise ValueError("Layer-2 archive has an unknown top-level field set")
    root = cast(dict[str, object], raw)
    definitions = root["definitions"]
    if type(definitions) is not dict or definitions.keys() != {"$type", "$fields"}:
        raise ValueError("Layer-2 archive has an unknown definition wrapper")
    wrapper = cast(dict[str, object], definitions)
    if wrapper["$type"] != _DEFINITION_TAG:
        raise ValueError("Layer-2 archive has an unknown definition type")
    fields = wrapper["$fields"]
    if type(fields) is not dict:
        raise ValueError("Layer-2 archive has an unknown definition field set")
    if not _DEFINITION_FIELDS <= fields.keys():
        raise ValueError("Layer-2 archive has an unknown definition field set")
    if not fields.keys() <= _DEFINITION_FIELDS | {
        "generated_stability",
        "person_sources",
        "actuator_defaults",
        "inventory_snapshot",
        "derivation_answers",
        "reconciliation_holds",
        "derivation_exclusions",
    }:
        raise ValueError("Layer-2 archive has an unknown definition field set")
    declared = cast(dict[str, object], fields)
    if "generated_stability" in declared:
        generated = declared["generated_stability"]
        if not isinstance(generated, dict) or generated.keys() != {"$map"}:
            raise ValueError("Layer-2 archive generated stability needs a tagged map")
    for key in _DEFINITION_FIELDS - {"guest_stay_defaults"}:
        if type(declared[key]) is not list:
            raise ValueError("Layer-2 archive definition inventory must be an array")
    if "person_sources" in declared and not isinstance(declared["person_sources"], list):
        raise ValueError("Layer-2 archive Person source inventory must be an array")
    if "derivation_answers" in declared and type(declared["derivation_answers"]) is not list:
        raise ValueError("Layer-2 archive derivation answers must be an array")
    if "reconciliation_holds" in declared:
        if not isinstance(declared["reconciliation_holds"], list):
            raise ValueError("Layer-2 archive reconciliation holds must be an array")
    if "derivation_exclusions" in declared and not isinstance(
        declared["derivation_exclusions"], list
    ):
        raise ValueError("Layer-2 archive derivation exclusions must be an array")
    if type(declared["guest_stay_defaults"]) is not dict:
        raise ValueError("Layer-2 archive guest defaults need a tagged record")
    if "actuator_defaults" in declared:
        actuator_defaults = declared["actuator_defaults"]
        if actuator_defaults is not None:
            if type(actuator_defaults) is not dict:
                raise ValueError("Layer-2 archive Actuator defaults need a tagged record")
    execution = root["resolved_execution"]
    if type(execution) is not dict or execution.keys() != _EXECUTION_FIELDS:
        raise ValueError(
            "Layer-2 archive has an unknown execution field set; core_producers required"
        )
    execution_map = cast(dict[str, object], execution)
    for fingerprints in execution_map.values():
        if type(fingerprints) is not dict or any(
            type(identifier) is not str
            or type(digest) is not str
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
            for identifier, digest in fingerprints.items()
        ):
            raise ValueError("Layer-2 archive has an invalid execution fingerprint map")
    core_producers = cast(dict[str, object], execution_map["core_producers"])
    if any(not identifier for identifier in core_producers):
        raise ValueError("Layer-2 archive has an invalid execution fingerprint map")
    return Layer2DefinitionArchive(
        stored.ref,
        canonical_json_bytes(definitions),
        canonical_json_bytes(execution),
    )
