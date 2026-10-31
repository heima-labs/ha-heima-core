"""Committed consent authority is published and restored as a session projection."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.reaction_authority import (
    ConsentAuthorityRequest,
)


@pytest.mark.asyncio
async def test_consent_authority_projection_survives_restart(tmp_path):
    path = tmp_path / "governance.sqlite3"
    runtime = await start_ha_runtime(path)
    person = SimpleNamespace(
        ha_person_id="person-1", household_role="resident", ha_user_id="resident-1"
    )
    runtime._publish_active(
        SimpleNamespace(
            registry=SimpleNamespace(persons=SimpleNamespace(persons=(person,)))
        )
    )
    try:
        assert await runtime.consent_authority_person_ids() == ()
        request = ConsentAuthorityRequest(
            "op-1", "corr-1", "admin-1", None, ("person-1",), ()
        )
        result = await runtime.command_consent_authority(request, is_admin=True)
        assert result.outcome == "applied"
        assert await runtime.consent_authority_person_ids() == ("person-1",)
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert await restarted.consent_authority_person_ids() == ("person-1",)
    finally:
        await restarted.aclose()
