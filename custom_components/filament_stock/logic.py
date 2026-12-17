"""Filament stock: all list logic, without Home Assistant imports (testable on its own).

A spool: {id, fid, type, hex, color, status, uuid, g, since}
  status: sealed, open or ordered (not delivered yet: sync never opens it)
A slot (from the AMS): {uuid, fid, type, hex, color, g}; g None = AMS doesn't know the weight.

step() takes the current state and one action and returns the new state.
"""

from __future__ import annotations

from typing import Any

WRITE_OFF_G = 10
KEEP_WRITTEN_OFF = 50
FULL_G = 1000


def norm_hex(h: Any) -> str:
    """Colour as #RRGGBB: upper case, no alpha channel."""
    return ("#" + str(h).replace("#", "")[:6]).upper()


def step(
    spools: list[dict],
    slots: list[dict],
    action: dict,
    today: str,
    seed: str,
    started: bool,
    written_off: list[str],
    write_off_g: int = WRITE_OFF_G,
) -> dict:
    """Run one action. Returns {spools, unexpected, started, written_off}.

    - started: False until the first sync that sees AMS slots. That first sync
      adopts the spools in the AMS as open, silently; otherwise every spool
      already loaded would be reported as unexpected.
    - written_off: uuids of written-off spools (last 50). While such a spool is
      still in the AMS, sync skips that slot; otherwise it would open a sealed
      spool every minute. Once the uuid leaves the slots it is dropped: put
      back, it counts as new. No slots (printer off) = nothing changes.
    """
    lst = [dict(s, hex=norm_hex(s.get("hex"))) for s in spools]
    off = list(written_off or [])
    unexpected: list[dict] = []
    base = len(spools)
    n = 0

    def new_id() -> str:
        nonlocal n
        i = f"{seed}-{base + n}"
        n += 1
        return i

    a = action.get("action")

    if a == "sync" and not started and slots:
        # First sync with the printer on: adopt what's in the AMS, silently.
        known = {s.get("uuid") for s in lst}
        for sl in slots:
            if sl["uuid"] in known:
                continue
            lst.append({
                "id": new_id(), "fid": sl["fid"], "type": sl["type"], "hex": norm_hex(sl["hex"]),
                "color": sl["color"], "status": "open", "uuid": sl["uuid"],
                "g": sl["g"] if sl["g"] is not None else FULL_G, "since": today,
            })
            known.add(sl["uuid"])
        started = True

    elif a == "sync":
        if slots:
            uuids = [sl["uuid"] for sl in slots]
            off = [u for u in off if u in uuids]
        for sl in slots:
            if sl["uuid"] in off:
                continue
            hx = norm_hex(sl["hex"])
            known = [s for s in lst if s.get("uuid") == sl["uuid"]]
            if known:
                # Known spool: weight only goes down. The AMS reports a used
                # spool it has never tracked as full, and that would overwrite
                # a manual correction.
                if sl["g"] is not None:
                    lst = [dict(s, g=min(s["g"], sl["g"])) if s.get("uuid") == sl["uuid"] else s for s in lst]
                continue
            if not started:
                continue
            g = sl["g"] if sl["g"] is not None else FULL_G
            # New spool: open the oldest sealed spool of the same type and colour.
            best = -1
            for i, s in enumerate(lst):
                if s["status"] == "sealed" and s["fid"] == sl["fid"] and s["hex"] == hx and (
                    best < 0 or s["since"] < lst[best]["since"]
                ):
                    best = i
            if best >= 0:
                lst[best] = dict(lst[best], status="open", uuid=sl["uuid"], g=g, since=today)
            else:
                # No sealed spool of that colour: add it as open, and report it.
                lst.append({
                    "id": new_id(), "fid": sl["fid"], "type": sl["type"], "hex": hx, "color": sl["color"],
                    "status": "open", "uuid": sl["uuid"], "g": g, "since": today,
                })
                unexpected.append({"uuid": sl["uuid"], "type": sl["type"], "color": sl["color"], "hex": hx})

    elif a == "add":
        status = "ordered" if action.get("status") == "ordered" else "sealed"
        for _ in range(int(action.get("count", 1) or 0)):
            lst.append({
                "id": new_id(), "fid": action["fid"], "type": action["type"], "hex": norm_hex(action["hex"]),
                "color": action["color"], "status": status, "uuid": None, "g": FULL_G, "since": today,
            })

    elif a == "finished":
        off += [s["uuid"] for s in lst if s["id"] == action["id"] and s.get("uuid")]
        lst = [s for s in lst if s["id"] != action["id"]]

    elif a == "weight":
        # Manual remaining weight. A sealed spool is then in use, so it becomes open.
        lst = [dict(s, g=int(action["g"]), status="open") if s["id"] == action["id"] else s for s in lst]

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

    # Write off: open spools at write_off_g (default 10 g) or less leave the list.
    kept = []
    for s in lst:
        if s["status"] == "open" and s["g"] <= write_off_g:
            if s.get("uuid"):
                off.append(s["uuid"])
        else:
            kept.append(s)

    return {"spools": kept, "unexpected": unexpected, "started": started, "written_off": off[-KEEP_WRITTEN_OFF:]}
