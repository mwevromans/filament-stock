"""Filament stock: all list logic, without Home Assistant imports (testable on its own).

A spool: {id, fid, type, hex, color, status, uuid, g, since, refill?}
  status: sealed, open or ordered (not delivered yet)
  refill: True = a coil without spool (only on sealed/ordered); missing = with spool
A slot (from the AMS): {uuid, fid, type, hex, color, g, entity}; g None = AMS doesn't know
  the weight; entity = the tray sensor it was read from.
A written-off entry: {uuid, slot}; slot = the tray sensor it sat in when written off (or None).

step() takes the current state and one action and returns the new state.
"""

from __future__ import annotations

from typing import Any

WRITE_OFF_G = 10
KEEP_WRITTEN_OFF = 50
FULL_G = 1000


def tray_grams(a: dict) -> int | None:
    """Grams left on a tray's spool, or None when the AMS doesn't estimate it.

    ha-bambulab 3.0+ reports remaining_weight_g; older versions only the percentage
    remain, so then: remain % × the spool size (tray_weight, default 1000 g).
    """
    remain = a.get("remain")
    if a.get("remain_enabled") is not True or not isinstance(remain, (int, float)) or remain < 0:
        return None
    weight = a.get("remaining_weight_g")
    if isinstance(weight, (int, float)):
        return round(weight)
    try:
        size = float(a.get("tray_weight") or 0)
    except (TypeError, ValueError):
        size = 0.0
    return round(remain * (size if size > 0 else FULL_G) / 100)


def norm_hex(h: Any) -> str:
    """Colour as #RRGGBB: upper case, no alpha channel."""
    return ("#" + str(h).replace("#", "")[:6]).upper()


def _off_entries(written_off: list) -> list[dict]:
    """Older versions stored plain uuids; now {uuid, slot}."""
    out = []
    for e in written_off or []:
        out.append({"uuid": e, "slot": None} if isinstance(e, str) else {"uuid": e["uuid"], "slot": e.get("slot")})
    return out


def _new_spool(seed_id: str, src: dict, status: str, g: int, today: str) -> dict:
    return {
        "id": seed_id, "fid": src["fid"], "type": src["type"], "hex": norm_hex(src["hex"]),
        "color": src["color"], "status": status, "uuid": src.get("uuid"), "g": g, "since": today,
    } | ({"refill": True} if src.get("refill") else {})


def spool_counts(spools: list[dict], empty_spools: int) -> dict:
    """Physical spools you have: empty + in use (open) + sealed with spool. Refills and ordered: none."""
    in_use = sum(1 for s in spools if s["status"] == "open")
    sealed = sum(1 for s in spools if s["status"] == "sealed" and not s.get("refill"))
    empty = max(0, int(empty_spools))
    return {"total": empty + in_use + sealed, "empty": empty, "in_use": in_use, "sealed": sealed}


def _oldest(lst: list[dict], status: str, fid: str, hx: str, prefer_refill: bool | None = None) -> int:
    """Index of the oldest spool with this status, filament and colour; -1 if none.

    prefer_refill: True = a refill goes first, False = a spool with spool goes first
    (whatever their age); None = only age counts.
    """
    def rank(s: dict) -> tuple:
        first = prefer_refill is None or bool(s.get("refill")) == prefer_refill
        return (not first, s["since"])

    best = -1
    for i, s in enumerate(lst):
        if s["status"] == status and s["fid"] == fid and s["hex"] == hx and (best < 0 or rank(s) < rank(lst[best])):
            best = i
    return best


def step(
    spools: list[dict],
    slots: list[dict],
    action: dict,
    today: str,
    seed: str,
    started: bool,
    written_off: list,
    write_off_g: int = WRITE_OFF_G,
    available: set[str] | None = None,
    *,
    refills: bool = False,
    track_empty: bool = True,
    refill_first: bool = True,
    unknown_is_refill: bool = False,
    empty_spools: int = 0,
) -> dict:
    """Run one action. Returns {spools, unexpected, started, written_off, empty_spools}.

    - started: False until the first sync that sees AMS slots. That first sync
      adopts the spools in the AMS as open, silently; otherwise every spool
      already loaded would be reported as unexpected.
    - written_off: spools written off, so a spool that's still in the AMS isn't
      picked up again. An entry is dropped once its tray sensor is available and
      holds something else; while that tray (or its whole AMS) is unavailable it
      stays. Entries without a known tray are dropped once the uuid is gone from
      all slots. No slots at all (printer off) = nothing changes.
    - available: tray sensors that are available right now (also empty ones).
    - refills: refills and empty spools switched on. Then, with track_empty, opening
      a refill takes an empty spool and writing off an open spool gives one back;
      a new spool in the AMS opens a refill first (refill_first) or a spool with
      spool first (not refill_first). Off: only age counts and the count only
      changes through its own action.
    - unknown_is_refill: a spool that wasn't in stock at all counts as a refill on one
      of your empty spools (with refills and track_empty on): one empty spool fewer.
    """
    lst = [dict(s, hex=norm_hex(s.get("hex"))) for s in spools]
    off = _off_entries(written_off)
    unexpected: list[dict] = []
    slot_of = {sl["uuid"]: sl.get("entity") for sl in slots}
    base = len(spools)
    n = 0
    opened_refills = 0
    freed = 0
    prefer = refill_first if refills else None

    def opened(s: dict, **change: Any) -> dict:
        """s becomes open: a refill now sits on a spool, so it is no refill any more."""
        nonlocal opened_refills
        if s.get("refill"):
            opened_refills += 1
            change["refill"] = False
        return dict(s, status="open", **change)

    def new_id() -> str:
        nonlocal n
        i = f"{seed}-{base + n}"
        n += 1
        return i

    def write_off(uuid: str | None) -> None:
        if uuid and uuid not in [e["uuid"] for e in off]:
            off.append({"uuid": uuid, "slot": slot_of.get(uuid)})

    a = action.get("action")

    if a == "sync" and not started and slots:
        # First sync with the printer on: adopt what's in the AMS, silently.
        known = {s.get("uuid") for s in lst}
        for sl in slots:
            if sl["uuid"] in known:
                continue
            lst.append(_new_spool(new_id(), sl, "open", sl["g"] if sl["g"] is not None else FULL_G, today))
            known.add(sl["uuid"])
        started = True

    elif a == "sync":
        if slots:
            here = set(slot_of)
            avail = available if available is not None else {sl.get("entity") for sl in slots}
            off = [
                e for e in off
                if e["uuid"] in here or (e["slot"] is not None and e["slot"] not in avail)
            ]
        off_uuids = {e["uuid"] for e in off}
        for sl in slots:
            if sl["uuid"] in off_uuids:
                continue
            hx = norm_hex(sl["hex"])
            if any(s.get("uuid") == sl["uuid"] for s in lst):
                # Known spool: weight only goes down. The AMS reports a used
                # spool it has never tracked as full, and that would overwrite
                # a manual correction.
                if sl["g"] is not None:
                    lst = [dict(s, g=min(s["g"], sl["g"])) if s.get("uuid") == sl["uuid"] else s for s in lst]
                continue
            if not started:
                continue
            if sl["g"] is not None and sl["g"] <= write_off_g:
                # An unknown spool that is already empty: never open a sealed one for it.
                write_off(sl["uuid"])
                off_uuids.add(sl["uuid"])
                continue
            g = sl["g"] if sl["g"] is not None else FULL_G
            # New spool: open the oldest sealed spool of the same type and colour;
            # none sealed, then the oldest ordered one (it obviously arrived).
            i = _oldest(lst, "sealed", sl["fid"], hx, prefer)
            if i < 0:
                i = _oldest(lst, "ordered", sl["fid"], hx, prefer)
            if i >= 0:
                lst[i] = opened(lst[i], uuid=sl["uuid"], g=g, since=today)
            else:
                # Not in stock at all: add it as open, and report it.
                lst.append(_new_spool(new_id(), sl, "open", g, today))
                if unknown_is_refill:
                    opened_refills += 1
                unexpected.append({"uuid": sl["uuid"], "type": sl["type"], "color": sl["color"], "hex": hx})

    elif a == "add":
        status = "ordered" if action.get("status") == "ordered" else "sealed"
        for _ in range(int(action.get("count", 1) or 0)):
            lst.append(_new_spool(new_id(), {**action, "uuid": None}, status, FULL_G, today))

    elif a == "finished":
        for s in lst:
            if s["id"] == action["id"]:
                write_off(s.get("uuid"))
                if s["status"] == "open":
                    freed += 1
        lst = [s for s in lst if s["id"] != action["id"]]

    elif a == "weight":
        # Manual remaining weight. A sealed spool is then in use, so it becomes open.
        lst = [
            (opened(s, g=int(action["g"])) if s["status"] != "open" else dict(s, g=int(action["g"])))
            if s["id"] == action["id"] else s
            for s in lst
        ]

    elif a == "arrived":
        # Ordered spool delivered: becomes sealed. With an id one spool, without all.
        want = action.get("id") or ""
        lst = [
            dict(s, status="sealed", since=today) if s["status"] == "ordered" and want in ("", s["id"]) else s
            for s in lst
        ]

    elif a == "remove_sealed":
        # Remove the newest sealed spool of that colour.
        hx = norm_hex(action["hex"])
        best = -1
        for i, s in enumerate(lst):
            if s["status"] == "sealed" and s["fid"] == action["fid"] and s["hex"] == hx and (
                best < 0 or s["since"] >= lst[best]["since"]
            ):
                best = i
        if best >= 0:
            del lst[best]

    elif a == "refill":
        # Refill or with spool: one sealed/ordered spool, or without id all of them.
        want = action.get("id") or ""
        lst = [
            dict(s, refill=bool(action["refill"])) if s["status"] != "open" and want in ("", s["id"]) else s
            for s in lst
        ]

    elif a == "empty_spools":
        empty_spools = int(action["count"])

    # Write off: open spools at write_off_g (default 10 g) or less leave the list.
    kept = []
    for s in lst:
        if s["status"] == "open" and s["g"] <= write_off_g:
            write_off(s.get("uuid"))
            freed += 1
        else:
            kept.append(s)

    if refills and track_empty:
        empty_spools += freed - opened_refills
    return {
        "spools": kept, "unexpected": unexpected, "started": started, "written_off": off[-KEEP_WRITTEN_OFF:],
        "empty_spools": max(0, int(empty_spools)),
    }
