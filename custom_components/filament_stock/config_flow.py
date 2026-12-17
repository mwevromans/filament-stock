"""Config flow: one instance. Settings: notifications and the write-off threshold."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_NOTIFY, CONF_NOTIFY_ENABLED, CONF_WRITE_OFF_G, DEFAULT_WRITE_OFF_G, DOMAIN


def _schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    targets = sorted(f"notify.{s}" for s in hass.services.async_services().get("notify", {}) if s != "send_message")
    return vol.Schema({
        vol.Required(CONF_NOTIFY_ENABLED, default=current.get(CONF_NOTIFY_ENABLED, True)): BooleanSelector(),
        vol.Optional(CONF_NOTIFY, description={"suggested_value": current.get(CONF_NOTIFY, "")}): SelectSelector(
            SelectSelectorConfig(options=targets, custom_value=True, mode=SelectSelectorMode.DROPDOWN)
        ),
        vol.Required(CONF_WRITE_OFF_G, default=current.get(CONF_WRITE_OFF_G, DEFAULT_WRITE_OFF_G)): NumberSelector(
            NumberSelectorConfig(min=0, max=100, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="g")
        ),
    })


def _options(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_NOTIFY_ENABLED: bool(user_input.get(CONF_NOTIFY_ENABLED, True)),
        CONF_NOTIFY: user_input.get(CONF_NOTIFY, "") or "",
        CONF_WRITE_OFF_G: int(user_input.get(CONF_WRITE_OFF_G, DEFAULT_WRITE_OFF_G)),
    }


class FilamentStockConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Filament stock", data={}, options=_options(user_input))
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, {}))

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return FilamentStockOptionsFlow()


class FilamentStockOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=_options(user_input))
        return self.async_show_form(step_id="init", data_schema=_schema(self.hass, dict(self.config_entry.options)))
