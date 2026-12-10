"""One health section for diagnostics and the administrator query."""

from typing import Protocol, cast

from ...runtime.health_projection import HealthProjection


class HealthHost(Protocol):
    data: dict[str, object]


def build_health_section(hass: HealthHost) -> dict[str, object]:
    projection = hass.data.get("heima_health")
    if projection is None:
        raise LookupError("Health projection is unavailable")
    health = cast(HealthProjection, projection)
    return {
        "state": health.state,
        "runtime_error_causes": list(health.runtime.causes),
        "persistence": {"write_failing": health.persistence.write_failing},
        "degradation_codes": list(health.degradation_codes),
    }
