"""Print costs in Home Assistant: finds the printers, ticks once a minute, stores prints, fires an event.

All arithmetic is in costs.py; this file only reads states and keeps the record.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEFAULT_PRICE,
    CONF_POWER_PRICE,
    CONF_POWER_PRICE_ENTITY,
    DEFAULT_PRICE,
    DEFAULT_POWER_PRICE,
    DOMAIN,
    EVENT_PRINT_FINISHED,
)
from .costs import ACTIVE, advance, filament_cost, minute_price, printer_watts, remember, with_remembered

if TYPE_CHECKING:
    from . import FilamentStock

KEEP_PRINTS = 50
# print_weight attributes that are not a tray
_NOT_TRAYS = {"unit_of_measurement", "device_class", "state_class", "friendly_name", "icon"}
_KEYS = ("print_status", "print_weight", "print_progress", "subtask_name")


class PrintCosts:
    """Costs per print, per printer. Stored in .storage/ams_filament_stock_costs."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}_costs")
        self.data: dict[str, Any] = {"runs": {}, "prev": {}, "prints": [], "total_eur": 0.0, "prices": {}}
        self.current_eur: float | None = None
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        stored = await self.store.async_load()
        if stored:
            self.data.update(stored)

    @callback
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _changed(self) -> None:
        self.store.async_delay_save(lambda: self.data, 1)
        for cb in list(self._listeners):
            cb()

    # --- what the sensors and the card read -------------------------------------------------
    @property
    def last(self) -> dict | None:
        return self.data["prints"][0] if self.data["prints"] else None

    @property
    def prints(self) -> list[dict]:
        return self.data["prints"]

    @property
    def total_eur(self) -> float:
        return self.data["total_eur"]

    @property
    def prices(self) -> dict[str, float]:
        return self.data["prices"]

    def set_price(self, fid: str, eur: float) -> None:
        self.data["prices"][fid] = round(float(eur), 2)
        self._changed()

    # --- the minute tick ----------------------------------------------------------------------
    def _printers(self, stock: FilamentStock) -> dict[str, dict]:
        """Printer device id → {model, trays, print_status, print_weight, print_progress, subtask_name}.

        A printer is the via_device of an AMS with a tray sensor, or the device of a tray sensor
        itself (the external spool sits on the printer). Uses every available tray sensor, so
        printers with only non-RFID spools or no AMS are found too."""
        ents, devs = er.async_get(self.hass), dr.async_get(self.hass)
        printers: dict[str, dict] = {}
        for entity in stock.tray_entities | set(stock.trays):
            ent = ents.async_get(entity)
            ams = devs.async_get(ent.device_id) if ent and ent.device_id else None
            pid = (ams.via_device_id or ams.id) if ams else None
            if not pid:
                continue
            if pid in printers:
                printers[pid]["trays"].add(entity)
                continue
            p = {"model": (devs.async_get(pid) or ams).model, "trays": {entity}}
            for e in er.async_entries_for_device(ents, pid):
                if e.translation_key in _KEYS:
                    p[e.translation_key] = e.entity_id
            printers[pid] = p
        return {pid: p for pid, p in printers.items() if "print_status" in p}

    def _state(self, entity_id: str | None) -> Any:
        st = self.hass.states.get(entity_id) if entity_id else None
        return st.state if st else None

    def _grams(self, p: dict) -> dict[str, float]:
        st = self.hass.states.get(p.get("print_weight", ""))
        if not st:
            return {}
        return {k: float(v) for k, v in st.attributes.items() if k not in _NOT_TRAYS and isinstance(v, (int, float))}

    def _progress(self, p: dict) -> float:
        return max(0.0, min(1.0, minute_price(self._state(p.get("print_progress")), 0.0) / 100))

    def _trays(self, stock: FilamentStock, p: dict) -> tuple[dict, dict]:
        """This printer's trays now, and the spool in each (only trays with a known spool)."""
        by_uuid = {s.get("uuid"): s for s in stock.data["spools"] if s.get("uuid")}
        trays = {e: t for e, t in stock.trays.items() if e in p["trays"]}
        spool_by_tray = {}
        for entity, t in trays.items():
            s = by_uuid.get(t["uuid"])
            if s:
                spool_by_tray[entity] = {"fid": s["fid"], "type": s["type"], "color": s.get("color"), "size_g": t["size_g"]}
        return trays, spool_by_tray

    def _filament(self, stock: FilamentStock, p: dict, share: float, run: dict | None) -> dict:
        trays, spool_by_tray = with_remembered(run, *self._trays(stock, p))
        opts = self.entry.options
        return filament_cost(
            self._grams(p), trays, spool_by_tray, self.data["prices"],
            float(opts.get(CONF_DEFAULT_PRICE, DEFAULT_PRICE)), share,
        )

    async def tick(self, stock: FilamentStock) -> None:
        opts = self.entry.options
        now = dt_util.now().isoformat()
        price = minute_price(
            self._state(opts.get(CONF_POWER_PRICE_ENTITY) or None),
            float(opts.get(CONF_POWER_PRICE, DEFAULT_POWER_PRICE)),
        )
        current, changed = None, False
        for pid, p in self._printers(stock).items():
            status = self._state(p["print_status"])
            before = self.data["runs"].get(pid)
            run, done = advance(before, self.data["prev"].get(pid), status, now, printer_watts(p["model"]), price)
            if run and str(status).lower() in ACTIVE:
                run = remember(run, *self._trays(stock, p))
            if status not in (None, "unavailable", "unknown"):
                self.data["prev"][pid] = str(status).lower()
            if run is None:
                self.data["runs"].pop(pid, None)
            else:
                self.data["runs"][pid] = run
            changed |= run != before
            if done:
                self._finish(stock, p, done)
            if run and str(status).lower() in ACTIVE:
                fil = self._filament(stock, p, self._progress(p), run)
                current = (current or 0.0) + run["power_eur"] + fil["eur"]
        if current != self.current_eur:
            self.current_eur = current
            changed = True
        if changed:
            self._changed()

    def _finish(self, stock: FilamentStock, p: dict, run: dict) -> None:
        share = 1.0 if run["outcome"] == "finish" else self._progress(p)
        fil = self._filament(stock, p, share, run)
        try:
            minutes = round((datetime.fromisoformat(run["end"]) - datetime.fromisoformat(run["start"])).total_seconds() / 60)
        except ValueError:
            minutes = None
        total = fil["eur"] + run["power_eur"]
        record = {
            "name": self._state(p.get("subtask_name")) or "",
            "outcome": run["outcome"],
            "start": run["start"],
            "end": run["end"],
            "minutes": minutes,
            "grams": round(fil["grams"], 1),
            "filament_eur": round(fil["eur"], 2),
            "kwh": round(run["kwh"], 3),
            "power_eur": round(run["power_eur"], 2),
            "total_eur": round(total, 2),
            "spools": [{**s, "grams": round(s["grams"], 1), "eur": round(s["eur"], 2)} for s in fil["spools"]],
        }
        self.data["prints"] = [record, *self.data["prints"]][:KEEP_PRINTS]
        self.data["total_eur"] = self.data["total_eur"] + total
        self.hass.bus.async_fire(EVENT_PRINT_FINISHED, record)
