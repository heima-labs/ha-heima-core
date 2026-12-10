"""HA rejects omitted command fields before V3 handlers index them."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import (
    apply_websocket,
    change_set_websocket,
    object_websocket,
    preview_websocket,
    reaction_governance_websocket,
)


class _API:
    def __init__(self):
        self.schemas = {}

    def websocket_command(self, schema):
        self.schemas[schema["type"]] = schema
        return lambda handler: handler

    def require_admin(self, handler):
        return handler

    def async_response(self, handler):
        return handler

    def async_register_command(self, _hass, _handler):
        pass


class _Required:
    def __init__(self, schema):
        self.schema = schema

    def __hash__(self):
        return hash(self.schema)

    def __eq__(self, other):
        return isinstance(other, _Required) and self.schema == other.schema


@pytest.fixture
def schemas(monkeypatch):
    api = _API()
    storage = SimpleNamespace(Store=lambda *_args: object())
    for module in (
        apply_websocket,
        change_set_websocket,
        object_websocket,
        preview_websocket,
        reaction_governance_websocket,
    ):
        monkeypatch.setattr(
            module,
            "import_module",
            lambda name: (
                api
                if name == "homeassistant.components.websocket_api"
                else storage
                if name == "homeassistant.helpers.storage"
                else SimpleNamespace(Required=_Required, Optional=lambda key, **_kwargs: key)
            ),
        )
    runtime = SimpleNamespace()
    for register in (
        apply_websocket.register_apply_websocket,
        change_set_websocket.register_validate_edit_websocket,
        object_websocket.register_object_websocket,
        preview_websocket.register_preview_websocket,
        reaction_governance_websocket.register_reaction_governance_websocket,
    ):
        register(object(), runtime)
    return api.schemas


_REQUIRED = {
    "change_set/apply": ("change_set", "impact_fingerprint", "operation_id"),
    "change_set/preview": ("change_set",),
    "change_set/validate_edit": ("edit", "change_set"),
    "objects/list": ("object_kind",),
    "objects/get": ("object_kind", "object_id"),
    "forms/schema": ("object_kind",),
    "forms/template_prefill": ("template_id", "entity_id"),
    "goals/list": ("room_id",),
    "suggestions/dismiss": ("operation_id", "key"),
    "suggestions/restore": ("operation_id", "key"),
    "reactions/promote": (
        "operation_id",
        "correlation_id",
        "reaction_id",
        "expected_configuration_generation_id",
        "expected_authority_transition_id",
    ),
    "reactions/disable": (
        "operation_id",
        "correlation_id",
        "reaction_id",
        "expected_configuration_generation_id",
        "expected_authority_transition_id",
    ),
    "reactions/set_consent": (
        "operation_id",
        "correlation_id",
        "reaction_id",
        "expected_configuration_generation_id",
        "expected_authority_transition_id",
    ),
    "consent_authority/stage": (
        "operation_id",
        "correlation_id",
        "expected_authority_generation_id",
        "person_ids",
        "dispositions",
    ),
}


@pytest.mark.parametrize("command, required", _REQUIRED.items())
def test_directly_read_fields_are_required_in_schema(schemas, command, required):
    schema = schemas["heima/v3/" + command]
    required_fields = {key.schema for key in schema if isinstance(key, _Required)}
    assert set(required) <= required_fields
    if command == "change_set/apply":
        assert schema[_Required("impact_fingerprint")] is object
