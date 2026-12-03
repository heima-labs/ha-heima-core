"""Home Assistant diagnostics platform for Heima V3."""

from collections.abc import Callable
from typing import Protocol, cast

from . import DOMAIN
from .v3.adapters.ha.build_info import BuildIdentity
from .v3.adapters.ha.diagnostics import build_diagnostics
from .v3.adapters.ha.startup import HAStartupRuntime


class _Hass(Protocol):
    data: dict[str, object]

    async def async_add_executor_job(self, target: Callable[[], object]) -> object: ...


async def async_get_config_entry_diagnostics(hass: _Hass, entry: object) -> dict[str, object]:
    """Return the same default-window export as the administrator query."""
    _ = entry
    data = hass.data
    return await build_diagnostics(
        hass,
        cast(HAStartupRuntime, data[DOMAIN]),
        cast(BuildIdentity, data["heima_build_identity"]),
    )
