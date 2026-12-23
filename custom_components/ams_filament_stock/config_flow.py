"""Config flow: one instance. Settings: notifications, the write-off threshold, and opt-in print costs.

Step 1 has everything plus the print-costs and refills toggles; only when one is on, its own step
follows (prices, then the refill settings).
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_COSTS_ENABLED,
    CONF_DEFAULT_PRICE,
    CONF_NOTIFY,
    CONF_NOTIFY_ENABLED,
    CONF_POWER_PRICE,
    CONF_POWER_PRICE_ENTITY,
    CONF_REFILL_FIRST,
    CONF_REFILLS_ENABLED,
    CONF_TRACK_EMPTY,
    CONF_UNKNOWN_IS_REFILL,
    CONF_WRITE_OFF_G,
    DEFAULT_POWER_PRICE,
    DEFAULT_PRICE,
    DEFAULT_WRITE_OFF_G,
    DOMAIN,
)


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
        vol.Required(CONF_COSTS_ENABLED, default=current.get(CONF_COSTS_ENABLED, False)): BooleanSelector(),
        vol.Required(CONF_REFILLS_ENABLED, default=current.get(CONF_REFILLS_ENABLED, False)): BooleanSelector(),
    })


def _refills_schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_TRACK_EMPTY, default=current.get(CONF_TRACK_EMPTY, True)): BooleanSelector(),
        vol.Required(CONF_REFILL_FIRST, default=current.get(CONF_REFILL_FIRST, True)): BooleanSelector(),
        vol.Required(CONF_UNKNOWN_IS_REFILL, default=current.get(CONF_UNKNOWN_IS_REFILL, False)): BooleanSelector(),
    })


def _costs_schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_DEFAULT_PRICE, default=current.get(CONF_DEFAULT_PRICE, DEFAULT_PRICE)): NumberSelector(
            NumberSelectorConfig(min=0, max=200, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="€ / roll")
        ),
        vol.Required(CONF_POWER_PRICE, default=current.get(CONF_POWER_PRICE, DEFAULT_POWER_PRICE)): NumberSelector(
            NumberSelectorConfig(min=0, max=2, step=0.01, mode=NumberSelectorMode.BOX, unit_of_measurement="€ / kWh")
        ),
        vol.Optional(
            CONF_POWER_PRICE_ENTITY, description={"suggested_value": current.get(CONF_POWER_PRICE_ENTITY) or None}
        ): EntitySelector(EntitySelectorConfig(domain="sensor")),
    })


def _errors(user_input: dict[str, Any]) -> dict[str, str]:
    """Only notify actions: the field takes free text."""
    target = (user_input.get(CONF_NOTIFY) or "").strip()
    return {CONF_NOTIFY: "not_notify"} if target and not target.startswith("notify.") else {}


def _options(user_input: dict[str, Any], keep: dict[str, Any]) -> dict[str, Any]:
    """Step-1 values; earlier cost and refill values are kept, so they come back when switched on again."""
    kept = (CONF_DEFAULT_PRICE, CONF_POWER_PRICE, CONF_POWER_PRICE_ENTITY, CONF_TRACK_EMPTY, CONF_REFILL_FIRST,
            CONF_UNKNOWN_IS_REFILL)
    out = {k: keep[k] for k in kept if k in keep}
    out.update({
        CONF_NOTIFY_ENABLED: bool(user_input.get(CONF_NOTIFY_ENABLED, True)),
        CONF_NOTIFY: (user_input.get(CONF_NOTIFY) or "").strip(),
        CONF_WRITE_OFF_G: int(user_input.get(CONF_WRITE_OFF_G, DEFAULT_WRITE_OFF_G)),
        CONF_COSTS_ENABLED: bool(user_input.get(CONF_COSTS_ENABLED, False)),
        CONF_REFILLS_ENABLED: bool(user_input.get(CONF_REFILLS_ENABLED, False)),
    })
    return out


def _refill_options(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_TRACK_EMPTY: bool(user_input.get(CONF_TRACK_EMPTY, True)),
        CONF_REFILL_FIRST: bool(user_input.get(CONF_REFILL_FIRST, True)),
        CONF_UNKNOWN_IS_REFILL: bool(user_input.get(CONF_UNKNOWN_IS_REFILL, False)),
    }


def _cost_options(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_DEFAULT_PRICE: float(user_input.get(CONF_DEFAULT_PRICE, DEFAULT_PRICE)),
        CONF_POWER_PRICE: float(user_input.get(CONF_POWER_PRICE, DEFAULT_POWER_PRICE)),
        CONF_POWER_PRICE_ENTITY: user_input.get(CONF_POWER_PRICE_ENTITY) or "",
    }


class FilamentStockConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = _errors(user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            self._options = _options(user_input, {})
            if self._options[CONF_COSTS_ENABLED]:
                return await self.async_step_costs()
            return await self.async_step_refills()
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, user_input or {}), errors=errors)

    async def async_step_costs(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._options.update(_cost_options(user_input))
            return await self.async_step_refills()
        return self.async_show_form(step_id="costs", data_schema=_costs_schema({}))

    async def async_step_refills(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Only shown when refills are switched on."""
        if user_input is not None or not self._options[CONF_REFILLS_ENABLED]:
            if user_input is not None:
                self._options.update(_refill_options(user_input))
            return self.async_create_entry(title="Filament stock", data={}, options=self._options)
        return self.async_show_form(step_id="refills", data_schema=_refills_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return FilamentStockOptionsFlow()


class FilamentStockOptionsFlow(OptionsFlow):
    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = _errors(user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            self._options = _options(user_input, dict(self.config_entry.options))
            if self._options[CONF_COSTS_ENABLED]:
                return await self.async_step_costs()
            return await self.async_step_refills()
        current = user_input if user_input is not None else dict(self.config_entry.options)
        return self.async_show_form(step_id="init", data_schema=_schema(self.hass, current), errors=errors)

    async def async_step_costs(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._options.update(_cost_options(user_input))
            return await self.async_step_refills()
        return self.async_show_form(step_id="costs", data_schema=_costs_schema(dict(self.config_entry.options)))

    async def async_step_refills(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Only shown when refills are switched on."""
        if user_input is not None or not self._options[CONF_REFILLS_ENABLED]:
            if user_input is not None:
                self._options.update(_refill_options(user_input))
            return self.async_create_entry(data=self._options)
        return self.async_show_form(step_id="refills", data_schema=_refills_schema(dict(self.config_entry.options)))
