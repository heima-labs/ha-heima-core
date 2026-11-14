"""The packaged panel is public and uses only its committed bundle."""

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import panel


@pytest.mark.asyncio
async def test_panel_registers_public_static_bundle(monkeypatch):
    paths = []
    panels = []

    async def register_paths(configs):
        paths.extend(configs)

    http = SimpleNamespace(StaticPathConfig=lambda *args: args)

    async def register_panel(*args, **kwargs):
        panels.append((args, kwargs))

    custom = SimpleNamespace(async_register_panel=register_panel)
    monkeypatch.setattr(
        panel, "import_module", lambda name: http if name.endswith("http") else custom
    )

    executor_targets = []

    async def executor(target, *args):
        executor_targets.append(target)
        return target(*args)

    hass = SimpleNamespace(
        http=SimpleNamespace(async_register_static_paths=register_paths),
        async_add_executor_job=executor,
    )
    await panel.register_panel(hass)
    assert paths[0][0] == "/heima_static/heima-panel-v3.js"
    assert paths[0][1].endswith("/custom_components/heima/frontend/heima-panel-v3.js")
    assert paths[1][0] == "/heima_static/avatar"
    assert paths[1][1].endswith("/custom_components/heima/frontend/avatar")
    assert panels[0][1]["frontend_url_path"] == "heima"
    bundle_bytes = Path(paths[0][1]).read_bytes()
    version = hashlib.sha256(bundle_bytes).hexdigest()[:16]
    assert panels[0][1]["module_url"] == f"{paths[0][0]}?v={version}"
    assert panels[0][1]["require_admin"] is False
    assert len(executor_targets) == 3
    assert executor_targets[-1].__name__ == "_bundle_version"


FRONTEND = Path(panel.__file__).resolve().parents[3] / "frontend"
STATES = ("vacation", "away", "guest", "sleeping", "working", "relax", "home")


@pytest.mark.spec("CA4-189/S8")
def test_avatar_assets_are_28_stills_and_7_animations_without_away_alarm():
    shipped = sorted(path.name for path in (FRONTEND / "avatar").iterdir())
    stills = [
        f"{season}_{state}.webp"
        for season in ("spring", "summer", "autumn", "winter")
        for state in STATES
    ]
    assert shipped == sorted([*stills, *(f"{state}.gif" for state in STATES)])


@pytest.mark.spec("CA4-189/S7")
def test_bundle_offers_the_avatar_animation_only_without_reduced_motion():
    bundle = (FRONTEND / "heima-panel-v3.js").read_text()
    assert bundle.count("prefers-reduced-motion") == 1
    assert 'media="(prefers-reduced-motion: no-preference)"' in bundle
