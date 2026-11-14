"""The config flow creates only the single empty Heima entry (Layer 8 §2 L8-C1, §11)."""

import importlib
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

COMPONENT = Path(__file__).resolve().parents[4] / "custom_components" / "heima"


class _ConfigFlow:
    def __init_subclass__(cls, *, domain, **kwargs):
        super().__init_subclass__(**kwargs)
        cls.handler = domain

    def async_show_form(self, *, step_id):
        return {"type": "form", "step_id": step_id}

    def async_create_entry(self, *, title, data):
        return {"type": "create_entry", "title": title, "data": data}


@pytest.fixture
def config_flow(monkeypatch):
    entries = ModuleType("homeassistant.config_entries")
    entries.ConfigFlow = _ConfigFlow
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.config_entries", entries)
    monkeypatch.delitem(sys.modules, "custom_components.heima.config_flow", raising=False)
    return importlib.import_module("custom_components.heima.config_flow")


@pytest.mark.asyncio
async def test_user_step_confirms_then_creates_empty_entry(config_flow):
    flow = config_flow.HeimaConfigFlow()
    assert config_flow.HeimaConfigFlow.handler == "heima"
    assert await flow.async_step_user() == {"type": "form", "step_id": "user"}
    assert await flow.async_step_user({}) == {
        "type": "create_entry",
        "title": "Heima",
        "data": {},
    }


def test_manifest_declares_single_config_entry_flow():
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    assert manifest["config_flow"] is True
    assert manifest["single_config_entry"] is True


@pytest.mark.parametrize("name", ["strings.json", "translations/en.json", "translations/it.json"])
def test_config_texts_cover_user_step_and_single_instance_abort(name):
    config = json.loads((COMPONENT / name).read_text())["config"]
    assert set(config["step"]["user"]) == {"title", "description"}
    assert config["abort"]["single_instance_allowed"]
