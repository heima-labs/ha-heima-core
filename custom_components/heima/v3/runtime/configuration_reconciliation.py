"""Build count-only reconciliation occurrences from active and committed Room state."""

from collections import Counter
from collections.abc import Mapping
from hashlib import sha256

from ..contracts.configuration_reconciliation import (
    ConfigurationReconciliationOccurrence,
    ReconciliationChange,
    ReconciliationChangeCount,
)
from ..contracts.generations import ComposedGenerationManifest
from .ha_inventory_snapshot import ReconciliationHold
from .room_staging import Room


def build_configuration_reconciliation_occurrence(
    active_rooms: Mapping[str, Room],
    committed_rooms: Mapping[str, Room],
    active_holds: tuple[ReconciliationHold, ...],
    committed_holds: tuple[ReconciliationHold, ...],
    manifest: ComposedGenerationManifest,
) -> ConfigurationReconciliationOccurrence:
    """Count committed Room changes and hold transitions once per generation."""
    counts: Counter[tuple[str, ReconciliationChange, str | None]] = Counter()
    held_before = {(item.object_kind, item.object_id) for item in active_holds}
    held_after = {(item.object_kind, item.object_id) for item in committed_holds}
    for hold in committed_holds:
        if (hold.object_kind, hold.object_id) not in held_before:
            counts[
                (hold.object_kind, "held", hold.object_id if hold.object_kind == "room" else None)
            ] += 1
    for hold in active_holds:
        if (hold.object_kind, hold.object_id) not in held_after:
            counts[
                (
                    hold.object_kind,
                    "released",
                    hold.object_id if hold.object_kind == "room" else None,
                )
            ] += 1
    for room_id in set(active_rooms) | set(committed_rooms):
        before = active_rooms.get(room_id)
        after = committed_rooms.get(room_id)
        if before == after:
            continue
        if ("room", room_id) in held_after:
            continue
        change: ReconciliationChange = (
            "added" if before is None else "removed" if after is None else "changed"
        )
        counts[("room", change, room_id)] += 1
    changes = tuple(
        ReconciliationChangeCount(kind, change, room_id, count)
        for (kind, change, room_id), count in sorted(
            counts.items(),
            key=lambda item: (
                item[0][0],
                item[0][1],
                "" if item[0][2] is None else item[0][2],
            ),
        )
    )
    return ConfigurationReconciliationOccurrence(
        sha256(
            ("configuration.reconciled.operation.v1:" + manifest.composed_generation_id).encode()
        ).hexdigest(),
        manifest.composed_generation_id,
        changes,
        manifest.effective_at,
    )
