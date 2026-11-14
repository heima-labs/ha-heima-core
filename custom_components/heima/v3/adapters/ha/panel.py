"""Register the bundled Layer-8 panel for every authenticated HA user."""

import hashlib
from importlib import import_module
from pathlib import Path


def _bundle_version(bundle: Path) -> str:
    if not bundle.is_file():
        raise FileNotFoundError(bundle)
    return hashlib.sha256(bundle.read_bytes()).hexdigest()[:16]


async def register_panel(hass: object) -> None:
    """Serve the bundled module and add its public sidebar entry."""
    http = await hass.async_add_executor_job(  # type: ignore[attr-defined]
        lambda: import_module("homeassistant.components.http")
    )
    panel_custom = await hass.async_add_executor_job(  # type: ignore[attr-defined]
        lambda: import_module("homeassistant.components.panel_custom")
    )
    bundle = Path(__file__).resolve().parents[3] / "frontend" / "heima-panel-v3.js"
    version = await hass.async_add_executor_job(  # type: ignore[attr-defined]
        _bundle_version, bundle
    )
    await hass.http.async_register_static_paths(  # type: ignore[attr-defined]
        [
            http.StaticPathConfig("/heima_static/heima-panel-v3.js", str(bundle), True),
            # Layer 8 §5.5 house avatar images (CA4-189).
            http.StaticPathConfig("/heima_static/avatar", str(bundle.parent / "avatar"), True),
        ]
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path="heima",
        webcomponent_name="heima-v3-panel",
        sidebar_title="Heima",
        sidebar_icon="mdi:home-outline",
        module_url=f"/heima_static/heima-panel-v3.js?v={version}",
        require_admin=False,
    )
