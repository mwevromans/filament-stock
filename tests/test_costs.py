"""Tests for custom_components/ams_filament_stock/costs.py (pure Python, no Home Assistant needed)."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "costs", Path(__file__).parent.parent / "custom_components" / "ams_filament_stock" / "costs.py"
)
costs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(costs)


def test_printer_watts_known_and_default():
    assert costs.printer_watts("P1S") == 110
    assert costs.printer_watts("P3C") == 150          # measured with a plug, 18-12
    assert costs.printer_watts("Q9") == costs.DEFAULT_WATTS
    assert costs.printer_watts(None) == costs.DEFAULT_WATTS


def test_tray_for_key_matches_ams_and_slot():
    trays = {"sensor.p_ams_3p_tray_2": {"ams": "3P", "slot": 2}, "sensor.p_ams_2pro_tray_2": {"ams": "2 Pro", "slot": 2}}
    assert costs.tray_for_key("AMS 3P Tray 2", trays) == "sensor.p_ams_3p_tray_2"
    assert costs.tray_for_key("AMS 2 Pro Tray 2", trays) == "sensor.p_ams_2pro_tray_2"
    assert costs.tray_for_key("External Spool", trays) is None


def test_tray_for_key_matches_ams_ht():
    # ha-bambulab: print_weight calls an AMS HT "AMS HT <n>" (one spool, no tray number),
    # and its device is "<printer>_AMS_<127 + n>".
    assert costs.ams_key("A1_AMS_128") == "128"
    one = {"sensor.a1_ams_128_tray_1": {"ams": "HT", "key": "128", "slot": 1},
           "sensor.a1_ams_1_tray_1": {"ams": "1", "key": "1", "slot": 1}}
    assert costs.tray_for_key("AMS HT 1", one) == "sensor.a1_ams_128_tray_1"
    assert costs.tray_for_key("AMS HT 2", one) is None
    two = {"ht1": {"ams": "HT", "key": "128", "slot": 1}, "ht2": {"ams": "HT", "key": "129", "slot": 1}}
    assert costs.tray_for_key("AMS HT 2", two) == "ht2"


def test_filament_cost_uses_price_per_type_and_spool_size():
    trays = {"t2": {"ams": "3P", "slot": 2}, "t3": {"ams": "3P", "slot": 3}}
    spools = {"t2": {"fid": "GFA01", "type": "PLA Matte", "color": "Bone White", "size_g": 1000},
              "t3": {"fid": "GFU02", "type": "TPU", "color": "Black", "size_g": 500}}
    out = costs.filament_cost({"AMS 3P Tray 2": 100, "AMS 3P Tray 3": 50}, trays, spools, {"GFU02": 40}, 25)
    assert round(out["eur"], 2) == 6.50          # 100 g × 25/1000 + 50 g × 40/500
    assert out["grams"] == 150
    assert [s["fid"] for s in out["spools"]] == ["GFA01", "GFU02"]


def test_unmatched_weight_key_uses_default_price():
    out = costs.filament_cost({"External Spool": 200}, {}, {}, {}, 25)
    assert round(out["eur"], 2) == 5.00
    assert out["spools"][0]["fid"] is None


def test_failed_print_counts_progress_share():
    trays = {"t2": {"ams": "3P", "slot": 2}}
    spools = {"t2": {"fid": "GFA01", "type": "PLA Matte", "color": "Bone White", "size_g": 1000}}
    out = costs.filament_cost({"AMS 3P Tray 2": 100}, trays, spools, {}, 25, share=0.4)
    assert out["grams"] == 40 and round(out["eur"], 2) == 1.00


def test_advance_starts_counts_and_finishes():
    run, done = costs.advance(None, "idle", "running", "2026-12-17T10:00:00", 120, 0.30)
    assert run["start"] == "2026-12-17T10:00:00" and done is None
    assert round(run["kwh"], 6) == 0.002 and round(run["power_eur"], 6) == 0.0006
    run, done = costs.advance(run, "running", "running", "2026-12-17T10:01:00", 120, 0.30)
    assert round(run["kwh"], 4) == 0.004
    run, done = costs.advance(run, "running", "finish", "2026-12-17T10:02:00", 120, 0.30)
    assert run is None and round(done["kwh"], 4) == 0.004 and done["outcome"] == "finish"
    assert done["end"] == "2026-12-17T10:02:00"


def test_restart_mid_print_keeps_run_and_finishes_once():
    run = {"start": "2026-12-17T10:00:00", "kwh": 0.5, "power_eur": 0.15}
    run, done = costs.advance(run, "running", "unavailable", "t", 120, 0.30)
    assert run["kwh"] == 0.5 and done is None
    run, done = costs.advance(run, "unavailable", "finish", "t", 120, 0.30)
    assert done is not None and done["kwh"] == 0.5     # finish after unavailable still closes a stored run
    run2, done2 = costs.advance(run, "unavailable", "finish", "t", 120, 0.30)
    assert run2 is None and done2 is None               # no run left: a repeated "finish" does nothing


def test_finish_without_run_does_nothing():
    assert costs.advance(None, "running", "finish", "t", 120, 0.30) == (None, None)


def test_no_start_from_unavailable():
    # After a restart the printer may report "running" straight from unavailable for a print we
    # never saw start: plan rule = no start from IGNORE.
    assert costs.advance(None, "unavailable", "running", "t", 120, 0.30) == (None, None)


def test_minute_price_falls_back():
    assert costs.minute_price("0.27", 0.30) == 0.27
    assert costs.minute_price("unavailable", 0.30) == 0.30
    assert costs.minute_price(None, 0.30) == 0.30


def test_ams_key_from_device_name():
    # ha-bambulab names AMS devices <printer>_AMS_<n> (numbered units) or _AMS_<model> (rack).
    assert costs.ams_key("P3C_33189A01B690700086_AMS_1") == "1"
    assert costs.ams_key("P3C_33189A01B690700086_AMS_3P") == "3P"
    assert costs.ams_key("AMS_2") == "2"
    assert costs.ams_key(None) is None
    assert costs.ams_key("Kitchen shelf") is None


def test_tray_for_key_matches_numbered_ams():
    # print_weight says "AMS 1 Tray 1" for a numbered AMS unit, whatever its model label is.
    trays = {"sensor.p_ams_2pro_tray_1": {"ams": "2 Pro", "key": "1", "slot": 1},
             "sensor.p_ams_3p_tray_1": {"ams": "3P", "key": "3P", "slot": 1}}
    assert costs.tray_for_key("AMS 1 Tray 1", trays) == "sensor.p_ams_2pro_tray_1"
    assert costs.tray_for_key("AMS 3P Tray 1", trays) == "sensor.p_ams_3p_tray_1"


def test_remember_keeps_the_spool_a_tray_had_during_the_print():
    # Spool reloaded mid-print: at the end the tray is empty or unread ("?"), so it is no
    # longer in the current trays. The spool seen while printing still gets the grams.
    gold = {"fid": "GFA06", "type": "PLA Silk+", "color": "Gold", "size_g": 1000}
    run = {"start": "t", "kwh": 0.0, "power_eur": 0.0}
    run = costs.remember(run, {"t4": {"ams": "2 Pro", "key": "1", "slot": 4, "uuid": "u", "size_g": 1000}}, {"t4": gold})
    run = costs.remember(run, {}, {})                       # later minute: tray 4 unread
    trays, spools = costs.with_remembered(run, {}, {})
    out = costs.filament_cost({"AMS 1 Tray 4": 48.7}, trays, spools, {"GFA06": 30}, 25)
    assert out["spools"][0]["fid"] == "GFA06" and round(out["eur"], 2) == 1.46


def test_current_tray_wins_over_remembered():
    old = {"fid": "GFA01", "type": "PLA Matte", "color": "Black", "size_g": 1000}
    new = {"fid": "GFA06", "type": "PLA Silk+", "color": "Gold", "size_g": 1000}
    run = costs.remember({}, {"t4": {"ams": "2 Pro", "key": "1", "slot": 4}}, {"t4": old})
    trays, spools = costs.with_remembered(run, {"t4": {"ams": "2 Pro", "key": "1", "slot": 4}}, {"t4": new})
    assert spools["t4"]["fid"] == "GFA06"
