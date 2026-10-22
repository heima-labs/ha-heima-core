"""Coalesced, bounded desired-target snapshots between checkpoint ticks."""

from collections.abc import Mapping
from dataclasses import replace
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import MAX_PAYLOAD_BYTES
from ..contracts.recovery_view import RecoveryTargetSnapshot

type TargetUpdateDisposition = Literal["updated", "unchanged", "omitted"]
type RecoveryChannelKey = tuple[str, str]
type RecoveryChannelIdentity = tuple[str, Literal["reconcile", "require_confirmation"]]


def _same_execution_semantics(
    previous: RecoveryTargetSnapshot, current: RecoveryTargetSnapshot
) -> bool:
    return (
        previous.entity_id == current.entity_id
        and previous.target_contract_id == current.target_contract_id
        and previous.policy == current.policy
        and previous.actuator_configuration_fingerprint
        == current.actuator_configuration_fingerprint
    )


class RecoveryTargets:
    """Stage only accepted target changes; no command or disk write happens here."""

    def __init__(self, restored: tuple[RecoveryTargetSnapshot, ...] = ()) -> None:
        if type(restored) is not tuple:
            raise TypeError("Recovery targets require an immutable tuple")
        self._targets: dict[RecoveryChannelKey, RecoveryTargetSnapshot] = {}
        for target in restored:
            if type(target) is not RecoveryTargetSnapshot:
                raise TypeError("Restored recovery targets must be typed")
            target.__post_init__()
            key = (target.actuator_id, target.controlled_channel)
            if key in self._targets:
                raise ValueError("Duplicate recovery target channel")
            if len(canonical_json_bytes({"snapshot": target})) > MAX_PAYLOAD_BYTES:
                raise ValueError("Restored recovery target exceeds its envelope")
            self._targets[key] = target

    def accept_update(self, update: RecoveryTargetSnapshot) -> TargetUpdateDisposition:
        """Merge touched facets, or omit the channel if its envelope cannot fit."""
        if type(update) is not RecoveryTargetSnapshot:
            raise TypeError("Recovery update requires a typed target")
        update.__post_init__()
        key = (update.actuator_id, update.controlled_channel)
        previous = self._targets.get(key)
        if previous is not None and _same_execution_semantics(previous, update):
            by_facet = {facet.facet: facet for facet in previous.facets}
            by_facet.update((facet.facet, facet) for facet in update.facets)
            merged = replace(update, facets=tuple(by_facet[name] for name in sorted(by_facet)))
        else:
            merged = update
        if len(canonical_json_bytes({"snapshot": merged})) > MAX_PAYLOAD_BYTES:
            self._targets.pop(key, None)
            return "omitted"
        if merged == previous:
            return "unchanged"
        self._targets[key] = merged
        return "updated"

    def omit_channel(self, actuator_id: str, controlled_channel: str) -> bool:
        """Drop a stale baseline after an invalid producer update."""
        return self._targets.pop((actuator_id, controlled_channel), None) is not None

    def retain_compatible(
        self, active: Mapping[RecoveryChannelKey, RecoveryChannelIdentity]
    ) -> None:
        """Apply a C1-resolved generation delta without live registry reads."""
        for key, target in tuple(self._targets.items()):
            if active.get(key) != (target.actuator_configuration_fingerprint, target.policy):
                del self._targets[key]

    def snapshot(self) -> tuple[RecoveryTargetSnapshot, ...]:
        return tuple(self._targets[key] for key in sorted(self._targets))
