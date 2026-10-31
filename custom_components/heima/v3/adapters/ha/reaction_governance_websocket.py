"""Authenticated Layer-8 Reaction authority and consent commands."""

from importlib import import_module
from typing import Protocol, cast

from ...runtime.reaction_authority import (
    AuthorityCommand,
    ConsentAuthorityRequest,
    GovernanceCommandResult,
    ReactionAuthorityRequest,
)
from .startup import HAStartupRuntime


class _User(Protocol):
    id: str
    is_admin: bool


class _Connection(Protocol):
    user: _User | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


def _result(result: GovernanceCommandResult) -> dict[str, object]:
    return {
        "operation_id": result.operation_id,
        "command_id": result.command_id,
        "outcome": result.outcome,
        "rejection_codes": list(result.rejection_codes),
        "readiness_codes": list(result.readiness_codes),
        "resulting_ref": result.resulting_ref,
    }


def _optional_id(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or not value:
        raise ValueError("Expected transition identity must be text or null")
    return value


def register_reaction_governance_websocket(
    hass: object, runtime: HAStartupRuntime
) -> None:
    """Expose immediate commands; actor identity always comes from HA."""
    api = import_module("homeassistant.components.websocket_api")

    def authority_handler(command: str):
        async def handle(
            _hass: object, connection: _Connection, message: dict[str, object]
        ) -> None:
            user = connection.user
            message_id = cast(int, message["id"])
            if user is None:
                connection.send_error(
                    message_id, "unauthorized", "HA authentication is required"
                )
                return
            try:
                expected = _optional_id(message["expected_authority_transition_id"])
                generation = message["expected_configuration_generation_id"]
                if type(generation) is not str or not generation:
                    raise ValueError("Expected configuration generation is required")
                consent = message.get("household_consent")
                if command == "set_consent":
                    if type(consent) is not bool:
                        raise ValueError("Consent must be boolean")
                elif consent is not None:
                    raise ValueError("Consent is only valid for set_consent")
                request = ReactionAuthorityRequest(
                    cast(AuthorityCommand, command),
                    cast(str, message["operation_id"]),
                    cast(str, message["correlation_id"]),
                    user.id,
                    cast(str, message["reaction_id"]),
                    generation,
                    expected,
                    consent,
                )
                result = await runtime.command_reaction_authority(
                    request, is_admin=user.is_admin
                )
            except ValueError as error:
                connection.send_error(message_id, "invalid_format", str(error))
                return
            except RuntimeError:
                connection.send_error(
                    message_id, "commit_failed", "Governance commit failed"
                )
                return
            connection.send_result(message_id, _result(result))

        return handle

    for suffix, command in (
        ("promote", "promote"),
        ("disable", "disable"),
        ("set_consent", "set_consent"),
    ):
        api.async_register_command(
            hass,
            api.websocket_command(
                {
                    "type": "heima/v3/reactions/" + suffix,
                    "operation_id": str,
                    "correlation_id": str,
                    "reaction_id": str,
                    "expected_configuration_generation_id": str,
                    "expected_authority_transition_id": object,
                    **({"household_consent": bool} if command == "set_consent" else {}),
                }
            )(api.async_response(authority_handler(command))),
        )

    async def stage_authority(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        user = connection.user
        message_id = cast(int, message["id"])
        if user is None:
            connection.send_error(
                message_id, "unauthorized", "HA authentication is required"
            )
            return
        try:
            person_ids = message["person_ids"]
            dispositions = message["dispositions"]
            if type(person_ids) is not list or any(
                type(item) is not str for item in person_ids
            ):
                raise ValueError("Person ids must be text")
            if type(dispositions) is not list or any(
                type(item) is not dict
                or set(item) != {"reaction_id", "granted_by", "disposition"}
                or type(item["reaction_id"]) is not str
                or type(item["granted_by"]) is not str
                or item["disposition"]
                not in ("retain_current_consent", "revoke_current_consent")
                for item in dispositions
            ):
                raise ValueError("Consent dispositions are invalid")
            request = ConsentAuthorityRequest(
                cast(str, message["operation_id"]),
                cast(str, message["correlation_id"]),
                user.id,
                _optional_id(message["expected_authority_generation_id"]),
                tuple(person_ids),
                tuple(
                    (item["reaction_id"], item["granted_by"], item["disposition"])
                    for item in dispositions
                ),
            )
            result = await runtime.command_consent_authority(
                request, is_admin=user.is_admin
            )
        except ValueError as error:
            connection.send_error(message_id, "invalid_format", str(error))
            return
        except RuntimeError:
            connection.send_error(
                message_id, "commit_failed", "Governance commit failed"
            )
            return
        connection.send_result(message_id, _result(result))

    api.async_register_command(
        hass,
        api.websocket_command(
            {
                "type": "heima/v3/consent_authority/stage",
                "operation_id": str,
                "correlation_id": str,
                "expected_authority_generation_id": object,
                "person_ids": list,
                "dispositions": list,
            }
        )(api.async_response(stage_authority)),
    )
