"""Closed, presentation-free edit staging error at the Layer-8 boundary."""

import logging
from dataclasses import dataclass, field
from typing import Literal

_LOGGER = logging.getLogger(__name__)

type StagingErrorCode = Literal[
    "required",
    "invalid_type",
    "invalid_value",
    "out_of_range",
    "unknown_reference",
    "duplicate",
    "conflict",
    "unsupported",
    "overlap",
]


@dataclass(frozen=True, slots=True)
class StagingError:
    owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"]
    object_kind: str
    object_id: str
    field_path: str | None
    code: StagingErrorCode
    params: dict[str, str | int | float | bool] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.code == "overlap":
            raise ValueError("Overlap is a warning, not an error")

    def as_dict(self) -> dict[str, object]:
        return {
            "owner_layer": self.owner_layer,
            "object_kind": self.object_kind,
            "object_id": self.object_id,
            "field_path": self.field_path,
            "code": self.code,
            "params": self.params,
        }


@dataclass(frozen=True, slots=True)
class StagingWarning:
    owner_layer: Literal["layer2", "layer3", "layer4", "layer5", "layer6"]
    object_kind: str
    object_id: str
    field_path: str | None
    code: StagingErrorCode
    params: dict[str, str | int | float | bool]

    def __post_init__(self) -> None:
        if self.code == "overlap":
            if self.params.keys() != {"reference_kind", "reference_id"}:
                raise ValueError("Invalid staging warning")
            return
        if self.code == "invalid_value":
            if self.params:
                raise ValueError("Invalid staging warning")
            return
        if (self.code, self.owner_layer, self.object_kind, self.field_path, self.params) == (
            "unknown_reference",
            "layer2",
            "room",
            "/ha_area_id",
            {"reference_kind": "ha_area"},
        ):
            return
        raise ValueError("Invalid staging warning")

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
        # The reason stays server-side; only the closed StagingError crosses to Layer 8.
        _LOGGER.debug(
            "Staging rejected %s %s %s at %s: %s (%s)",
            self.owner_layer,
            self.object_kind,
            self.object_id,
            self.field_path,
            self.code,
            self,
        )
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
