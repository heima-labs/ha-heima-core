"""Remove failing edits for Layer-8 preview and Reaction validation."""

from collections.abc import Awaitable, Callable
from typing import TypeVar, cast

from ...runtime.staging_error import StagingFailure

_Staged = TypeVar("_Staged")

# A failed edit can remove a staged object, channel, or derived fact needed by another edit.
_REFERENCE_EDIT_KINDS: dict[str, frozenset[str]] = {
    "room": frozenset({"room"}),
    "zone": frozenset({"zone"}),
    "person": frozenset({"person"}),
    "actuator": frozenset({"actuator"}),
    "fusion_rule": frozenset({"fusion_rule"}),
    "guard_profile": frozenset({"guard_profile"}),
    "formula": frozenset(),
    "channel": frozenset({"actuator"}),
    "value_contract": frozenset({"sensor", "fusion_rule"}),
    "state_producer": frozenset({"sensor", "fusion_rule"}),
    "occupancy_claim": frozenset({"sensor", "fusion_rule"}),
    "notify_service": frozenset(),
    "household_consent_authority": frozenset(),
    "ha_user": frozenset(),
    "ha_person": frozenset(),
    "ha_area": frozenset(),
}


async def stage_without_failing_edits(
    change_set: dict[str, object],
    stage: Callable[[dict[str, object]], Awaitable[_Staged]],
    *,
    first_failure: StagingFailure | None = None,
    protected_edit: tuple[str, str, str] | None = None,
) -> tuple[_Staged | None, list[StagingFailure]]:
    """Retry staging after removing failures, retaining preview's dependency rule."""
    remaining = change_set
    failures: list[StagingFailure] = []
    removed: set[tuple[str, str, str]] = set()
    failure = first_failure
    while True:
        if failure is None:
            try:
                return await stage(remaining), failures
            except StagingFailure as caught:
                failure = caught
        if failure.owner_layer is None or failure.object_kind is None or failure.object_id is None:
            raise failure
        identity = (failure.owner_layer, failure.object_kind, failure.object_id)
        if identity == protected_edit:
            return None, failures
        edits = remaining.get("edits")
        if not isinstance(edits, list):
            raise failure
        matched = next(
            (
                edit
                for edit in edits
                if isinstance(edit, dict)
                and (edit.get("owner_layer"), edit.get("object_kind"), edit.get("object_id"))
                == identity
            ),
            None,
        )
        if matched is None:
            raise failure
        reference = cast(str, failure.params.get("reference_kind"))
        dependent = failure.code == "unknown_reference" and any(
            kind in _REFERENCE_EDIT_KINDS.get(reference, frozenset()) for _, kind, _ in removed
        )
        if not dependent:
            failures.append(failure)
        removed.add(identity)
        next_edits = [edit for edit in edits if edit is not matched]
        if not next_edits:
            return None, failures
        remaining = {**remaining, "edits": next_edits}
        failure = None
