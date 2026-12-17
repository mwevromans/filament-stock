"""Button: all ordered spools arrived."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FilamentStock


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    add([AllArrivedButton(entry.runtime_data)])


class AllArrivedButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "all_arrived"
    _attr_unique_id = "filament_stock_all_arrived"
    _attr_icon = "mdi:package-down"

    def __init__(self, stock: FilamentStock) -> None:
        self._stock = stock
        self._attr_device_info = stock.device_info

    async def async_press(self) -> None:
        await self._stock.run({"action": "arrived"})
