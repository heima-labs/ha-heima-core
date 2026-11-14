"""Config flow that creates the Heima integration only (Layer 8 §2 L8-C1, §11).

All configuration happens in the panel's guided first start; the entry carries no data.
The manifest's `single_config_entry` makes Home Assistant refuse a second entry.
"""

from homeassistant.config_entries import ConfigFlow

from . import DOMAIN


class HeimaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Confirm, then create the single empty Heima entry."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Heima", data={})
