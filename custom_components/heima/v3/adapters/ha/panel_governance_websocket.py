"""Role-filtered overview automations and resident consent requests."""

from importlib import import_module
from typing import Protocol, TypedDict

from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.house_avatar import meteorological_season, select_avatar_state
from ...runtime.panel_governance_projection import project_panel_governance
from .house_avatar_feed import HouseAvatarFeed
from .startup import HAStartupRuntime


class _User(Protocol):
    id: str
    is_admin: bool


class _Connection(Protocol):
    user: _User | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int


def _hold_names(hass: object, active: ChangeSetPreview | None) -> dict[str, str]:
    if active is None:
        return {}
    areas = import_module("homeassistant.helpers.area_registry").async_get(hass)
    return {
        room_id: room.display_name
        or getattr(areas.async_get_area(room.ha_area_id), "name", None)
        or room_id
        for room_id, room in active.registry.rooms.by_id.items()
    }


def register_panel_governance_websocket(
    hass: object, runtime: HAStartupRuntime, avatar: HouseAvatarFeed
) -> None:
    """Expose the implemented portions of existing Layer-8 queries."""
    api = import_module("homeassistant.components.websocket_api")
    dt_util = import_module("homeassistant.util.dt")

    def handler(kind: str):
        async def query(_hass: object, connection: _Connection, message: _Message) -> None:
            user = connection.user
            if user is None:
                connection.send_error(
                    message["id"], "unauthorized", "HA authentication is required"
                )
                return
            if runtime.stored_composition is not None and runtime.active_composition is None:
                connection.send_error(
                    message["id"], "not_ready", "Committed configuration has not been restaged"
                )
                return
            try:
                snapshot = await runtime.panel_governance_snapshot()
            except RuntimeError:
                connection.send_error(
                    message["id"], "not_ready", "Governance projection unavailable"
                )
                return
            overview, todo = project_panel_governance(
                snapshot,
                ha_user_id=user.id,
                is_admin=user.is_admin,
                locale=getattr(user, "language", None) or "en",
                avatar_state=select_avatar_state(avatar.facts),
                season=meteorological_season(
                    dt_util.now().date(),
                    hass.config.latitude,  # type: ignore[attr-defined]
                ),
                hold_names=_hold_names(hass, snapshot.active) if user.is_admin else {},
            )
            if kind == "todo" and todo is None:
                connection.send_error(message["id"], "unauthorized", "Resident role is required")
                return
            connection.send_result(message["id"], overview if kind == "overview" else todo)

        return query

    for kind in ("overview", "todo"):
        api.async_register_command(
            hass,
            api.websocket_command({"type": "heima/v3/" + kind})(api.async_response(handler(kind))),
        )
