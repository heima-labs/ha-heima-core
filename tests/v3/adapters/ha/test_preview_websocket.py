"""Preview websocket uses staged candidates and HA's admin gate."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import (
    change_set_snapshot,
    preview_websocket,
)


class _Connection:
    def __init__(self, admin=True):
        self.user = SimpleNamespace(is_admin=admin)
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


class _WebsocketAPI:
    Required = staticmethod(lambda key: key)

    def __init__(self):
        self.handler = None

    def websocket_command(self, schema):
        assert schema == {"type": "heima/v3/change_set/preview", "change_set": dict}
        return lambda handler: handler

    def async_response(self, handler):
        return handler

    def require_admin(self, handler):
        async def guarded(hass, connection, message):
            if not connection.user.is_admin:
                connection.send_error(message["id"], "unauthorized", "Admin required")
                return
            await handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.handler = handler


def _room_change_set():
    return {
        "base_composed_generation_id": None,
        "edits": [
            {
                "owner_layer": "layer2",
                "object_kind": "room",
                "object_id": "living",
                "operation": "add",
                "expected_fingerprint": None,
                "payload": {
                    "room_id": "living",
                    "ha_area_id": None,
                    "display_name": "Living",
                    "floor": 0,
                    "enclosure": "interior",
                },
            }
        ],
    }


@pytest.mark.spec("CA4-239/S8")
@pytest.mark.spec("CA4-245/S46")
@pytest.mark.asyncio
async def test_preview_returns_complete_impact_and_non_admin_is_rejected_first(
    monkeypatch,
):
    api = _WebsocketAPI()
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))

    def imported(name):
        if name == "homeassistant.components.websocket_api":
            return api
        if name == "voluptuous":
            return api
        assert name == "homeassistant.helpers.area_registry"
        return area_registry

    monkeypatch.setattr(preview_websocket, "import_module", imported)
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    runtime = SimpleNamespace(stored_composition=None, active_composition=None)
    preview_websocket.register_preview_websocket(hass, runtime)
    admin = _Connection()
    await api.handler(hass, admin, {"id": 1, "change_set": _room_change_set()})
    result = admin.results[0][1]
    assert result["errors"] == []
    assert result["warnings"] == []
    assert result["base_composed_generation_id"] is None
    assert len(result["impact"]["candidate_layers"]) == 5
    assert len(result["impact_fingerprint"]) == 64
    assert {"field_path": "/floor", "old": None, "new": 0} in result["changes"][0]["fields"]

    invalid = _room_change_set()
    invalid["edits"][0]["payload"]["floor"] = True
    await api.handler(hass, admin, {"id": 3, "change_set": invalid})
    assert admin.results[1] == (
        3,
        {
            "changes": [],
            "warnings": [],
            "errors": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "room",
                    "object_id": "living",
                    "field_path": "/floor",
                    "code": "invalid_type",
                    "params": {},
                }
            ],
        },
    )

    two_rooms = _room_change_set()
    other = _room_change_set()["edits"][0]
    other["object_id"] = "study"
    other["payload"]["room_id"] = "study"
    other["payload"]["display_name"] = "Study"
    other["payload"]["floor"] = True
    two_rooms["edits"].append(other)
    await api.handler(hass, admin, {"id": 4, "change_set": two_rooms})
    assert admin.results[2][1]["errors"][0]["object_id"] == "study"
    assert [change["object_id"] for change in admin.results[2][1]["changes"]] == ["living"]

    two_rooms["edits"][0]["payload"]["floor"] = True
    await api.handler(hass, admin, {"id": 6, "change_set": two_rooms})
    assert admin.results[3][1] == {
        "changes": [],
        "warnings": [],
        "errors": [
            {
                "owner_layer": "layer2",
                "object_kind": "room",
                "object_id": "living",
                "field_path": "/floor",
                "code": "invalid_type",
                "params": {},
            },
            {
                "owner_layer": "layer2",
                "object_kind": "room",
                "object_id": "study",
                "field_path": "/floor",
                "code": "invalid_type",
                "params": {},
            },
        ],
    }
    two_rooms["edits"][0]["payload"]["floor"] = 0

    other["payload"]["floor"] = 0
    other["payload"]["ha_area_id"] = "missing"
    other["payload"]["display_name"] = None
    await api.handler(hass, admin, {"id": 5, "change_set": two_rooms})
    assert admin.results[4][1]["errors"] == [
        {
            "owner_layer": "layer2",
            "object_kind": "room",
            "object_id": "study",
            "field_path": "/ha_area_id",
            "code": "unknown_reference",
            "params": {"reference_kind": "ha_area"},
        }
    ]
    assert [change["object_id"] for change in admin.results[4][1]["changes"]] == ["living"]

    user = _Connection(admin=False)
    await api.handler(hass, user, {"id": 2, "change_set": _room_change_set()})
    assert user.errors[0][:2] == (2, "unauthorized")
    assert user.results == []


@pytest.mark.spec("CA4-239/S9")
@pytest.mark.parametrize(
    ("failed_kind", "reference_kind", "failure_code", "dependent"),
    [
        ("sensor", "occupancy_claim", "unknown_reference", True),
        ("guard_profile", "guard_profile", "unknown_reference", True),
        ("guard_profile", "guard_profile", "invalid_value", False),
        ("guard_profile", "ha_area", "unknown_reference", False),
    ],
)
@pytest.mark.asyncio
async def test_preview_omits_reference_error_caused_by_failed_edit(
    monkeypatch, failed_kind, reference_kind, failure_code, dependent
):
    from custom_components.heima.v3.runtime.staging_error import StagingFailure

    api = _WebsocketAPI()
    monkeypatch.setattr(preview_websocket, "import_module", lambda _name: api)

    def fail(change_set):
        edits = change_set["edits"]
        if any(edit["object_kind"] == failed_kind for edit in edits):
            raise StagingFailure("invalid_value", "/physical_evidence_vacancy", "bad edit").bind(
                "layer2" if failed_kind == "sensor" else "layer5", failed_kind, "living_motion"
            )
        raise StagingFailure(
            failure_code,
            "/canonical_descriptor_configuration/trigger/where",
            "missing occupancy",
            {"reference_kind": reference_kind},
        ).bind("layer5", "reaction", "light_goal")

    monkeypatch.setattr(preview_websocket, "decode_change_set", fail)
    runtime = SimpleNamespace(stored_composition=None, active_composition=None)
    preview_websocket.register_preview_websocket(SimpleNamespace(), runtime)
    change_set = {
        "base_composed_generation_id": None,
        "edits": [
            {
                "owner_layer": "layer2" if failed_kind == "sensor" else "layer5",
                "object_kind": failed_kind,
                "object_id": "living_motion",
                "payload": {
                    "fact_type": "occupancy.evidence.motion.living_motion",
                    "where": {
                        "scope": "room",
                        "room_id": "living",
                        "zone_id": None,
                        "room_ids": None,
                    },
                },
            },
            {
                "owner_layer": "layer5",
                "object_kind": "reaction",
                "object_id": "light_goal",
                "payload": {"subject": {"scope": "room", "room_id": "living"}},
            },
        ],
    }
    admin = _Connection()
    await api.handler(SimpleNamespace(), admin, {"id": 11, "change_set": change_set})
    expected_errors = [
        {
            "owner_layer": "layer2" if failed_kind == "sensor" else "layer5",
            "object_kind": failed_kind,
            "object_id": "living_motion",
            "field_path": "/physical_evidence_vacancy",
            "code": "invalid_value",
            "params": {},
        }
    ]
    if not dependent:
        expected_errors.append(
            {
                "owner_layer": "layer5",
                "object_kind": "reaction",
                "object_id": "light_goal",
                "field_path": "/canonical_descriptor_configuration/trigger/where",
                "code": failure_code,
                "params": {"reference_kind": reference_kind},
            }
        )
    assert admin.results == [
        (
            11,
            {"changes": [], "errors": expected_errors, "warnings": []},
        )
    ]


@pytest.mark.asyncio
async def test_preview_on_a_stale_base_answers_conflict(monkeypatch):
    from custom_components.heima.v3.runtime.staging_error import StaleChangeSetBase

    api = _WebsocketAPI()
    monkeypatch.setattr(preview_websocket, "import_module", lambda _name: api)

    def stale(_change_set, _active, *, consent_authority_person_ids):
        assert consent_authority_person_ids == ("p",)
        raise StaleChangeSetBase()

    async def authority_ids():
        return ("p",)

    monkeypatch.setattr(preview_websocket, "decode_successor_change_set", stale)
    runtime = SimpleNamespace(
        stored_composition=object(),
        active_composition=object(),
        consent_authority_person_ids=authority_ids,
    )
    preview_websocket.register_preview_websocket(SimpleNamespace(), runtime)
    admin = _Connection()
    await api.handler(SimpleNamespace(), admin, {"id": 9, "change_set": _room_change_set()})
    assert [error[:2] for error in admin.errors] == [(9, "conflict")]
    assert admin.results == []


@pytest.mark.asyncio
async def test_preview_unbound_typed_failure_is_invalid_format(monkeypatch):
    from custom_components.heima.v3.runtime.staging_error import StagingFailure

    api = _WebsocketAPI()
    monkeypatch.setattr(preview_websocket, "import_module", lambda _name: api)

    def fail(_request):
        raise StagingFailure("invalid_value", None, "candidate failure")

    monkeypatch.setattr(preview_websocket, "decode_change_set", fail)
    runtime = SimpleNamespace(stored_composition=None, active_composition=None)
    preview_websocket.register_preview_websocket(SimpleNamespace(), runtime)
    admin = _Connection()
    await api.handler(SimpleNamespace(), admin, {"id": 10, "change_set": _room_change_set()})
    assert [error[:2] for error in admin.errors] == [(10, "invalid_format")]
    assert admin.results == []
