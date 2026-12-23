"""Filament stock: keeps a filament stock list in sync with the Bambu Lab AMS (via ha-bambulab)."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .const import (
    CARD,
    CONF_COSTS_ENABLED,
    CONF_NOTIFY,
    CONF_NOTIFY_ENABLED,
    CONF_REFILL_FIRST,
    CONF_REFILLS_ENABLED,
    CONF_TRACK_EMPTY,
    CONF_UNKNOWN_IS_REFILL,
    CONF_WRITE_OFF_G,
    DEFAULT_WRITE_OFF_G,
    DOMAIN,
    EVENT_UNEXPECTED,
    SYNC_SECONDS,
    URL_BASE,
)
from .costs import ams_key
from .logic import norm_hex, step, tray_grams
from .print_costs import PrintCosts

_LOGGER = logging.getLogger(__name__)
# One version, from the manifest (also used to bust the card cache).
VERSION: str = json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BUTTON, Platform.SENSOR]

SERVICES = {
    "add": vol.Schema({
        vol.Required("fid"): cv.string,
        vol.Required("type"): cv.string,
        vol.Required("hex"): cv.string,
        vol.Required("color"): cv.string,
        vol.Optional("count", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=50)),
        vol.Optional("status", default="sealed"): vol.In(["sealed", "ordered"]),
        vol.Optional("price"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1000)),
        vol.Optional("refill", default=False): cv.boolean,
    }),
    "finished": vol.Schema({vol.Required("id"): cv.string}),
    "remove_sealed": vol.Schema({vol.Required("fid"): cv.string, vol.Required("hex"): cv.string}),
    "set_weight": vol.Schema({
        vol.Required("id"): cv.string,
        vol.Required("g"): vol.All(vol.Coerce(int), vol.Range(min=0, max=5000)),
    }),
    "arrived": vol.Schema({vol.Optional("id", default=""): cv.string}),
    "set_refill": vol.Schema({vol.Optional("id", default=""): cv.string, vol.Required("refill"): cv.boolean}),
    "set_empty_spools": vol.Schema({vol.Required("count"): vol.All(vol.Coerce(int), vol.Range(min=0, max=999))}),
}
# Service name → action name in logic.step
ACTIONS = {"add": "add", "finished": "finished", "remove_sealed": "remove_sealed", "set_weight": "weight", "arrived": "arrived",
           "set_refill": "refill", "set_empty_spools": "empty_spools"}


def _ams_label(hass: HomeAssistant, entity_ids: list[str]) -> dict[str, str]:
    """Tray sensor → AMS name for the card ("3P", "2 Pro"), from the device registry.

    The model ("AMS 3P") is enough unless two AMS units share a model; then the
    device name is used. Without a device: the part after "AMS" in the friendly name.
    """
    ents, devs = er.async_get(hass), dr.async_get(hass)
    device_of: dict[str, Any] = {}
    for eid in entity_ids:
        ent = ents.async_get(eid)
        device_of[eid] = devs.async_get(ent.device_id) if ent and ent.device_id else None
    models = [d.model for d in {d.id: d for d in device_of.values() if d}.values()]
    labels = {}
    for eid, d in device_of.items():
        if d and d.model and models.count(d.model) == 1:
            name = d.model
        elif d:
            name = d.name_by_user or d.name or ""
        else:
            st = hass.states.get(eid)
            m = re.search(r"AMS (.+?) Tray \d+$", str(st.attributes.get("friendly_name", ""))) if st else None
            name = m.group(1) if m else ""
        labels[eid] = re.sub(r"^AMS[\s_]*", "", name)
    return labels


def _ams_keys(hass: HomeAssistant, entity_ids: list[str]) -> dict[str, str | None]:
    """Tray sensor → how print_weight names its AMS ('1', '3P'), from ha-bambulab's device name."""
    ents, devs = er.async_get(hass), dr.async_get(hass)
    out = {}
    for eid in entity_ids:
        ent = ents.async_get(eid)
        dev = devs.async_get(ent.device_id) if ent and ent.device_id else None
        out[eid] = ams_key(dev.name) if dev else None
    return out


def read_trays(hass: HomeAssistant) -> tuple[list[dict], set[str], dict[str, dict]]:
    """The AMS trays, found by their tray_uuid attribute.

    Returns (slots holding a Bambu spool, tray sensors that are available, where each uuid sits).
    Not a slot: unavailable/unknown, empty, no RFID (uuid of zeros) and sensor.*_active_tray
    (a copy of the active tray).
    """
    slots, available = [], set()
    for st in hass.states.async_all("sensor"):
        a = st.attributes
        if "tray_uuid" not in a or st.entity_id.endswith("_active_tray"):
            continue
        if st.state in ("unavailable", "unknown"):
            continue
        available.add(st.entity_id)
        uuid = str(a.get("tray_uuid") or "")
        if a.get("empty") is True or not uuid.replace("0", "") or not a.get("filament_id"):
            continue
        try:
            size_g = float(a.get("tray_weight") or 0)
        except (TypeError, ValueError):
            size_g = 0.0
        slots.append({
            "uuid": uuid,
            "fid": a.get("filament_id"),
            "type": str(a.get("name") or "").removeprefix("Bambu "),
            "hex": a.get("color"),
            "color": a.get("color_name"),
            "g": tray_grams(a),
            "entity": st.entity_id,
            "slot": a.get("slot"),
            "size_g": size_g if size_g > 0 else 1000.0,
        })
    labels = _ams_label(hass, [sl["entity"] for sl in slots])
    where = {sl["uuid"]: {"ams": labels.get(sl["entity"], ""), "slot": sl["slot"]} for sl in slots}
    return slots, available, where


class FilamentStock:
    """The stock list: stored in .storage/ams_filament_stock, changed only through run()."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self.data: dict[str, Any] = {"spools": [], "started": False, "written_off": [], "empty_spools": 0}
        self.last_unexpected: dict | None = None
        self.where: dict[str, dict] = {}  # uuid → {ams, slot} for spools in an AMS at the last run
        self.trays: dict[str, dict] = {}  # tray entity → {ams, key, slot, uuid, size_g} at the last run
        self.tray_entities: set[str] = set()  # every available tray sensor (also empty / no RFID / external)
        self.costs: PrintCosts | None = None  # set when print costs are turned on
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        stored = await self.store.async_load()
        if stored:
            self.data.update({k: stored[k] for k in ("spools", "started", "written_off", "empty_spools") if k in stored})

    @callback
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    async def run(self, action: dict) -> None:
        now = dt_util.now()
        slots, available, where = read_trays(self.hass)
        opts = self.entry.options
        out = step(
            self.data["spools"], slots, action, now.strftime("%Y-%m-%d"),
            str(int(now.timestamp() * 1000)), self.data["started"], self.data["written_off"],
            int(opts.get(CONF_WRITE_OFF_G, DEFAULT_WRITE_OFF_G)),
            available,
            refills=bool(opts.get(CONF_REFILLS_ENABLED, False)),
            track_empty=bool(opts.get(CONF_TRACK_EMPTY, True)),
            refill_first=bool(opts.get(CONF_REFILL_FIRST, True)),
            unknown_is_refill=bool(opts.get(CONF_UNKNOWN_IS_REFILL, False)),
            empty_spools=int(self.data.get("empty_spools", 0)),
        )
        unexpected = out.pop("unexpected")
        changed = out != self.data or where != self.where
        self.where = where
        self.tray_entities = available
        keys = _ams_keys(self.hass, [sl["entity"] for sl in slots])
        self.trays = {
            sl["entity"]: {"ams": where[sl["uuid"]]["ams"], "key": keys.get(sl["entity"]), "slot": sl["slot"],
                           "uuid": sl["uuid"], "size_g": sl["size_g"]}
            for sl in slots
        }
        if out != self.data:
            self.data = out
            self.store.async_delay_save(lambda: self.data, 1)
        for u in unexpected:
            self.last_unexpected = {**u, "time": now.isoformat()}
            await self._report(u)
        if changed or unexpected:
            for cb in list(self._listeners):
                cb()
        if self.costs and action.get("action") == "sync":
            await self.costs.tick(self)

    @property
    def in_ams(self) -> int:
        """Spools in the list that sit in an AMS right now."""
        return sum(1 for s in self.data["spools"] if s.get("uuid") in self.where)

    def check(self, action: dict) -> None:
        """Refuse an action on a spool that isn't there, so the card can say so."""
        spools = self.data["spools"]
        a, sid = action["action"], action.get("id")
        if a in ("finished", "weight") and not any(s["id"] == sid for s in spools):
            raise ServiceValidationError(f"No spool with id {sid}")
        if a == "arrived" and sid and not any(s["id"] == sid and s["status"] == "ordered" for s in spools):
            raise ServiceValidationError(f"No ordered spool with id {sid}")
        if a == "refill" and sid and not any(s["id"] == sid and s["status"] != "open" for s in spools):
            raise ServiceValidationError(f"No sealed or ordered spool with id {sid}")
        if a == "remove_sealed" and not any(
            s["status"] == "sealed" and s["fid"] == action["fid"] and s["hex"] == norm_hex(action["hex"]) for s in spools
        ):
            raise ServiceValidationError("No sealed spool of that colour")

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name="Filament stock",
            manufacturer="mwevromans",
            model="Filament stock",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://github.com/mwevromans/filament-stock",
        )

    async def _report(self, u: dict) -> None:
        """A spool showed up that wasn't in stock as sealed: event + notification."""
        self.hass.bus.async_fire(EVENT_UNEXPECTED, u)
        if not self.entry.options.get(CONF_NOTIFY_ENABLED, True):
            return
        title = "Filament not in stock"
        message = f"{u['type']} {u['color']} wasn't in stock as sealed and was added as open."
        target = (self.entry.options.get(CONF_NOTIFY) or "").strip()
        if not target.startswith("notify."):
            persistent_notification.async_create(self.hass, message, title, f"{DOMAIN}_{u['uuid']}")
            return
        domain, _, service = target.partition(".")
        try:
            await self.hass.services.async_call(domain, service, {"title": title, "message": message})
        except Exception:  # noqa: BLE001 - a broken notify target must not stop the sync
            _LOGGER.exception("Could not send the filament notification via %s", target)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve and load the card, register the actions."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(Path(__file__).parent / "www"), True)]
    )
    add_extra_js_url(hass, f"{URL_BASE}/{CARD}?v={VERSION}")

    async def handle(call: ServiceCall) -> None:
        entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
        if not entries:
            raise ServiceValidationError("Filament stock is not set up")
        stock: FilamentStock = entries[0].runtime_data
        action = {"action": ACTIONS[call.service], **call.data}
        price = action.pop("price", None)
        if price is not None and stock.costs:
            stock.costs.set_price(action["fid"], price)
        stock.check(action)
        await stock.run(action)

    for name, schema in SERVICES.items():
        hass.services.async_register(DOMAIN, name, handle, schema)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    stock = FilamentStock(hass, entry)
    await stock.async_load()
    if entry.options.get(CONF_COSTS_ENABLED):
        stock.costs = PrintCosts(hass, entry)
        await stock.costs.async_load()
    entry.runtime_data = stock
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Print costs or refills switched on or off: reload, so their entities come and go. Any other
    # setting (prices, notify, write-off, the refill settings) is read live: just sync, no reload, no
    # unavailable blip in the logbook.
    costs_on = stock.costs is not None
    refills_on = bool(entry.options.get(CONF_REFILLS_ENABLED))

    async def options_updated(_hass: HomeAssistant, _entry: ConfigEntry) -> None:
        if bool(_entry.options.get(CONF_COSTS_ENABLED)) != costs_on or bool(
            _entry.options.get(CONF_REFILLS_ENABLED)
        ) != refills_on:
            await hass.config_entries.async_reload(entry.entry_id)
        else:
            await stock.run({"action": "sync"})
            # The sensor shows refills_enabled: update it even when the stock didn't change.
            for cb in list(stock._listeners):
                cb()

    entry.async_on_unload(entry.add_update_listener(options_updated))

    async def sync(_now: Any = None) -> None:
        await stock.run({"action": "sync"})

    async def at_start(_hass: HomeAssistant) -> None:
        await sync()

    entry.async_on_unload(async_track_time_interval(hass, sync, timedelta(seconds=SYNC_SECONDS)))
    entry.async_on_unload(async_at_started(hass, at_start))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    stock: FilamentStock = entry.runtime_data
    await stock.store.async_save(stock.data)
    if stock.costs:
        await stock.costs.store.async_save(stock.costs.data)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Removing the integration also removes the stored list."""
    await Store(hass, 1, DOMAIN).async_remove()
    await Store(hass, 1, f"{DOMAIN}_costs").async_remove()
