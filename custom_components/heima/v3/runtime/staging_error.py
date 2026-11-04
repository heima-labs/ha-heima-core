"""Closed, presentation-free edit staging error at the Layer-8 boundary."""

from dataclasses import dataclass, field
from typing import Literal

type StagingErrorCode = Literal[
    "required",
    "invalid_type",
    "invalid_value",
    "out_of_range",
    "unknown_reference",
    "duplicate",
    "conflict",
    "unsupported",
]


@dataclass(frozen=True, slots=True)
class StagingError:
    owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"]
    object_kind: str
    object_id: str
    field_path: str | None
    code: StagingErrorCode
    params: dict[str, str | int | float | bool] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return {
            "owner_layer": self.owner_layer,
            "object_kind": self.object_kind,
            "object_id": self.object_id,
            "field_path": self.field_path,
            "code": self.code,
            "params": self.params,
        }


class StagingFailure(ValueError):
    """A validator failure with explicit public semantics and optional edit identity."""

    def __init__(
        self,
        code: StagingErrorCode,
        field_path: str | None,
        message: str,
        params: dict[str, str | int | float | bool] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.field_path = field_path
        self.params = {} if params is None else dict(params)
        self.owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"] | None = None
        self.object_kind: str | None = None
        self.object_id: str | None = None

    def bind(
        self,
        owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"],
        object_kind: str,
        object_id: str,
    ) -> "StagingFailure":
        self.owner_layer = owner_layer
        self.object_kind = object_kind
        self.object_id = object_id
        return self

    def bind_edit(self, edit: object) -> "StagingFailure":
        if self.owner_layer is not None:
            return self
        if isinstance(edit, dict):
            layer = edit.get("owner_layer")
            kind = edit.get("object_kind")
            object_id = edit.get("object_id")
            if (
                layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
                and isinstance(kind, str)
                and isinstance(object_id, str)
            ):
                return self.bind(layer, kind, object_id)
        return self

    def prefix(self, path: str) -> "StagingFailure":
        self.field_path = path + (self.field_path or "")
        return self

    def as_error(self) -> StagingError:
        if self.owner_layer is None or self.object_kind is None or self.object_id is None:
            raise RuntimeError("Staging failure lacks its edit identity")
        return StagingError(
            self.owner_layer,
            self.object_kind,
            self.object_id,
            self.field_path,
            self.code,
            self.params,
        )


class StaleChangeSetBase(StagingFailure):
    """The change set's base is no longer the active generation; the panel rebases (§6.4)."""

    def __init__(self) -> None:
        super().__init__("conflict", None, "Change set base is no longer active")


_FIELD_HINTS: tuple[tuple[str, str], ...] = (
    ("Room HA area", "/ha_area_id"),
    ("Room floor", "/floor"),
    ("Room enclosure", "/enclosure"),
    ("Room display name", "/display_name"),
    ("Sensor reliability", "/reliability"),
    ("Sensor mapping", "/mapping"),
    ("Sensor room", "/where"),
    ("Person household role", "/household_role"),
    ("Linked user", "/ha_user_id"),
    ("Routine bundle", "/bundle"),
    ("Routine member", "/bundle"),
    ("Reaction Room", "/subject"),
    ("Guard profile Room", "/subject"),
    ("Routine guard profile", "/guard_profile_id"),
    ("Routine trigger", "/trigger"),
    ("canonical envelope", "/canonical_envelope"),
    ("direct Reaction descriptor", "/reaction_descriptor_id"),
    ("zero-axis empty-key envelope", "/canonical_envelope"),
    ("Light-state target power", "/bundle"),
)


def staging_error_for_failure(error: ValueError | TypeError, edit: object) -> StagingError:
    """Project a validator failure to its closed public vocabulary."""
    row = edit if isinstance(edit, dict) else {}
    layer = row.get("owner_layer")
    owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"] = (
        layer if layer in ("layer2", "layer3", "layer4", "layer5", "layer6") else "layer2"
    )
    kind = row.get("object_kind")
    object_id = row.get("object_id")
    detail = str(error)
    code: StagingErrorCode = "invalid_value"
    if "complete field set" in detail or "requires" in detail or "needs a" in detail:
        code = "required"
    if isinstance(error, TypeError) or "field type" in detail or "must be boolean" in detail:
        code = "invalid_type"
    if "not staged" in detail or "not registered" in detail or "absent" in detail:
        code = "unknown_reference"
    if "Duplicate" in detail or "duplicate" in detail:
        code = "duplicate"
    if "outside" in detail or "exceeds" in detail or "between one and" in detail:
        code = "out_of_range"
    if "Unsupported" in detail or "not supported" in detail or "No core translation" in detail:
        code = "unsupported"
    if "stale" in detail or "differs" in detail or "conflict" in detail:
        code = "conflict"
    field_path = next((path for clue, path in _FIELD_HINTS if clue in detail), None)
    payload = row.get("payload")
    if kind == "room" and isinstance(payload, dict) and isinstance(payload.get("floor"), bool):
        field_path = "/floor"
    params: dict[str, str | int | float | bool] = {}
    if "Routine bundle needs between one and eight members" in detail:
        params = {"min": 1, "max": 8}
    return StagingError(
        owner_layer,
        kind if isinstance(kind, str) else "",
        object_id if isinstance(object_id, str) else "",
        field_path,
        code,
        params,
    )


def failing_edit(change_set: object, error: ValueError | TypeError) -> object:
    """Associate a preview failure with its referenced edit when unambiguous."""
    if not isinstance(change_set, dict) or not isinstance(change_set.get("edits"), list):
        return None
    edits = change_set["edits"]
    if len(edits) == 1:
        return edits[0]
    detail = str(error)
    if change_set.get("base_composed_generation_id") is None:
        from .change_set_staging import decode_change_set

        decode_matches = []
        for edit in edits:
            try:
                decode_change_set({"base_composed_generation_id": None, "edits": [edit]})
            except (TypeError, ValueError) as individual:
                if str(individual) == detail:
                    decode_matches.append(edit)
        if len(decode_matches) == 1:
            return decode_matches[0]
    matches = [
        edit
        for edit in edits
        if isinstance(edit, dict)
        and isinstance(edit.get("object_id"), str)
        and edit["object_id"] in detail
    ]
    if len(matches) == 1:
        return matches[0]
    kind_clues = (
        ("Routine guard profile", "reaction"),
        ("Guard profile", "guard_profile"),
        ("guard profile", "guard_profile"),
        ("Routine", "reaction"),
        ("Reaction", "reaction"),
        ("Fusion", "fusion_rule"),
        ("Sensor", "sensor"),
        ("Actuator", "actuator"),
        ("Person", "person"),
        ("Room", "room"),
    )
    for clue, kind in kind_clues:
        if clue in detail:
            matches = [
                edit for edit in edits if isinstance(edit, dict) and edit.get("object_kind") == kind
            ]
            if len(matches) == 1:
                return matches[0]
    return edits[0] if edits else None
