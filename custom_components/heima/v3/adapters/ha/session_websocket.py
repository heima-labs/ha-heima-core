"""Authenticated Layer-8 session command at the Home Assistant websocket boundary."""

from importlib import import_module
from typing import Protocol, TypedDict

from ...contracts.fact_sources import UserActor
from .startup import HAStartupRuntime


class _HAUser(Protocol):
    id: str
    is_admin: bool


class _Connection(Protocol):
    user: _HAUser | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int


def register_session_websocket(hass: object, runtime: HAStartupRuntime) -> None:
    """Register one live HA command; the connection supplies user authority."""
    websocket_api = import_module("homeassistant.components.websocket_api")

    def session(_hass: object, connection: _Connection, message: _Message) -> None:
        user = connection.user
        message_id = message["id"]
        if user is None:
            connection.send_error(message_id, "unauthorized", "HA authentication is required")
            return
        if runtime.stored_composition is not None and runtime.active_composition is None:
            connection.send_error(
                message_id,
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        actor = UserActor("none", user.is_admin)
        connection.send_result(
            message_id,
            {
                "ha_user_id": user.id,
                "actor": {
                    "household_role": actor.household_role,
                    "ha_admin": actor.ha_admin,
                },
                "roles": ["administrator"] if user.is_admin else [],
                "person_id": None,
                "recipient_id": None,
                "consent_authority": False,
            },
        )

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command({"type": "heima/v3/session"})(session),
    )
