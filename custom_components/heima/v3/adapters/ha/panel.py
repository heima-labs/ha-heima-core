"""Register the bundled Layer-8 panel for every authenticated HA user."""

from importlib import import_module
from pathlib import Path


async def register_panel(hass: object) -> None:
    """Serve the bundled module and add its public sidebar entry."""
    http = await hass.async_add_executor_job(  # type: ignore[attr-defined]
        lambda: import_module("homeassistant.components.http")
    )
    panel_custom = await hass.async_add_executor_job(  # type: ignore[attr-defined]
        lambda: import_module("homeassistant.components.panel_custom")
    )
    bundle = Path(__file__).resolve().parents[3] / "frontend" / "heima-panel-v3.js"
    if not await hass.async_add_executor_job(bundle.is_file):  # type: ignore[attr-defined]
        raise FileNotFoundError(bundle)
    await hass.http.async_register_static_paths(  # type: ignore[attr-defined]
        [http.StaticPathConfig("/heima_static/heima-panel-v3.js", str(bundle), True)]
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path="heima",
        webcomponent_name="heima-v3-panel",
        sidebar_title="Heima",
        sidebar_icon="mdi:home-outline",
        module_url="/heima_static/heima-panel-v3.js",
        require_admin=False,
    )
