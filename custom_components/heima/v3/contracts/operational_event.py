"""Closed audit value of an operational notification event."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, get_args

from .canonical_json import canonical_json_bytes

type EventSeverity = Literal["debug", "info", "warning", "error", "critical"]


@dataclass(frozen=True, slots=True)
class OperationalEventValue:
    notification_key: str
    severity: EventSeverity
    context_version: int
    context: Mapping[str, object]

    def __post_init__(self) -> None:
        if not isinstance(self.notification_key, str) or not self.notification_key:
            raise ValueError("Notification key must be nonempty")
        if self.severity not in get_args(EventSeverity.__value__):
            raise ValueError("Unknown operational event severity")
        if (
            not isinstance(self.context_version, int)
            or isinstance(self.context_version, bool)
            or self.context_version < 1
        ):
            raise ValueError("Context version must be positive")
        for value in self.context.values():
            if not isinstance(value, (str, int, float, bool)) and value is not None:
                raise ValueError("Operational context entries must be scalar")
        canonical_json_bytes(self.context)
