"""Print costs: all arithmetic, without Home Assistant imports (testable on its own).

A run (a print in progress): {start, kwh, power_eur}.
Trays: {tray_entity: {ams, slot}}; spools per tray: {tray_entity: {fid, type, color, size_g}}.
"""

from __future__ import annotations

import re
from typing import Any

ACTIVE = {"running", "pause", "prepare"}
DONE = {"finish", "failed"}
IGNORE = {"unavailable", "unknown", "offline", ""}

# Rough average power while printing, per printer model (W). An estimate, not a meter.
WATTS: dict[str, int] = {
    "A1 mini": 60, "A1": 90, "P1P": 110, "P1S": 110, "P2S": 120,
    "X1": 130, "X1C": 130, "X1E": 140, "H2D": 180, "H2S": 160, "P3C": 150,
}
DEFAULT_WATTS = 120
FULL_G = 1000


def printer_watts(model: str | None) -> int:
    return WATTS.get(model or "", DEFAULT_WATTS)


def minute_price(value: Any, fallback: float) -> float:
    """The price entity's state as a number; anything else → the fixed price."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def ams_key(device_name: str | None) -> str | None:
    """What print_weight calls an AMS, from ha-bambulab's device name: '<printer>_AMS_1' → '1',
    '<printer>_AMS_3P' → '3P'."""
    m = re.match(r"^.*AMS[_ ](.+)$", device_name or "")
    return m.group(1).strip() if m else None


def tray_for_key(key: str, trays: dict[str, dict]) -> str | None:
    """'AMS 3P Tray 2', 'AMS 1 Tray 2' or 'AMS HT 1' (a print_weight attribute) → the tray entity
    with that AMS and slot. Numbered AMS units match on their key from the device name, rack units
    on either. An AMS HT holds one spool and has no tray number: 'AMS HT <n>' is device AMS_<127 + n>."""
    ht = re.match(r"^AMS HT (\d+)$", key.strip(), re.IGNORECASE)
    m = re.match(r"^AMS (.+) Tray (\d+)$", key.strip(), re.IGNORECASE)
    if ht:
        ams, slot = str(127 + int(ht.group(1))), 1
    elif m:
        ams, slot = m.group(1).strip().lower(), int(m.group(2))
    else:
        return None
    for entity, t in trays.items():
        names = {str(t.get("ams", "")).lower(), str(t.get("key") or "").lower()}
        if ams in names and t.get("slot") == slot:
            return entity
    return None


def filament_cost(
    grams_by_key: dict[str, float],
    trays: dict[str, dict],
    spool_by_tray: dict[str, dict],
    prices: dict[str, float],
    default_price: float,
    share: float = 1.0,
) -> dict:
    """Cost of the filament of one print. Unknown tray or spool → the default price per 1000 g."""
    spools, total_eur, total_g = [], 0.0, 0.0
    for key, grams in grams_by_key.items():
        g = float(grams) * share
        tray = tray_for_key(key, trays)
        sp = spool_by_tray.get(tray) if tray else None
        if sp:
            size = sp.get("size_g") or FULL_G
            eur = g * prices.get(sp["fid"], default_price) / size
            spools.append({"key": key, "fid": sp["fid"], "type": sp.get("type"), "color": sp.get("color"), "grams": g, "eur": eur})
        else:
            eur = g * default_price / FULL_G
            spools.append({"key": key, "fid": None, "type": None, "color": None, "grams": g, "eur": eur})
        total_eur += eur
        total_g += g
    return {"eur": total_eur, "grams": total_g, "spools": spools}


def remember(run: dict, trays: dict[str, dict], spool_by_tray: dict[str, dict]) -> dict:
    """Add the trays that hold a known spool this minute to the run, so a spool that is
    reloaded, unread or switched away before the end still gets its grams."""
    seen = {e: {k: t[k] for k in ("ams", "key", "slot") if k in t} for e, t in trays.items() if e in spool_by_tray}
    return {
        **run,
        "trays": {**run.get("trays", {}), **seen},
        "spools": {**run.get("spools", {}), **{e: spool_by_tray[e] for e in seen}},
    }


def with_remembered(run: dict | None, trays: dict[str, dict], spool_by_tray: dict[str, dict]) -> tuple[dict, dict]:
    """Trays and spools for the cost: what the run remembered, overruled by what is there now."""
    run = run or {}
    return {**run.get("trays", {}), **trays}, {**run.get("spools", {}), **spool_by_tray}


def advance(
    run: dict | None, prev: str | None, status: str | None, now_iso: str, watts: int, eur_per_kwh: float
) -> tuple[dict | None, dict | None]:
    """One minute. Returns (run after this minute, the finished run or None).

    - A print starts on a transition into ACTIVE from a state that isn't IGNORE.
    - Each minute ACTIVE with a run adds one minute of energy.
    - finish/failed closes a stored run, whatever came before (also after a restart).
    - IGNORE never starts, counts or finishes anything.
    """
    status = (status or "").lower()
    prev = (prev or "").lower()
    if status in IGNORE:
        return run, None
    if status in DONE:
        if run is None:
            return None, None
        return None, {**run, "end": now_iso, "outcome": status}
    if status in ACTIVE:
        if run is None:
            if prev in IGNORE or prev in ACTIVE:
                return None, None
            run = {"start": now_iso, "kwh": 0.0, "power_eur": 0.0}
        kwh = watts / 1000 / 60
        return {**run, "kwh": run["kwh"] + kwh, "power_eur": run["power_eur"] + kwh * eur_per_kwh}, None
    return run, None
