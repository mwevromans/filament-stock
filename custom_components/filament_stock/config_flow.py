"""Config flow: one instance, with an optional notify action for 'not in stock' messages."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from .const import CONF_NOTIFY, DOMAIN


def _schema(hass: HomeAssistant, current: str) -> vol.Schema:
    targets = sorted(f"notify.{s}" for s in hass.services.async_services().get("notify", {}) if s != "send_message")
    return vol.Schema({
        vol.Optional(CONF_NOTIFY, description={"suggested_value": current}): SelectSelector(
            SelectSelectorConfig(options=targets, custom_value=True, mode=SelectSelectorMode.DROPDOWN)
        ),
    })


class FilamentStockConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="Filament stock", data={}, options={CONF_NOTIFY: user_input.get(CONF_NOTIFY, "")}
            )
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, ""))

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return FilamentStockOptionsFlow()


class FilamentStockOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={CONF_NOTIFY: user_input.get(CONF_NOTIFY, "")})
        return self.async_show_form(
            step_id="init", data_schema=_schema(self.hass, self.config_entry.options.get(CONF_NOTIFY, ""))
        )
