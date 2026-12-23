"""One public item shape for held changes in objects/list and Overview."""

from dataclasses import asdict

from .ha_inventory_snapshot import ReconciliationHold
from .object_definition_fingerprint import object_definition_fingerprint


def reconciliation_hold_entry(hold: ReconciliationHold) -> dict[str, object]:
    return {
        "object_kind": "reconciliation_hold",
        "object_id": f"{hold.object_kind}:{hold.object_id}",
        "definition": asdict(hold),
        "fingerprint": object_definition_fingerprint("reconciliation_hold", hold),
        "editable_fields": [],
    }
