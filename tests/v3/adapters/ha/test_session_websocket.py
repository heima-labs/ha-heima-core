"""The V3 session command takes identity and admin authority from HA."""

import sys
from types import ModuleType, SimpleNamespace

import pytest

from custom_components import heima
from custom_components.heima.v3.adapters.ha import session_websocket
from custom_components.heima.v3.storage.storage_format import StorageFormatRefused


@pytest.mark.asyncio
async def test_arch_s13_setup_refusal_logs_one_error_without_traceback(
    monkeypatch, caplog, tmp_path
):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STOP = "stop"
    const.EVENT_HOMEASSISTANT_STARTED = "started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)
    monkeypatch.setattr(heima, "load_build_identity", lambda _path: object())

    async def refuse(_path):
        raise StorageFormatRefused(0, 1)

    monkeypatch.setattr(heima, "start_ha_runtime", refuse)

    class Hass:
        config = SimpleNamespace(path=lambda filename: str(tmp_path / filename))

        async def async_add_executor_job(self, target):
            return target()

    with caplog.at_level("ERROR"):
        assert not await heima.async_setup_entry(Hass(), object())
    errors = [record for record in caplog.records if record.name == heima.__name__]
    assert len(errors) == 1
    assert errors[0].exc_info is None
    assert "heima_v3.sqlite3" in errors[0].message
    assert "0" in errors[0].message and "1" in errors[0].message
    assert "Remove the file to start empty" in errors[0].message


class _ConfigEntries:
    def __init__(self):
        self.forwarded = []

    async def async_forward_entry_setups(self, entry, platforms):
        self.forwarded.append((entry, platforms))


class _Notifications:
    def __init__(
        self,
        _hass,
        _host,
        _clock,
        _texts,
        *,
        manifest_active,
        active_recipients,
        templates,
        active_rooms,
    ):
        self.closed = False

    def close(self):
        self.closed = True

    def on_runtime_health(self, _occurrence):
        pass

    def on_configuration_reconciliation(self, _occurrence):
        pass

    def attach_cycle(self, _request_cycle):
        pass

    async def rebuild_ready(self):
        pass


class _Connection:
    def __init__(self, user):
        self.user = user
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


class _WebsocketAPI:
    def __init__(self):
        self.commands = []

    def websocket_command(self, schema):
        assert schema == {"type": "heima/v3/session"}
        return lambda handler: handler

    def async_response(self, handler):
        return handler

    def async_register_command(self, hass, handler):
        self.commands.append((hass, handler))


def _handler(monkeypatch, stored_composition=None):
    api = _WebsocketAPI()
    monkeypatch.setattr(session_websocket, "import_module", lambda _: api)
    hass = object()
    session_websocket.register_session_websocket(
        hass,
        SimpleNamespace(stored_composition=stored_composition, active_composition=None),
        SimpleNamespace(panel_bundle_id="bundle-1"),
    )
    assert len(api.commands) == 1
    assert api.commands[0][0] is hass
    return api.commands[0][1], hass


@pytest.mark.asyncio
async def test_session_uses_authenticated_ha_admin_and_no_client_role(monkeypatch):
    handler, hass = _handler(monkeypatch)
    admin = _Connection(SimpleNamespace(id="ha-admin", is_admin=True))
    await handler(hass, admin, {"id": 7, "role": "resident"})
    assert admin.results == [
        (
            7,
            {
                "ha_user_id": "ha-admin",
                "actor": {"household_role": "none", "ha_admin": True},
                "roles": ["administrator"],
                "composed_generation_id": None,
                "panel_bundle_id": "bundle-1",
                "person_id": None,
                "recipient_id": None,
                "consent_authority": False,
            },
        )
    ]
    non_admin = _Connection(SimpleNamespace(id="ha-guest", is_admin=False))
    await handler(hass, non_admin, {"id": 8, "role": "administrator"})
    assert non_admin.results[0][1]["roles"] == []
    assert non_admin.results[0][1]["composed_generation_id"] is None
    assert non_admin.results[0][1]["actor"] == {
        "household_role": "none",
        "ha_admin": False,
    }


@pytest.mark.asyncio
async def test_session_rejects_missing_authentication_or_unrestaged_manifest(
    monkeypatch,
):
    handler, hass = _handler(monkeypatch)
    anonymous = _Connection(None)
    await handler(hass, anonymous, {"id": 3})
    assert anonymous.errors[0][:2] == (3, "unauthorized")
    assert anonymous.results == []

    handler, hass = _handler(monkeypatch, stored_composition=object())
    admin = _Connection(SimpleNamespace(id="ha-admin", is_admin=True))
    await handler(hass, admin, {"id": 4})
    assert admin.errors[0][:2] == (4, "not_ready")
    assert admin.results == []


@pytest.mark.asyncio
async def test_session_resolves_staged_resident_and_explicit_consent_authority(
    monkeypatch,
):
    api = _WebsocketAPI()
    monkeypatch.setattr(session_websocket, "import_module", lambda _: api)
    person = SimpleNamespace(ha_person_id="person-1", household_role="resident")

    async def authority_ids():
        return ("person-1",)

    active = SimpleNamespace(
        registry=SimpleNamespace(persons=SimpleNamespace(by_user_id={"resident-1": person})),
        producers=SimpleNamespace(manifest=SimpleNamespace(composed_generation_id="generation-1")),
    )
    runtime = SimpleNamespace(
        stored_composition=object(),
        active_composition=active,
        consent_authority_person_ids=authority_ids,
    )
    session_websocket.register_session_websocket(
        object(), runtime, SimpleNamespace(panel_bundle_id="bundle-1")
    )
    connection = _Connection(SimpleNamespace(id="resident-1", is_admin=False))
    await api.commands[0][1](object(), connection, {"id": 5})
    result = connection.results[0][1]
    assert result["roles"] == ["resident"]
    assert result["composed_generation_id"] == "generation-1"
    assert result["panel_bundle_id"] == "bundle-1"
    assert result["actor"] == {"household_role": "resident", "ha_admin": False}
    assert result["person_id"] == "person-1"
    assert result["consent_authority"] is True


class _ControlIngress:
    """Process-scoped call_service ingress stand-in: setup starts it once."""

    def __init__(self):
        self.started = 0
        self.closed = 0

    def start(self, _hass):
        self.started += 1

    def close(self):
        self.closed += 1


@pytest.mark.asyncio
async def test_ha_setup_registers_session_and_closes_failed_registration(monkeypatch, tmp_path):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STOP = "stop"
    const.EVENT_HOMEASSISTANT_STARTED = "started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)

    class Runtime:
        def __init__(self):
            self.closed = False
            self.stored_composition = None
            self.active_composition = None
            self.restage_mismatch = False
            self.writer_host = SimpleNamespace(listen_outcome=lambda _listener: lambda: None)
            self.cycle_clock = None
            self.active_listener = None

        def listen_active_composition(self, listener):
            self.active_listener = listener

        def listen_configuration_reconciliation(self, _listener):
            pass

        def listen_reaction_authority(self, _listener):
            return lambda: None

        async def aclose(self):
            self.closed = True

    runtime = Runtime()

    async def start(_path):
        return runtime

    monkeypatch.setattr(heima, "start_ha_runtime", start)
    monkeypatch.setattr(heima, "restage_first_start_composition", lambda hass, owner: None)
    registered = []
    monkeypatch.setattr(
        heima,
        "register_session_websocket",
        lambda hass, owner, identity: registered.append(owner),
    )
    monkeypatch.setattr(heima, "register_info_websocket", lambda hass, owner, identity: None)
    monkeypatch.setattr(heima, "register_diagnostics_websocket", lambda hass, owner, identity: None)
    monkeypatch.setattr(
        heima, "register_object_websocket", lambda hass, owner: registered.append(owner)
    )
    monkeypatch.setattr(
        heima,
        "register_validate_edit_websocket",
        lambda hass, owner: registered.append(owner),
    )
    monkeypatch.setattr(
        heima,
        "register_preview_websocket",
        lambda hass, owner: registered.append(owner),
    )
    monkeypatch.setattr(
        heima, "register_apply_websocket", lambda hass, owner: registered.append(owner)
    )
    monkeypatch.setattr(
        heima,
        "register_reaction_governance_websocket",
        lambda hass, owner: registered.append(owner),
    )
    monkeypatch.setattr(
        heima,
        "register_panel_governance_websocket",
        lambda hass, owner, avatar: registered.append(owner),
    )

    async def panel(_hass):
        return None

    monkeypatch.setattr(heima, "register_panel", panel)
    scheduled = []
    started = []
    created = []
    closed = []
    activated = []

    class FakeCycle:
        def __init__(
            self,
            _hass,
            _runtime,
            preview,
            *,
            control,
            notifications,
            resource_health,
            resource_refresh,
            initial_resource_budget,
        ):
            assert control is control_ingress
            assert isinstance(notifications, _Notifications)
            assert resource_health is not None
            assert resource_refresh is not None
            assert initial_resource_budget.capacity_bytes >= 32 * 1024**2
            self.preview = preview
            self.committed_states = object()
            self.pending = None
            created.append(self)

        def set_pending_composition(self, preview, on_swapped):
            self.pending = (preview, on_swapped)

        def start(self):
            started.append(self.preview)

        def request_cycle(self):
            pass

        async def aclose(self):
            closed.append(self)

    monkeypatch.setattr(heima, "HAActiveCycle", FakeCycle)

    class FakeResourceRefresh:
        def __init__(self, _owner, _publisher):
            pass

        async def bootstrap(self):
            pass

        def on_tick(self):
            pass

        async def aclose(self):
            pass

    monkeypatch.setattr(heima, "HAResourceHealthRefresh", FakeResourceRefresh)
    notification_owners = []

    class TrackedNotifications(_Notifications):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            notification_owners.append(self)

    monkeypatch.setattr(heima, "HASystemHealthNotifications", TrackedNotifications)
    control_ingress = _ControlIngress()
    monkeypatch.setattr(heima.HAControlContextIngress, "for_hass", lambda _hass: control_ingress)
    monkeypatch.setattr(
        heima.OccupancyEntityFeed,
        "activate",
        lambda _self, preview, states, avatar: activated.append((preview, states)),
    )
    monkeypatch.setattr(heima.ReactionAutomationFeed, "activate", lambda *_args: None)

    executor_targets = []

    async def executor(target):
        executor_targets.append(target)
        return target()

    bus_callbacks = {}
    hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda name: str(tmp_path / name)),
        bus=SimpleNamespace(
            async_listen_once=lambda event, callback: bus_callbacks.setdefault(event, callback)
        ),
        data={},
        states=SimpleNamespace(get=lambda _entity_id: None),
        loop=SimpleNamespace(call_soon_threadsafe=scheduled.append),
        async_add_executor_job=executor,
        config_entries=_ConfigEntries(),
    )
    entry = object()
    assert await heima.async_setup_entry(hass, entry)
    assert hass.config_entries.forwarded == [(entry, ("binary_sensor", "sensor"))]
    assert len(executor_targets) == 4
    assert executor_targets[2] is heima.load_notification_templates
    assert executor_targets[3] is heima.reaction_descriptor_labels
    assert registered == [runtime] * 7
    assert hass.data["heima"] is runtime
    preview = object()
    runtime.active_listener(preview)
    assert started == []
    scheduled.pop()()
    assert started == [preview]
    successor = object()
    runtime.active_listener(successor)
    scheduled.pop()()
    assert created == [created[0]]
    assert closed == []
    assert started == [preview]
    assert activated == [(preview, created[0].committed_states)]
    assert created[0].pending is not None
    pending_preview, on_swapped = created[0].pending
    assert pending_preview is successor
    on_swapped()
    assert activated[-1] == (successor, created[0].committed_states)

    async def panel_fail(_hass):
        raise RuntimeError("panel registration failed")

    monkeypatch.setattr(heima, "register_panel", panel_fail)
    hass.data.clear()
    assert await heima.async_setup_entry(hass, entry)
    assert hass.data["heima"] is runtime
    assert not runtime.closed
    assert hass.data["heima_health"] is not None
    await bus_callbacks["stop"](object())
    assert notification_owners[0].closed

    def fail(_hass, _runtime, _identity):
        raise RuntimeError("registration failed")

    monkeypatch.setattr(heima, "register_session_websocket", fail)
    hass.data.clear()
    assert not await heima.async_setup_entry(hass, entry)
    assert runtime.closed
    assert "heima" not in hass.data


@pytest.mark.asyncio
@pytest.mark.parametrize("restage_fails", [False, True])
@pytest.mark.parametrize("is_running", [False, True])
async def test_stored_composition_restages_after_ha_started(
    monkeypatch, tmp_path, restage_fails, is_running
):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STOP = "stop"
    const.EVENT_HOMEASSISTANT_STARTED = "started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)
    runtime = SimpleNamespace(
        stored_composition=object(),
        active_composition=None,
        restage_mismatch=False,
        writer_host=SimpleNamespace(listen_outcome=lambda _listener: lambda: None),
        cycle_clock=None,
        aclose=lambda: None,
        listen_active_composition=lambda _listener: None,
        listen_configuration_reconciliation=lambda _listener: None,
        listen_reaction_authority=lambda _listener: lambda: None,
    )

    async def start(_path):
        return runtime

    monkeypatch.setattr(heima, "start_ha_runtime", start)
    restaged = []
    steps = []

    async def restage(_hass, owner):
        restaged.append(owner)
        steps.append("restage")
        if restage_fails:
            raise RuntimeError("restage failed")

    class TrackedNotifications(_Notifications):
        async def rebuild_ready(self):
            steps.append("rebuild")

    monkeypatch.setattr(heima, "restage_first_start_composition", restage)
    for name in (
        "register_session_websocket",
        "register_object_websocket",
        "register_validate_edit_websocket",
        "register_preview_websocket",
        "register_apply_websocket",
        "register_reaction_governance_websocket",
        "register_panel_governance_websocket",
        "register_info_websocket",
        "register_diagnostics_websocket",
    ):
        monkeypatch.setattr(heima, name, lambda hass, owner, *_feeds: None)

    async def panel(_hass):
        return None

    monkeypatch.setattr(heima, "register_panel", panel)
    monkeypatch.setattr(heima, "HASystemHealthNotifications", TrackedNotifications)
    listeners = {}

    async def executor(target):
        return target()

    hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda name: str(tmp_path / name)),
        bus=SimpleNamespace(
            async_listen_once=lambda event, callback: listeners.setdefault(event, callback)
        ),
        data={},
        states=SimpleNamespace(get=lambda _entity_id: None),
        is_running=is_running,
        async_add_executor_job=executor,
        config_entries=_ConfigEntries(),
    )
    monkeypatch.setattr(heima.HAControlContextIngress, "for_hass", lambda _hass: _ControlIngress())
    assert await heima.async_setup_entry(hass, object())
    if not is_running:
        assert restaged == []
        assert steps == []
        await listeners["started"](None)
    assert restaged == [runtime]
    assert steps == ["restage", "rebuild"]
