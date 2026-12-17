"""Sensors: the stock list (for the card) plus counts and total weight."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FilamentStock


def _count(status: str) -> Callable[[FilamentStock], int]:
    return lambda st: sum(1 for s in st.data["spools"] if s["status"] == status)


def _total_kg(st: FilamentStock) -> float:
    g = sum(1000 if s["status"] == "sealed" else s["g"] for s in st.data["spools"] if s["status"] != "ordered")
    return round(g / 1000, 2)


@dataclass(frozen=True, kw_only=True)
class StockSensorDescription(SensorEntityDescription):
    value: Callable[[FilamentStock], Any]


SENSORS = (
    StockSensorDescription(key="sealed", translation_key="sealed", icon="mdi:package-variant-closed",
                           state_class=SensorStateClass.MEASUREMENT, value=_count("sealed")),
    StockSensorDescription(key="open", translation_key="open", icon="mdi:package-variant",
                           state_class=SensorStateClass.MEASUREMENT, value=_count("open")),
    StockSensorDescription(key="ordered", translation_key="ordered", icon="mdi:truck-delivery",
                           state_class=SensorStateClass.MEASUREMENT, value=_count("ordered")),
    StockSensorDescription(key="in_ams", translation_key="in_ams", icon="mdi:tray-full",
                           state_class=SensorStateClass.MEASUREMENT, value=lambda st: st.in_ams),
    StockSensorDescription(key="total", translation_key="total", device_class=SensorDeviceClass.WEIGHT,
                           native_unit_of_measurement=UnitOfMass.KILOGRAMS, suggested_display_precision=1,
                           state_class=SensorStateClass.MEASUREMENT, value=_total_kg),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    stock: FilamentStock = entry.runtime_data
    add([FilamentStockSensor(stock), *(CountSensor(stock, d) for d in SENSORS)])


class _Base(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, stock: FilamentStock) -> None:
        self._stock = stock
        self._attr_device_info = stock.device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._stock.add_listener(self.async_write_ha_state))


class FilamentStockSensor(_Base):
    """Main sensor: spools in stock (ordered not counted), the full list as attribute for the card."""

    _attr_name = None  # = the device name, "Filament stock" → sensor.filament_stock
    _attr_unique_id = "filament_stock"
    _attr_icon = "mdi:printer-3d-nozzle"
    _attr_state_class = SensorStateClass.MEASUREMENT
    # The list is big and its history is useless: keep it out of the recorder.
    _unrecorded_attributes = frozenset({"spools", "written_off", "last_unexpected", "ams"})

    @property
    def native_value(self) -> int:
        return sum(1 for s in self._stock.data["spools"] if s["status"] != "ordered")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "spools": self._stock.data["spools"],
            "written_off": self._stock.data["written_off"],
            # Where each spool sits right now, for the card's AMS badge: {uuid: {ams, slot}}
            "ams": self._stock.where,
            "last_unexpected": self._stock.last_unexpected,
        }


class CountSensor(_Base):
    entity_description: StockSensorDescription

    def __init__(self, stock: FilamentStock, description: StockSensorDescription) -> None:
        super().__init__(stock)
        self.entity_description = description
        self._attr_unique_id = f"filament_stock_{description.key}"

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self._stock)
