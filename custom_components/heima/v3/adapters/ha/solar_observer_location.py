"""Capture the HA Sun observer location as a stable candidate source identity."""

from hashlib import sha256
from math import isfinite
from typing import Protocol

from ...contracts.canonical_json import canonical_json_bytes


class HAObserverConfig(Protocol):
    @property
    def latitude(self) -> float: ...

    @property
    def longitude(self) -> float: ...

    @property
    def elevation(self) -> float: ...


class HAObserverHome(Protocol):
    @property
    def config(self) -> HAObserverConfig: ...


def _coordinate(value: object, *, low: float, high: float, name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"HA Sun observer {name} must be a finite coordinate")
    normalized = float(value)
    if not isfinite(normalized) or not low <= normalized <= high:
        raise ValueError(f"HA Sun observer {name} must be a finite coordinate")
    return 0.0 if normalized == 0 else normalized


def capture_ha_solar_observer_location(hass: HAObserverHome) -> str:
    """Hash the same latitude, longitude and elevation fields used by HA Sun."""
    config = hass.config
    latitude = _coordinate(config.latitude, low=-90, high=90, name="latitude")
    longitude = _coordinate(config.longitude, low=-180, high=180, name="longitude")
    elevation = _coordinate(
        config.elevation, low=-float("inf"), high=float("inf"), name="elevation"
    )
    return sha256(canonical_json_bytes((latitude, longitude, elevation))).hexdigest()
