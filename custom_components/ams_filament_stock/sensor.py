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
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FilamentStock
from .const import CONF_REFILLS_ENABLED, DOMAIN
from .logic import spool_counts
from .print_costs import PrintCosts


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
    entities: list[SensorEntity] = [FilamentStockSensor(stock), *(CountSensor(stock, d) for d in SENSORS)]
    reg = er.async_get(hass)
    if entry.options.get(CONF_REFILLS_ENABLED):
        entities.append(SpoolsSensor(stock))
    elif eid := reg.async_get_entity_id("sensor", DOMAIN, "filament_stock_spools"):
        reg.async_remove(eid)  # refills off: no leftover entity
    if stock.costs:
        entities += [CostSensor(stock, d) for d in COST_SENSORS]
    else:
        # Print costs off: no leftover cost entities (they'd show as unavailable).
        for d in COST_SENSORS:
            if eid := reg.async_get_entity_id("sensor", DOMAIN, f"filament_stock_{d.key}"):
                reg.async_remove(eid)
    add(entities)


class _Base(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, stock: FilamentStock) -> None:
        self._stock = stock
        self._attr_device_info = stock.device_info

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._stock.add_listener(self.async_write_ha_state))
        if self._stock.costs:
            self.async_on_remove(self._stock.costs.add_listener(self.async_write_ha_state))


class FilamentStockSensor(_Base):
    """Main sensor: spools in stock (ordered not counted), the full list as attribute for the card."""

    _attr_name = None  # = the device name, "Filament stock" → sensor.filament_stock
    _attr_unique_id = "filament_stock"
    _attr_icon = "mdi:printer-3d-nozzle"
    _attr_state_class = SensorStateClass.MEASUREMENT
    # The list is big and its history is useless: keep it out of the recorder.
    _unrecorded_attributes = frozenset({"spools", "written_off", "last_unexpected", "ams", "costs"})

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
            "refills_enabled": bool(self._stock.entry.options.get(CONF_REFILLS_ENABLED, False)),
            "empty_spools": self._stock.data.get("empty_spools", 0),
        } | self._costs()

    def _costs(self) -> dict[str, Any]:
        """For the card; absent when print costs are off."""
        c = self._stock.costs
        if not c:
            return {}
        return {"costs": {
            "currency": self.hass.config.currency,
            "last": c.last,
            "current": c.current_eur,
            "prints": c.prints[:10],
            "prices": c.prices,
        }}


class CountSensor(_Base):
    entity_description: StockSensorDescription

    def __init__(self, stock: FilamentStock, description: StockSensorDescription) -> None:
        super().__init__(stock)
        self.entity_description = description
        self._attr_unique_id = f"filament_stock_{description.key}"

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self._stock)


class SpoolsSensor(_Base):
    """Physical spools you have (only with refills on): empty + in use + sealed with spool."""

    _attr_translation_key = "spools"
    _attr_unique_id = "filament_stock_spools"
    _attr_icon = "mdi:album"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def _counts(self) -> dict:
        return spool_counts(self._stock.data["spools"], self._stock.data.get("empty_spools", 0))

    @property
    def native_value(self) -> int:
        return self._counts()["total"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        c = self._counts()
        return {"empty": c["empty"], "in_use": c["in_use"], "sealed": c["sealed"]}


@dataclass(frozen=True, kw_only=True)
class CostSensorDescription(SensorEntityDescription):
    value: Callable[[PrintCosts], Any]
    attrs: Callable[[PrintCosts], dict[str, Any] | None] = lambda c: None


def _last_attrs(c: PrintCosts) -> dict[str, Any] | None:
    return dict(c.last) if c.last else None


COST_SENSORS = (
    CostSensorDescription(key="last_print_cost", translation_key="last_print_cost", icon="mdi:receipt-text",
                          device_class=SensorDeviceClass.MONETARY, suggested_display_precision=2,
                          value=lambda c: c.last["total_eur"] if c.last else None, attrs=_last_attrs),
    CostSensorDescription(key="current_print_cost", translation_key="current_print_cost", icon="mdi:printer-3d",
                          device_class=SensorDeviceClass.MONETARY, suggested_display_precision=2,
                          value=lambda c: round(c.current_eur, 2) if c.current_eur is not None else 0),
    CostSensorDescription(key="total_print_costs", translation_key="total_print_costs", icon="mdi:cash-multiple",
                          device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL,
                          suggested_display_precision=2, value=lambda c: round(c.total_eur, 2)),
)


class CostSensor(_Base):
    """Print costs; only created when print costs are turned on."""

    entity_description: CostSensorDescription
    _unrecorded_attributes = frozenset({"spools"})

    def __init__(self, stock: FilamentStock, description: CostSensorDescription) -> None:
        super().__init__(stock)
        self.entity_description = description
        self._attr_unique_id = f"filament_stock_{description.key}"

    @property
    def native_unit_of_measurement(self) -> str:
        return self.hass.config.currency

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self._stock.costs)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return self.entity_description.attrs(self._stock.costs)
