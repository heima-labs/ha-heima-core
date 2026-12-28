"""Small typed views of a Layer-2 B record for integration assertions."""

from dataclasses import dataclass

from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationExclusion,
    HaInventorySnapshot,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_definition_json import (
    encode_layer2_definition,
    encode_layer2_input,
)
from custom_components.heima.v3.runtime.layer2_record import (
    Layer2Record,
    layer2_input,
    layer2_objects,
)
from custom_components.heima.v3.storage.layer_record import build_layer_record


@dataclass(frozen=True)
class InventoryView:
    snapshot: HaInventorySnapshot
    answers: tuple[DerivationAnswer, ...]
    holds: tuple[ReconciliationHold, ...]
    exclusions: tuple[DerivationExclusion, ...]


def inventory_view(record: Layer2Record) -> InventoryView:
    return InventoryView(
        layer2_input(record, "inventory_snapshot"),
        layer2_objects(record, "derivation_answer"),
        layer2_objects(record, "reconciliation_hold"),
        layer2_objects(record, "derivation_exclusion"),
    )


def layer2_record_with_objects(
    objects: tuple[tuple[str, str, dict[str, object]], ...],
):
    """One valid B frame for object query fixtures."""
    return build_layer_record(
        "layer2",
        (
            *[(kind, object_id, definition, {}) for kind, object_id, definition in objects],
            (
                "guest_stay_defaults",
                "guest_stay_defaults",
                encode_layer2_definition("guest_stay_defaults", GuestStayDefaults(())),
                {},
            ),
        ),
        {
            "inventory_snapshot": encode_layer2_input("inventory_snapshot", HaInventorySnapshot()),
            "person_sources": encode_layer2_input("person_sources", ()),
            "generated_stability": encode_layer2_input("generated_stability", {}),
        },
        {
            "resolved_execution": {
                name: {}
                for name in ("persons", "sensors", "fusions", "actuators", "core_producers")
            }
        },
    )
