# Print costs in Filament stock (short design)

**Date:** 2026-12-17 · **Status:** approved 17-12

## Why

The print costs now live in a hand-written package (`vroom3d.yaml`). They should become part of Filament stock, so other Bambu + AMS users can use them too. The integration already knows which spool sits in which tray, so it is the natural place.

## Decided by the user

- **Where:** inside Filament stock, not a separate integration.
- **Simplicity:** it stays simple. It is **opt-in and off by default**; anyone who doesn't turn it on notices nothing.
- **Electricity:** works without a metering plug.
- **Price per spool type:** optional and very low effort. Choice **B**: an optional field "Price per roll" in the existing **+** screen. It is remembered per type and filled in the next time. The fallback is the default price from the settings.

## Approaches considered (price per type)

| | Where the price goes in | Trade-off |
| --- | --- | --- |
| A | A list per type in the settings | One place, but a long form that nobody fills in |
| **B** | **One optional field in the + screen, remembered per type** | **Entered at the moment you buy, no extra screen** (chosen) |
| C | Per type in the card | Most visible, but adds buttons to a card that is now calm |

## How it works

**Settings** (Configure, a second section, shown only when it is turned on):
- **Track print costs:** a toggle, off by default.
- **Default price per roll:** € per roll, default €25.
- **Electricity price:** a fixed € per kWh (default €0.30) *or* a price entity, such as a dynamic tariff.

There are no wattage, kWh-meter or depreciation settings.

**Filament cost per print**
- ha-bambulab's `sensor.<printer>_print_weight` holds grams per tray as attributes, for example `"AMS 3P Tray 2": 32.26`.
- Each tray is mapped to the spool in it, then to that spool's type, then to the price per roll for that type, divided by the spool size: `tray_weight`, default 1000 g.
- A multi-material print is split automatically. A failed print counts the filament used up to then.
- A tray without a known spool, or a type without a price, uses the default price.

**Electricity cost per print**
- The integration already runs every minute. During a print it adds the estimated power × 1 minute × the electricity price *of that minute*, so a dynamic tariff is handled correctly.
- The estimated power is an average per printer model, filled in automatically from a small table in the code. *(Builder's call: the values per model, with a sensible default for unknown models.)*

**Detecting a print**
- The printer's `print_status` sensor is found through the device of the AMS trays.
- Running → `finish` or `failed` = the print is done. The states are lowercase.
- Ignore transitions from or to `unavailable`/`unknown`: a restart fires "finished" again.

**What the user sees** (only when turned on)
- **Sensors:**
  - **Last print cost** (€). Attributes: name, outcome, grams per spool, filament €, electricity €, kWh (estimated), duration, finished at.
  - **Current print cost** (€), during a print: it rises every minute. Outside a print it shows 0.
  - **Total print costs** (€), `state_class: total_increasing`. HA's long-term statistics keep it forever, so the history per month and per year comes for free in the energy/statistics graphs. This replaces a separate "this month" sensor.
- **Event per finished print:** `ams_filament_stock_print_finished`, with the same data as the last-print attributes. Anyone who wants a permanent archive (a CSV, a spreadsheet) hangs their own automation on it; the integration writes no files.
- **Card:** one line under the header. Outside a print: "Last print €2.65". During a print: "Printing: €1.20 so far". Tapping it shows the recent prints. There is no new tab.
- **Storage:** the integration stores the last 50 prints itself, in `.storage`, and the running total.

**Price per type (B)**
- `add` gets an optional `price` field (€ per roll).
- The integration remembers the last price per filament type (`fid`).
- The + screen shows a small "Price per roll (optional)" field, filled in with the remembered price for the selected type.
- The field only appears when print costs are turned on.

## The user's own setup

`packages/vroom3d.yaml` (metering-plug kWh, CSV archive, weight correction afterwards) keeps running alongside for a few weeks, to compare. After that the user decides whether to switch; the CSV can then continue through the `ams_filament_stock_print_finished` event.

## Not now

Metering-plug kWh, depreciation, printer purchase price, cost per object or plate, and currencies other than the HA currency.

## Open for the builder

- **Matching print_weight keys to trays:** the key looks like `"AMS 3P Tray 2"`; match it to the tray sensor via the AMS name + slot, which `read_trays` already knows. It needs a fallback when the key format differs per printer or ha-bambulab version.
- **The wattage table per model.**
- **Rounding:** two decimals. The 5-cent rounding up from `vroom3d.yaml` does not come along, as it was a personal choice.
