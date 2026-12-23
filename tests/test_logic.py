"""Tests for custom_components/ams_filament_stock/logic.py (pure Python, no Home Assistant needed)."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "logic", Path(__file__).parent.parent / "custom_components" / "ams_filament_stock" / "logic.py"
)
logic = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(logic)

TODAY = "2026-12-13"


def step(spools=None, slots=None, action=None, today=TODAY, seed="s", started=True, written_off=None, **kw):
    return logic.step(spools or [], slots or [], action, today, seed, started, written_off or [], **kw)


def spool(**p):
    return {"fid": "GFA00", "type": "PLA Basic", "hex": "#000000", "color": "Black",
            "status": "open", "uuid": None, "g": 1000, "since": "2026-12-01", **p}


def slot(**p):
    return {"fid": "GFA00", "type": "PLA Basic", "hex": "#000000FF", "color": "Black", "g": 900, **p}


def has(d, **expected):
    return all(d.get(k) == v for k, v in expected.items())


def ids(out):
    return [s["id"] for s in out["spools"]]


def offs(out):
    return [e["uuid"] for e in out["written_off"]]


def by_id(out, i):
    return next(s for s in out["spools"] if s["id"] == i)


def test_add_adds_count_sealed_spools():
    out = step(action={"action": "add", "fid": "GFA01", "type": "PLA Matte", "hex": "#B15533", "color": "Terracotta", "count": 2})
    assert len(out["spools"]) == 2
    for s in out["spools"]:
        assert has(s, fid="GFA01", type="PLA Matte", hex="#B15533", color="Terracotta",
                   status="sealed", g=1000, uuid=None, since=TODAY)
    assert out["spools"][0]["id"] != out["spools"][1]["id"]


def test_ids_unique_same_seed():
    action = {"action": "add", "fid": "GFA00", "type": "PLA Basic", "hex": "#000000", "color": "Black", "count": 1}
    one = step(action=action, seed="same")
    two = step(spools=one["spools"], action=action, seed="same")
    assert len(two["spools"]) == 2
    assert two["spools"][0]["id"] != two["spools"][1]["id"]


def test_first_sync_adopts_the_ams_spools_silently_and_skips_known_ones():
    spools = [spool(id="a", uuid="KNOWN", g=300)]
    out = step(spools=spools, started=False, action={"action": "sync"}, slots=[
        slot(uuid="KNOWN", g=900), slot(uuid="IN_AMS", fid="GFA01", hex="#b15533ff", g=321),
        slot(uuid="NO_WEIGHT", fid="GFA01", g=None)])
    assert out["started"] is True
    assert len(out["spools"]) == 3
    assert has(out["spools"][0], id="a", g=300)
    assert has(out["spools"][1], fid="GFA01", hex="#B15533", status="open", uuid="IN_AMS", g=321, since=TODAY)
    assert has(out["spools"][2], uuid="NO_WEIGHT", g=1000)
    assert len(set(ids(out))) == 3
    assert out["unexpected"] == []


def test_sync_without_slots_does_not_start():
    out = step(started=False, action={"action": "sync"}, slots=[])
    assert out["started"] is False
    assert out["spools"] == []


def test_sync_opens_oldest_sealed_of_same_colour():
    spools = [spool(id="a", status="sealed", since="2026-12-05"), spool(id="b", status="sealed", since="2026-12-01")]
    out = step(spools=spools, action={"action": "sync"}, slots=[slot(uuid="NEW1", g=990)])
    assert out["unexpected"] == []
    assert len(out["spools"]) == 2
    assert has(by_id(out, "b"), status="open", uuid="NEW1", g=990, since=TODAY)
    assert has(by_id(out, "a"), status="sealed", uuid=None, g=1000)


def test_sync_unknown_colour_adds_open_and_reports_unexpected():
    out = step(spools=[spool(id="a", status="sealed")], action={"action": "sync"},
               slots=[slot(uuid="NEW2", fid="GFG02", type="PETG HF", hex="#FFFFFFFF", color="White", g=800)])
    assert len(out["spools"]) == 2
    assert has(out["spools"][1], fid="GFG02", type="PETG HF", hex="#FFFFFF", color="White",
               status="open", uuid="NEW2", g=800, since=TODAY)
    assert out["unexpected"] == [{"uuid": "NEW2", "type": "PETG HF", "color": "White", "hex": "#FFFFFF"}]


def test_sync_updates_weight_of_known_uuid():
    out = step(spools=[spool(id="a", uuid="U1", g=500)], action={"action": "sync"}, slots=[slot(uuid="U1", g=480)])
    assert len(out["spools"]) == 1
    assert has(out["spools"][0], id="a", uuid="U1", g=480, status="open", since="2026-12-01")
    assert out["unexpected"] == []


def test_sync_never_raises_the_weight_of_a_known_spool():
    out = step(spools=[spool(id="a", uuid="U1", g=250)], action={"action": "sync"}, slots=[slot(uuid="U1", g=1000)])
    assert out["spools"][0]["g"] == 250


def test_weight_sets_the_weight_of_one_spool():
    spools = [spool(id="a", uuid="U1", g=1000), spool(id="b", uuid="U2", g=700)]
    out = step(spools=spools, action={"action": "weight", "id": "a", "g": "250"})
    assert [s["g"] for s in out["spools"]] == [250, 700]


def test_weight_on_a_sealed_spool_opens_it():
    out = step(spools=[spool(id="a", status="sealed", g=1000)], action={"action": "weight", "id": "a", "g": 300})
    assert has(out["spools"][0], status="open", g=300, uuid=None)


def test_weight_at_10_g_or_less_writes_the_spool_off():
    out = step(spools=[spool(id="a", uuid="U1", g=300)], action={"action": "weight", "id": "a", "g": 5})
    assert out["spools"] == []
    assert offs(out) == ["U1"]


def test_no_remain_keeps_weight():
    out = step(spools=[spool(id="a", uuid="U1", g=500)], action={"action": "sync"}, slots=[slot(uuid="U1", g=None)])
    assert len(out["spools"]) == 1
    assert out["spools"][0]["g"] == 500


def test_sync_writes_off_at_10_g():
    spools = [spool(id="a", uuid="U1", g=500), spool(id="b", uuid="U2", g=500)]
    out = step(spools=spools, action={"action": "sync"}, slots=[slot(uuid="U1", g=11), slot(uuid="U2", g=10)])
    assert ids(out) == ["a"]
    assert out["spools"][0]["g"] == 11


def test_written_off_spool_still_in_ams_is_not_re_detected():
    spools = [spool(id="a", uuid="U1", g=500), spool(id="d1", status="sealed", since="2026-12-01"),
              spool(id="d2", status="sealed", since="2026-12-02")]
    written_off = []
    slots = [slot(uuid="U1", g=8)]
    for _ in range(3):
        out = step(spools=spools, written_off=written_off, slots=slots, action={"action": "sync"})
        assert out["unexpected"] == []
        assert ids(out) == ["d1", "d2"]
        assert all(s["status"] == "sealed" and s["uuid"] is None for s in out["spools"])
        assert offs(out) == ["U1"]
        spools, written_off = out["spools"], out["written_off"]


def test_finished_on_a_spool_still_in_ams_does_not_open_a_sealed_one():
    fin = step(spools=[spool(id="a", uuid="U1", g=500), spool(id="d1", status="sealed")],
               action={"action": "finished", "id": "a"})
    assert ids(fin) == ["d1"]
    assert offs(fin) == ["U1"]
    sync = step(spools=fin["spools"], written_off=fin["written_off"], slots=[slot(uuid="U1", g=480)],
                action={"action": "sync"})
    assert sync["unexpected"] == []
    assert sync["spools"] == fin["spools"]
    assert offs(sync) == ["U1"]


def test_readd_after_finished():
    fin = step(spools=[spool(id="a", uuid="U1", g=500), spool(id="b", uuid="U2", g=700)],
               action={"action": "finished", "id": "a"})
    assert ids(fin) == ["b"]
    # One sync with only U2 in the slots: U1 leaves the written_off list.
    gone = step(spools=fin["spools"], written_off=fin["written_off"], action={"action": "sync"},
                slots=[slot(uuid="U2", g=690)])
    assert offs(gone) == []
    back = step(spools=gone["spools"], written_off=gone["written_off"], action={"action": "sync"},
                slots=[slot(uuid="U2", g=690), slot(uuid="U1", g=480)])
    assert len(back["spools"]) == 2
    assert has(back["spools"][1], status="open", uuid="U1", g=480)
    assert [u["uuid"] for u in back["unexpected"]] == ["U1"]


def test_printer_offline_keeps_written_off():
    sealed = [spool(id="d1", status="sealed", since="2026-12-01"), spool(id="d2", status="sealed", since="2026-12-02")]
    slots = [slot(uuid="U1", g=8)]
    off = step(spools=[spool(id="a", uuid="U1", g=500), *sealed], slots=slots, action={"action": "sync"})
    assert off["spools"] == sealed
    assert offs(off) == ["U1"]
    out = step(spools=off["spools"], written_off=off["written_off"], slots=[], action={"action": "sync"})
    assert offs(out) == ["U1"]
    back = step(spools=out["spools"], written_off=out["written_off"], slots=slots, action={"action": "sync"})
    assert back["unexpected"] == []
    assert back["spools"] == sealed
    assert offs(back) == ["U1"]


def test_written_off_keeps_the_last_50():
    old = [f"X{i}" for i in range(50)]
    out = step(spools=[spool(id="a", uuid="U1")], written_off=old, action={"action": "finished", "id": "a"})
    assert len(out["written_off"]) == 50
    assert offs(out)[0] == "X1"
    assert offs(out)[49] == "U1"


def test_add_with_status_ordered_adds_ordered_spools():
    out = step(action={"action": "add", "fid": "GFA01", "type": "PLA Matte", "hex": "#B15533", "color": "Terracotta",
                       "count": 2, "status": "ordered"})
    assert [s["status"] for s in out["spools"]] == ["ordered", "ordered"]


def test_add_with_an_unknown_status_falls_back_to_sealed():
    out = step(action={"action": "add", "fid": "GFA01", "type": "PLA Matte", "hex": "#B15533", "color": "Terracotta",
                       "count": 1, "status": "open"})
    assert out["spools"][0]["status"] == "sealed"


def test_arrived_with_id_turns_one_ordered_spool_into_sealed_dated_today():
    spools = [spool(id="a", status="ordered", since="2026-12-01"), spool(id="b", status="ordered", since="2026-12-01")]
    out = step(spools=spools, action={"action": "arrived", "id": "a"})
    assert has(by_id(out, "a"), status="sealed", since=TODAY)
    assert has(by_id(out, "b"), status="ordered", since="2026-12-01")


def test_arrived_without_id_turns_all_ordered_into_sealed_leaves_open_ones():
    spools = [spool(id="a", status="ordered"), spool(id="b", status="ordered"), spool(id="c", status="open", uuid="U1", g=400)]
    out = step(spools=spools, action={"action": "arrived"})
    assert [s["status"] for s in out["spools"]] == ["sealed", "sealed", "open"]
    assert out["spools"][2]["since"] == "2026-12-01"


def test_remove_sealed_removes_newest_sealed_only():
    spools = [spool(id="old", status="sealed", since="2026-12-01"), spool(id="new", status="sealed", since="2026-12-10"),
              spool(id="middle", status="sealed", since="2026-12-05"),
              spool(id="open", status="open", uuid="U1", g=600, since="2026-12-12"),
              spool(id="other", status="sealed", hex="#FFFFFF", since="2026-12-11")]
    out = step(spools=spools, action={"action": "remove_sealed", "fid": "GFA00", "hex": "#000000ff"})
    assert ids(out) == ["old", "middle", "open", "other"]


def test_hex_normalised():
    out = step(action={"action": "add", "fid": "GFA01", "type": "PLA Matte", "hex": "#b15533ff", "color": "Terracotta", "count": 1})
    assert out["spools"][0]["hex"] == "#B15533"


def test_write_off_threshold_is_configurable():
    spools = [spool(id="a", uuid="U1", g=500), spool(id="b", uuid="U2", g=500)]
    out = step(spools=spools, action={"action": "sync"}, slots=[slot(uuid="U1", g=30), slot(uuid="U2", g=25)], write_off_g=25)
    assert ids(out) == ["a"]
    assert offs(out) == ["U2"]


def test_written_off_entry_stays_while_its_ams_is_unavailable():
    # U1 is written off in the 2 Pro. The 2 Pro drops out while the 3P stays online.
    sealed = [spool(id="d1", status="sealed")]
    off = step(spools=[spool(id="a", uuid="U1", g=500), spool(id="b", uuid="U2", g=700), *sealed], action={"action": "sync"},
               slots=[slot(uuid="U1", g=8, entity="pro_1"), slot(uuid="U2", g=700, entity="p3_1")])
    assert off["written_off"] == [{"uuid": "U1", "slot": "pro_1"}]
    away = step(spools=off["spools"], written_off=off["written_off"], action={"action": "sync"},
                slots=[slot(uuid="U2", g=700, entity="p3_1")], available={"p3_1"})
    assert offs(away) == ["U1"]
    back = step(spools=away["spools"], written_off=away["written_off"], action={"action": "sync"},
                slots=[slot(uuid="U1", g=8, entity="pro_1"), slot(uuid="U2", g=700, entity="p3_1")],
                available={"p3_1", "pro_1"})
    assert by_id(back, "d1")["status"] == "sealed"
    assert back["unexpected"] == []


def test_written_off_entry_goes_once_its_tray_holds_something_else():
    out = step(written_off=[{"uuid": "U1", "slot": "pro_1"}], action={"action": "sync"},
               slots=[slot(uuid="U9", g=700, entity="p3_1")], available={"p3_1", "pro_1"})
    assert offs(out) == []


def test_unknown_spool_that_is_already_empty_never_opens_a_sealed_one():
    out = step(spools=[spool(id="d1", status="sealed")], action={"action": "sync"},
               slots=[slot(uuid="EMPTY", g=6, entity="p3_1")])
    assert by_id(out, "d1")["status"] == "sealed"
    assert out["unexpected"] == []
    assert offs(out) == ["EMPTY"]


def test_new_spool_without_sealed_opens_the_oldest_ordered_one():
    spools = [spool(id="o1", status="ordered", since="2026-12-05"), spool(id="o2", status="ordered", since="2026-12-01")]
    out = step(spools=spools, action={"action": "sync"}, slots=[slot(uuid="NEW1", g=1000)])
    assert has(by_id(out, "o2"), status="open", uuid="NEW1", since=TODAY)
    assert by_id(out, "o1")["status"] == "ordered"
    assert out["unexpected"] == []


def test_sealed_goes_before_ordered():
    spools = [spool(id="o1", status="ordered", since="2026-11-01"), spool(id="d1", status="sealed", since="2026-12-01")]
    out = step(spools=spools, action={"action": "sync"}, slots=[slot(uuid="NEW1", g=1000)])
    assert by_id(out, "d1")["status"] == "open"
    assert by_id(out, "o1")["status"] == "ordered"


def test_old_plain_uuid_written_off_list_is_accepted():
    out = step(written_off=["U1"], action={"action": "sync"}, slots=[slot(uuid="U1", g=5, entity="p3_1")])
    assert out["written_off"] == [{"uuid": "U1", "slot": None}]


def test_tray_grams_uses_remaining_weight_when_there():
    a = {"remain_enabled": True, "remain": 73, "remaining_weight_g": 738.0, "tray_weight": "1000"}
    assert logic.tray_grams(a) == 738


def test_tray_grams_falls_back_to_percent_for_older_ha_bambulab():
    # ha-bambulab before 3.0 has no remaining_weight_g: remain % × spool size.
    assert logic.tray_grams({"remain_enabled": True, "remain": 58, "tray_weight": "1000"}) == 580
    assert logic.tray_grams({"remain_enabled": True, "remain": 50, "tray_weight": "500"}) == 250
    assert logic.tray_grams({"remain_enabled": True, "remain": 7}) == 70


def test_tray_grams_unknown_when_estimate_is_off():
    assert logic.tray_grams({"remain_enabled": False, "remain": 100, "remaining_weight_g": 1000.0}) is None
    assert logic.tray_grams({"remain_enabled": True, "remain": -1, "tray_weight": "1000"}) is None


# --- Refills and empty spools ---

R = dict(refills=True)


def test_off_behaves_as_today_and_keeps_count():
    out = step([spool(id="a", status="sealed", refill=True)], [slot(uuid="U1")], {"action": "sync"}, empty_spools=3)
    assert out["empty_spools"] == 3 and by_id(out, "a")["status"] == "open"


def test_refill_first_opens_refill_and_takes_a_spool():
    sp = [spool(id="old", status="sealed", since="2026-01-01"), spool(id="r", status="sealed", refill=True, since="2026-06-01")]
    out = step(sp, [slot(uuid="U1")], {"action": "sync"}, empty_spools=2, **R)
    assert by_id(out, "r")["status"] == "open" and by_id(out, "r")["refill"] is False
    assert by_id(out, "old")["status"] == "sealed" and out["empty_spools"] == 1


def test_refill_first_off_opens_spool_with_spool():
    sp = [spool(id="r", status="sealed", refill=True, since="2026-01-01"), spool(id="w", status="sealed", since="2026-06-01")]
    out = step(sp, [slot(uuid="U1")], {"action": "sync"}, empty_spools=2, refill_first=False, **R)
    assert by_id(out, "w")["status"] == "open" and by_id(out, "r")["status"] == "sealed" and out["empty_spools"] == 2


def test_refills_off_opens_oldest_whatever_it_is():
    sp = [spool(id="r", status="sealed", refill=True, since="2026-01-01"), spool(id="w", status="sealed", since="2026-06-01")]
    out = step(sp, [slot(uuid="U1")], {"action": "sync"})
    assert by_id(out, "r")["status"] == "open"


def test_count_never_below_zero():
    out = step([spool(id="r", status="sealed", refill=True)], [slot(uuid="U1")], {"action": "sync"}, empty_spools=0, **R)
    assert out["empty_spools"] == 0


def test_track_off_no_automatic_changes():
    out = step([spool(id="r", status="sealed", refill=True)], [slot(uuid="U1")], {"action": "sync"}, empty_spools=2, track_empty=False, **R)
    assert out["empty_spools"] == 2
    out = step([spool(id="o", uuid="U9", g=500)], [], {"action": "finished", "id": "o"}, empty_spools=2, track_empty=False, **R)
    assert out["empty_spools"] == 2


def test_finished_open_gives_spool_back_sealed_or_ordered_not():
    sp = [spool(id="o", uuid="U9", g=500), spool(id="s", status="sealed"), spool(id="b", status="ordered")]
    assert step(sp, [], {"action": "finished", "id": "o"}, empty_spools=1, **R)["empty_spools"] == 2
    assert step(sp, [], {"action": "finished", "id": "s"}, empty_spools=1, **R)["empty_spools"] == 1
    assert step(sp, [], {"action": "finished", "id": "b"}, empty_spools=1, **R)["empty_spools"] == 1


def test_auto_write_off_gives_spool_back_once():
    sp = [spool(id="o", uuid="U9", g=5)]
    assert step(sp, [], {"action": "sync"}, empty_spools=0, **R)["empty_spools"] == 1
    assert step(sp, [], {"action": "finished", "id": "o"}, empty_spools=0, **R)["empty_spools"] == 1


def test_set_weight_opens_refill():
    out = step([spool(id="r", status="sealed", refill=True)], [], {"action": "weight", "id": "r", "g": 800}, empty_spools=2, **R)
    assert by_id(out, "r")["refill"] is False and out["empty_spools"] == 1


def test_add_refill_and_set_refill():
    out = step([], [], {"action": "add", "fid": "GFA00", "type": "PLA Basic", "hex": "#000000", "color": "Black", "count": 2, "refill": True}, **R)
    assert [s["refill"] for s in out["spools"]] == [True, True]
    sp = [spool(id="s", status="sealed"), spool(id="b", status="ordered"), spool(id="o", g=300)]
    out = step(sp, [], {"action": "refill", "refill": True}, **R)
    assert [by_id(out, i).get("refill", False) for i in ("s", "b", "o")] == [True, True, False]
    out = step(out["spools"], [], {"action": "refill", "id": "s", "refill": False}, **R)
    assert by_id(out, "s")["refill"] is False and by_id(out, "b")["refill"] is True


def test_set_empty_spools_always_allowed():
    assert step([], [], {"action": "empty_spools", "count": 7}, track_empty=False, **R)["empty_spools"] == 7


def test_old_spools_without_refill_key_unchanged():
    sp = [spool(id="a", status="sealed")]
    out = step(sp, [], {"action": "sync"}, **R)
    assert out["spools"][0] == {**sp[0], "hex": "#000000"} and out["empty_spools"] == 0


def test_unknown_roll_counts_as_refill_when_switched_on():
    other = [spool(id="x", fid="GFA01", hex="#B15533", status="sealed")]
    out = step(other, [slot(uuid="U1")], {"action": "sync"}, empty_spools=3, unknown_is_refill=True, **R)
    assert len(out["unexpected"]) == 1 and out["empty_spools"] == 2
    out = step(other, [slot(uuid="U1")], {"action": "sync"}, empty_spools=3, **R)
    assert out["empty_spools"] == 3
    out = step(other, [slot(uuid="U1")], {"action": "sync"}, empty_spools=3, unknown_is_refill=True, track_empty=False, **R)
    assert out["empty_spools"] == 3
    out = step(other, [slot(uuid="U1")], {"action": "sync"}, empty_spools=3, unknown_is_refill=True)
    assert out["empty_spools"] == 3


def test_spool_counts_physical_spools():
    sp = [spool(id="a", status="open"), spool(id="b", status="sealed"), spool(id="c", status="sealed", refill=True),
          spool(id="d", status="ordered"), spool(id="e", status="sealed", refill=False)]
    assert logic.spool_counts(sp, 3) == {"total": 6, "empty": 3, "in_use": 1, "sealed": 2}
