# Print costs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Opt-in print costs in `ams_filament_stock`: filament cost per print from grams per tray × price per roll of the spool's type, electricity estimated per minute, with sensors, an event per print and one line in the card.

**Architecture:** All arithmetic lives in a new pure module `costs.py` (no HA imports, tested with pytest, like `logic.py`). A thin HA class `PrintCosts` in `print_costs.py` finds the printers through the device registry, calls `costs.py` once a minute from the existing sync, stores its state in its own `Store`, and fires the event. The sensors and the card only read what `PrintCosts` exposes.

**Tech Stack:** Python (HA custom integration), vanilla JS card, pytest, vitest.

**Spec:** `docs/specs/2026-12-17-print-costs-design.md`

## Global Constraints

- Opt-in, **off by default**. With it off: no extra entities, no extra settings visible beyond one toggle, no price field in the + screen, no line in the card.
- Settings: `costs_enabled` (default `False`), `default_price` (€ per roll, default `25`), `power_price` (€/kWh, default `0.30`), `power_price_entity` (optional; when set it wins over `power_price`). No wattage, kWh-meter or depreciation settings.
- Money is rounded to 2 decimals only when shown/stored per print; running totals keep full precision. No 5-cent rounding.
- `print_status` values are lowercase. Transitions from or to `unavailable`, `unknown`, `offline` never start or finish a print.
- Spool size = the tray's `tray_weight` attribute when it's a positive number, else 1000 g.
- Event name: `ams_filament_stock_print_finished`. Keep the last 50 prints.
- Domain `ams_filament_stock`; version goes to `2.1.0` in `manifest.json` only.
- Texts in the card in English and Dutch (existing `TEXTS` table); config-flow texts in `strings.json`, `translations/en.json`, `translations/nl.json`.

## Review Focus

1. HA restarts mid-print, and after the restart the status goes `unavailable` → `finish`. Expected: the print is finished once, with the electricity counted before the restart kept (the run is stored). Test: `test_restart_mid_print_keeps_run_and_finishes_once` (Task 1).
2. `print_weight` key that doesn't match any tray (other printer model, external spool, renamed AMS). Expected: those grams are priced at the default price, never dropped. Test: `test_unmatched_weight_key_uses_default_price` (Task 1).
3. A failed print at 40 %. Expected: filament = grams × 0.40; electricity counted fully. Test: `test_failed_print_counts_progress_share` (Task 1).
4. The price entity is unavailable or non-numeric for a minute. Expected: that minute uses `power_price`, the print keeps counting. Test: `test_minute_price_falls_back` (Task 2).
5. Costs switched off while a print runs. Expected: entities disappear, nothing crashes, the stored total stays for when it's switched on again. Covered by the live check in Task 5 (reload path), not a unit test.

---

### Task 1: Pure cost arithmetic (`costs.py`)

**Files:**
- Create: `custom_components/ams_filament_stock/costs.py`
- Test: `tests/test_costs.py` (load the module by file path, like `tests/test_logic.py` does)

**Interfaces:**
- Produces:
  - `ACTIVE = {"running", "pause", "prepare"}`, `DONE = {"finish", "failed"}`, `IGNORE = {"unavailable", "unknown", "offline", ""}`
  - `WATTS: dict[str, int]` = `{"A1 mini": 60, "A1": 90, "P1P": 110, "P1S": 110, "P2S": 120, "X1": 130, "X1C": 130, "X1E": 140, "H2D": 180, "H2S": 160}`; `DEFAULT_WATTS = 120`
  - `printer_watts(model: str | None) -> int` — exact model match, else `DEFAULT_WATTS`.
  - `tray_for_key(key: str, trays: dict[str, dict]) -> str | None` — `trays` is `{tray_entity: {"ams": "3P", "slot": 2}}`; key like `"AMS 3P Tray 2"` → the entity whose ams and slot match (case-insensitive ams, int slot). No match → `None`.
  - `filament_cost(grams_by_key: dict[str, float], trays: dict[str, dict], spool_by_tray: dict[str, dict], prices: dict[str, float], default_price: float, share: float = 1.0) -> dict` → `{"eur": float, "grams": float, "spools": [{"key", "fid", "type", "color", "grams", "eur"}]}`. `spool_by_tray[entity]` = `{"fid","type","color","size_g"}` or missing. Price per gram = `prices.get(fid, default_price) / size_g`. Unmatched key or missing spool: `default_price / 1000`, fid/type/color `None`. `share` multiplies grams (for failed prints).
  - `advance(run: dict | None, prev: str | None, status: str | None, now_iso: str, watts: int, eur_per_kwh: float) -> tuple[dict | None, dict | None]` → `(run_after, finished_run_or_None)`. `run` = `{"start": iso, "kwh": float, "power_eur": float}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_printer_watts_known_and_default():
    assert costs.printer_watts("P1S") == 110
    assert costs.printer_watts("P3C") == costs.DEFAULT_WATTS
    assert costs.printer_watts(None) == costs.DEFAULT_WATTS

def test_tray_for_key_matches_ams_and_slot():
    trays = {"sensor.p_ams_3p_tray_2": {"ams": "3P", "slot": 2}, "sensor.p_ams_2pro_tray_2": {"ams": "2 Pro", "slot": 2}}
    assert costs.tray_for_key("AMS 3P Tray 2", trays) == "sensor.p_ams_3p_tray_2"
    assert costs.tray_for_key("AMS 2 Pro Tray 2", trays) == "sensor.p_ams_2pro_tray_2"
    assert costs.tray_for_key("External Spool", trays) is None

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
    assert run == {"start": "2026-12-17T10:00:00", "kwh": 0.002, "power_eur": 0.0006} and done is None
    run, done = costs.advance(run, "running", "running", "2026-12-17T10:01:00", 120, 0.30)
    assert round(run["kwh"], 4) == 0.004
    run, done = costs.advance(run, "running", "finish", "2026-12-17T10:02:00", 120, 0.30)
    assert run is None and round(done["kwh"], 4) == 0.004 and done["outcome"] == "finish"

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
```

Note on the restart test: `IGNORE` blocks *starting* a print and *counting* a minute, but a stored run that sees `finish`/`failed` is closed whatever `prev` was. A print only starts on a transition into `ACTIVE` from a state not in `IGNORE`; while `ACTIVE` with a run, each call adds one minute.

- [ ] **Step 2: Run them, expect failures**

Run: `.venv/bin/pytest -q tests/test_costs.py`
Expected: errors because `costs.py` doesn't exist.

- [ ] **Step 3: Implement `costs.py` with the interfaces above.** One minute of energy = `watts / 1000 / 60` kWh. `advance` returns the finished run as `{**run, "end": now_iso, "outcome": status}`.

- [ ] **Step 4: Run tests, expect PASS**

Run: `.venv/bin/pytest -q tests`
Expected: all logic and cost tests pass.

- [ ] **Step 5: Commit** — `git add custom_components/ams_filament_stock/costs.py tests/test_costs.py && git commit -m "Print costs: pure arithmetic (costs.py)"`

---

### Task 2: `PrintCosts` in HA (finding printers, minute tick, store, event)

**Files:**
- Create: `custom_components/ams_filament_stock/print_costs.py`
- Modify: `custom_components/ams_filament_stock/__init__.py` (create `PrintCosts` in `async_setup_entry` when `costs_enabled`; call `await costs.tick(slots_where)` at the end of `FilamentStock.run` for sync actions; pass prices on `add`)
- Modify: `custom_components/ams_filament_stock/const.py` (new option keys and defaults, `EVENT_PRINT_FINISHED`)
- Test: `tests/test_costs.py` (one more pure test)

**Interfaces:**
- Consumes: Task 1's `advance`, `filament_cost`, `printer_watts`, `tray_for_key`; `read_trays()` from `__init__.py` (gives slots with `entity`, `slot`, and the `where` map).
- Produces:
  - const: `CONF_COSTS_ENABLED = "costs_enabled"`, `CONF_DEFAULT_PRICE = "default_price"` (25.0), `CONF_POWER_PRICE = "power_price"` (0.30), `CONF_POWER_PRICE_ENTITY = "power_price_entity"`, `EVENT_PRINT_FINISHED = "ams_filament_stock_print_finished"`.
  - `class PrintCosts` with `store = Store(hass, 1, f"{DOMAIN}_costs")`, data `{"runs": {printer_device_id: run}, "prev": {printer_device_id: status}, "prints": [...50], "total_eur": float, "prices": {fid: float}}`, and:
    - `async_load()`, `add_listener(cb)` (same pattern as `FilamentStock`)
    - `set_price(fid: str, eur: float) -> None`
    - `async tick(stock: FilamentStock) -> None`
    - properties `last: dict | None`, `current_eur: float`, `total_eur: float`, `prints: list[dict]`, `prices: dict`
  - `minute_price(hass_state_value: str | None, fallback: float) -> float` in `costs.py` (pure; numeric string → float, else fallback).
  - A finished print record: `{"name", "outcome", "start", "end", "minutes", "grams", "filament_eur", "kwh", "power_eur", "total_eur", "spools"}`, money rounded to 2 decimals.

- [ ] **Step 1: Write the failing pure test**

```python
def test_minute_price_falls_back():
    assert costs.minute_price("0.27", 0.30) == 0.27
    assert costs.minute_price("unavailable", 0.30) == 0.30
    assert costs.minute_price(None, 0.30) == 0.30
```

- [ ] **Step 2: Run it, expect FAIL** — `.venv/bin/pytest -q tests/test_costs.py::test_minute_price_falls_back`

- [ ] **Step 3: Implement `minute_price` in `costs.py`, then `print_costs.py`.**
  - **Finding printers:** for every AMS tray entity from `read_trays`, take its device's `via_device_id` as the printer device. On that printer device, the `bambu_lab` entities with `translation_key` `print_status`, `print_weight`, `print_progress` and `subtask_name` are the inputs; the device's `model` feeds `printer_watts`.
  - **Per tick** (once a minute, from sync) per printer: read the status (lowercased) and the minute price (`power_price_entity` state through `minute_price`, else `power_price`), then call `advance` with `prev` from storage.
  - **On a finished run:**
    - read `print_weight` attributes (every numeric attribute except unit/device_class/state_class/friendly_name/icon is a tray key);
    - share = 1.0 for `finish`, `print_progress / 100` for `failed`;
    - build `spool_by_tray` from the stock (uuid in that tray → spool fid/type/color, `size_g` from the tray's `tray_weight`), then `filament_cost`;
    - build the record; prepend to `prints` (max 50); add to `total_eur`;
    - fire `EVENT_PRINT_FINISHED` with the record;
    - save, notify listeners.
  - **`current_eur`:** for active runs, `power_eur` + `filament_cost(... share=progress/100)` of the current `print_weight`.
  - **Wiring:** in `__init__.py`, the `add` handler pops an optional `price` (float ≥ 0) from the call data and calls `costs.set_price(fid, price)` when costs are enabled. Add `vol.Optional("price"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1000))` to the `add` schema, and a `price` field to `services.yaml` and the translations.
  - **Options change:** `options_updated` now reloads the entry (`await hass.config_entries.async_reload(entry.entry_id)`), so entities appear and disappear with the toggle.

- [ ] **Step 4: Run all tests, expect PASS** — `.venv/bin/pytest -q tests`

- [ ] **Step 5: Commit** — `git commit -am "Print costs: PrintCosts tracks prints per printer"` (add `print_costs.py` first)

---

### Task 3: Settings (opt-in toggle, second step)

**Files:**
- Modify: `custom_components/ams_filament_stock/config_flow.py`
- Modify: `strings.json`, `translations/en.json`, `translations/nl.json`

**Interfaces:**
- Consumes: Task 2's option keys.
- Produces: options always contain `costs_enabled`; when it's true they also contain `default_price`, `power_price` and `power_price_entity` (`""` when empty).

- [ ] **Step 1:** Add `costs_enabled` (BooleanSelector, default False) to the existing schema, below `write_off_g`, in both the config flow and the options flow. Exact labels:
  - EN: "Track print costs". Description: "Cost per print from the filament used and an estimate of the electricity. Off: nothing changes."
  - NL: "Printkosten bijhouden". Description: "Kosten per print uit het verbruikte filament en een schatting van de stroom. Uit: er verandert niets."
- [ ] **Step 2:** When it's submitted as true, show step `costs`. Fields:
  - `default_price`: NumberSelector 0–200, step 0.5, unit "€ / roll". EN "Default price per roll" / NL "Standaardprijs per rol".
  - `power_price`: NumberSelector 0–2, step 0.01, unit "€ / kWh". EN "Electricity price" / NL "Stroomprijs".
  - `power_price_entity`: optional EntitySelector, domain sensor. EN "Electricity price sensor (optional)" / NL "Stroomprijssensor (optioneel)". Description EN: "A sensor with the current price per kWh, e.g. a dynamic tariff. When set, it replaces the fixed price." NL: "Een sensor met de actuele prijs per kWh, bijvoorbeeld een dynamisch tarief. Ingevuld vervangt hij de vaste prijs."
  - Then create the entry or the options, with the step-1 values merged in. When the toggle is off, skip this step and keep any earlier cost values in the options (they come back when it's switched on again).
- [ ] **Step 3: Verify:** `python3 -m py_compile custom_components/ams_filament_stock/*.py`, and `python3 -c "import json; [json.load(open(p)) for p in ['custom_components/ams_filament_stock/strings.json','custom_components/ams_filament_stock/translations/en.json','custom_components/ams_filament_stock/translations/nl.json']]"`. Expected: no output.
- [ ] **Step 4: Commit** — `git commit -am "Print costs: opt-in settings"`

---

### Task 4: Sensors

**Files:**
- Modify: `custom_components/ams_filament_stock/sensor.py`
- Modify: translations (`entity.sensor.last_print`, `current_print`, `total_print_costs`)

**Interfaces:**
- Consumes: `PrintCosts` (Task 2), reachable as `entry.runtime_data.costs` (`None` when off).
- Produces: only when costs are on:
  - `sensor.filament_stock_last_print_cost`: `last["total_eur"]`, € (`hass.config.currency`), `device_class: monetary`. Attributes = the last record without `spools`, plus `spools`.
  - `sensor.filament_stock_current_print_cost`: `current_eur`, monetary.
  - `sensor.filament_stock_total_print_costs`: `total_eur`, monetary, `state_class: total_increasing`.
  - Main sensor attribute `costs` (also unrecorded): `{"currency": "...", "last": last_or_None, "current": current_eur_or_None, "prints": prints[:10], "prices": prices}`. Absent when costs are off; the card uses that to decide what to show.
- Names: EN "Last print cost" / "Current print cost" / "Total print costs"; NL "Kosten laatste print" / "Kosten huidige print" / "Totale printkosten".

- [ ] **Step 1:** Add the three sensors (subscribe to `PrintCosts.add_listener`) and the `costs` attribute.
- [ ] **Step 2: Verify:** `py_compile` as in Task 3; `.venv/bin/pytest -q tests` still passes.
- [ ] **Step 3: Commit** — `git commit -am "Print costs: sensors"`

---

### Task 5: Card line, recent prints, price field; README; release

**Files:**
- Modify: `custom_components/ams_filament_stock/www/ams-filament-stock-card.js`
- Modify: `tests/card.test.ts`, `README.md`, `manifest.json` (version `2.1.0`)

**Interfaces:**
- Consumes: the main sensor's `costs` attribute (Task 4); action `ams_filament_stock.add` with optional `price` (Task 2).
- Produces: exported `money(eur: number, currency: string, t) -> string` ("€2.65" for EUR in EN, "€ 2,65" in NL; other currencies "2.65 USD") and `costLine(costs, t) -> string`:
  - during a print: "Printing: €1.20 so far" / "Bezig: tot nu € 1,20";
  - otherwise: "Last print €2.65" / "Laatste print € 2,65";
  - `""` when `costs` is missing or there's no print yet.

- [ ] **Step 1: Write failing tests**

```ts
it("costLine shows the running print first, then the last print, else nothing", () => {
  const en = TEXTS.en, nl = TEXTS.nl;
  expect(costLine({ currency: "EUR", current: 1.2, last: { total_eur: 2.65 } }, en)).toBe("Printing: €1.20 so far");
  expect(costLine({ currency: "EUR", current: null, last: { total_eur: 2.65 } }, en)).toBe("Last print €2.65");
  expect(costLine({ currency: "EUR", current: null, last: { total_eur: 2.65 } }, nl)).toBe("Laatste print € 2,65");
  expect(costLine({ currency: "EUR", current: null, last: null }, en)).toBe("");
  expect(costLine(undefined, en)).toBe("");
});
```

- [ ] **Step 2: Run, expect FAIL** — `npm test`
- [ ] **Step 3: Implement.**
  - **Header line:** `costLine` goes under the header; it is a `role="button"` and tapping it toggles a list of `costs.prints` (date `end`, `name`, outcome icon ✓/✗, `total_eur`).
  - **Price field:** in the add panel, only when `costs` exists, a number input "Price per roll (optional)" / "Prijs per rol (optioneel)". It is prefilled with `costs.prices[fid]` for the selected type; the fid is the catalog's fid for `_addType`. On each colour tap, `price` is sent along when the field isn't empty.
  - **Texts:** add every new string to both `TEXTS.en` and `TEXTS.nl` (the existing key-parity test enforces this).
- [ ] **Step 4: README.** Add a section "Print costs (optional)":
  - how to turn it on, with the settings;
  - how filament and electricity are calculated (estimated watts per model, the table values);
  - the three sensors and the event, with a short automation example appending to a CSV through a `notify.send_message` file entity;
  - limits: estimate, not a meter; failed print = progress share.
- [ ] **Step 5: Run all tests** — `.venv/bin/pytest -q tests && npm test`. Expected: all pass.
- [ ] **Step 6: Live check on the user's HA, before tagging:**
  - upload over Samba and run `check_config`, then ask the user to restart;
  - with costs **off**: no new entities, card unchanged;
  - turn costs on via the options flow API: the three sensors appear, the card shows no line yet, the + screen shows the price field;
  - turn it off again: the entities are gone;
  - leave it **on** for the next real print and check the record, the event and the line after that print. Do not fake `print_status`: `vroom3d.yaml` automations listen to it.
- [ ] **Step 7: Commit, tag `v2.1.0`, push**, give the user the release text.
