"""The sensor: number of spools in stock, with the full list as attribute (for the card)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FilamentStock


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    add([FilamentStockSensor(entry.runtime_data)])


class FilamentStockSensor(SensorEntity):
    """State = spools in stock (ordered ones not counted)."""

    _attr_name = "Filament stock"
    _attr_unique_id = "filament_stock"
    _attr_icon = "mdi:printer-3d-nozzle"
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    # The list is big and its history is useless: keep it out of the recorder.
    _unrecorded_attributes = frozenset({"spools", "written_off", "last_unexpected"})

    def __init__(self, stock: FilamentStock) -> None:
        self._stock = stock

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._stock.add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        return sum(1 for s in self._stock.data["spools"] if s["status"] != "ordered")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "spools": self._stock.data["spools"],
            "written_off": self._stock.data["written_off"],
            "last_unexpected": self._stock.last_unexpected,
        }
