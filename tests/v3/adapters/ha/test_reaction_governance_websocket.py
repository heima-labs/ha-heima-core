"""Governance websocket uses HA identity and typed command results."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import reaction_governance_websocket
from custom_components.heima.v3.runtime.reaction_authority import (
    GovernanceCommandResult,
)


class API:
    Required = staticmethod(lambda key: key)

    def __init__(self):
        self.handlers = {}

    def websocket_command(self, schema):
        return lambda handler: self._remember(schema["type"], handler)

    def _remember(self, name, handler):
        self.handlers[name] = handler
        return handler

    def async_response(self, handler):
        return handler

    def async_register_command(self, _hass, _handler):
        pass


class Connection:
    def __init__(self, user):
        self.user = user
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


@pytest.mark.asyncio
async def test_promote_uses_authenticated_actor_and_reports_typed_result(monkeypatch):
    api = API()
    monkeypatch.setattr(reaction_governance_websocket, "import_module", lambda _: api)
    requests = []

    async def command(request, *, is_admin):
        requests.append((request, is_admin))
        return GovernanceCommandResult(request.operation_id, "promote", "applied", (), (), "head-1")

    reaction_governance_websocket.register_reaction_governance_websocket(
        object(), SimpleNamespace(command_reaction_authority=command)
    )
    connection = Connection(SimpleNamespace(id="ha-admin", is_admin=True))
    await api.handlers["heima/v3/reactions/promote"](
        object(),
        connection,
        {
            "id": 1,
            "operation_id": "op-1",
            "correlation_id": "corr-1",
            "actor_ref": "spoofed",
            "reaction_id": "reaction-1",
            "expected_configuration_generation_id": "generation-1",
            "expected_authority_transition_id": None,
        },
    )
    assert requests[0][0].actor_ref == "ha-admin"
    assert requests[0][1]
    assert connection.results[0][1]["resulting_ref"] == "head-1"


@pytest.mark.asyncio
async def test_set_consent_and_authority_staging_preserve_independent_roles(
    monkeypatch,
):
    api = API()
    monkeypatch.setattr(reaction_governance_websocket, "import_module", lambda _: api)
    calls = []

    async def reaction(request, *, is_admin):
        calls.append((request, is_admin))
        return GovernanceCommandResult(
            request.operation_id,
            "set_consent",
            "rejected",
            ("actor_unauthorized",),
            (),
            None,
        )

    async def authority(request, *, is_admin):
        calls.append((request, is_admin))
        return GovernanceCommandResult(
            request.operation_id,
            "stage_household_consent_authority",
            "applied",
            (),
            (),
            "authority-1",
        )

    reaction_governance_websocket.register_reaction_governance_websocket(
        object(),
        SimpleNamespace(command_reaction_authority=reaction, command_consent_authority=authority),
    )
    resident = Connection(SimpleNamespace(id="resident-1", is_admin=False))
    await api.handlers["heima/v3/reactions/set_consent"](
        object(),
        resident,
        {
            "id": 2,
            "operation_id": "op-2",
            "correlation_id": "corr-2",
            "reaction_id": "reaction-1",
            "expected_configuration_generation_id": "generation-1",
            "expected_authority_transition_id": "head-1",
            "household_consent": True,
        },
    )
    assert calls[0][0].actor_ref == "resident-1" and calls[0][1] is False
    assert resident.results[0][1]["rejection_codes"] == ["actor_unauthorized"]
    admin = Connection(SimpleNamespace(id="admin-1", is_admin=True))
    await api.handlers["heima/v3/consent_authority/stage"](
        object(),
        admin,
        {
            "id": 3,
            "operation_id": "op-3",
            "correlation_id": "corr-3",
            "expected_authority_generation_id": None,
            "person_ids": ["person-1"],
            "dispositions": [],
        },
    )
    assert calls[1][0].actor_ref == "admin-1" and calls[1][1] is True
    assert admin.results[0][1]["resulting_ref"] == "authority-1"
