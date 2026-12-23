# Design: refills and empty spools (23-12-2026)

Asked for in issue #4 ("Overview with or without spool?").

## Why

Bambu sells filament as a refill: the coil without a spool. A refill only goes into the AMS on an
empty spool you already have. The owner wants to see at a glance which sealed or ordered filament is
a refill, and how many empty spools are left, so a refill is never waiting for a spool.

## Goals

- Per spool: with spool or refill. Shown on the card with its own icon.
- A count of empty spools, on the card, easy to correct by hand (− / +).
- The count follows itself where the integration can tell what happened:
  - a refill is opened → one empty spool fewer;
  - a spool is written off (finished, or at the write-off weight) → one empty spool more
    (people keep the empty spool; a refill that was opened sits on a spool by then too).
- One main switch, **Refills and empty spools**, off by default (opt-in, like print costs). Off =
  everything works and looks as before: no refill icon, no count, no extra buttons or checkbox.
  Switching it off later hides the stored refill flags and count; they come back when switched on.
- With the main switch on, two more settings, so people who work differently can switch them off:
  - **Track empty spools** (on by default): the two automatic changes above. Off = the count only
    changes by hand.
  - **Assume a refill went in** (`refill_first`, on by default): when a new spool appears in the AMS
    and the stock has sealed spools of that filament and colour both with and without spool: on =
    open a refill, off = open a spool with spool. (Changed on 23-12 after testing: off used to mean
    "the oldest, whatever it is", which read as a contradiction.)
  - **Unknown roll is a refill** (`unknown_is_refill`, **off** by default; added 23-12 after testing):
    with tracking on, a spool that wasn't in stock at all takes one empty spool too.

## Non-goals

- Telling from the printer whether a coil is a refill: the AMS can't tell. The integration guesses
  (setting above); the owner corrects it on the card.
- Empty spools per type (Bambu spool, cardboard, other brands). One count.
- Empty spools as their own HA entity (approach 2 below). Can come later as a template sensor on the
  attribute.

## Anti-goals

- Empty spools must not count as filament: not in the spool list, not in the sensor's state (number
  of spools), not in the card's filament rows.
- Existing stock must keep working unchanged: every spool already stored is "with spool".
- The count never goes below 0.

## Approaches

1. **Everything in the stock that exists (chosen).** A `refill` flag on each spool; one
   `empty_spools` number in the stored data, shown as an attribute of `sensor.filament_stock`; a
   service to set it; the two settings in the existing options. One place, same shape as today,
   tested in `logic.py` like the rest.
2. Empty spools as their own entity (`number.…_empty_spools`). Usable everywhere in HA, but the count
   lives in two places that must stay in step (restart, changes from HA itself). Dropped for now.
3. Empty spools as spools with status `empty`. They would count as stock and show between the
   filament. Dropped.

## The design

### Data

- Spool: new key `refill: bool`. Missing = `false` (all stock stored today).
- Stored data: new key `empty_spools: int`, default `0`.
- A spool that is opened stops being a refill: `refill` becomes `false` when its status becomes
  `open` (it now sits on a spool). So `refill: true` only exists on `sealed` and `ordered` spools.

### Logic (`logic.py`, `step()`)

`step()` gets the two settings as arguments and returns `empty_spools` next to `spools`.

- **New spool in the AMS** (sync): pick the spool to open as today (sealed, else ordered, oldest
  first), but with *open refills first* on, prefer one with `refill: true` among them. If the opened
  spool was a refill and *track empty spools* is on: `empty_spools - 1`, not below 0.
- **`set_weight`** on a sealed or ordered refill opens it: same −1 as above.
- **Write-off** (service `finished`, and the automatic write-off at `write_off_g`): with *track empty
  spools* on, `+1` per spool written off.
- **`add`**: new field `refill` (default false).
- **`set_refill`** (new action): `{id, refill}`; only for `sealed` and `ordered` spools. Without
  `id`: every sealed and ordered spool (like `arrived` without `id`).
- **`set_empty_spools`** (new action): `{count}` (≥ 0); always allowed, whatever the settings.
- An unexpected spool (not in stock) is added as open, with spool: no change to the count.
- `remove_sealed`: unchanged (newest sealed, refill or not).

### Services (`services.yaml`, `__init__.py`)

- `add`: new optional `refill` (boolean, default false).
- `set_refill`: `id` (optional; none = all sealed and ordered), `refill`.
- `set_empty_spools`: `count` (0–999).

### Settings (`config_flow.py`, `const.py`)

Like print costs: `refills_enabled` (default false) in the main options step; when on, a second step
with `track_empty_spools` (default true) and `refill_first` (default true). With `refills_enabled`
off, `step()` behaves exactly as today (no preference, no count changes) and the card shows nothing
of this feature; stored `refill` flags and `empty_spools` are kept. Whether switching needs a reload
follows what print costs do: the builder's call.

### Sensor

`sensor.filament_stock` gets attributes `refills_enabled` and `empty_spools` (the card reads
the first to show or hide everything below). The state (number of spools) is unchanged:
refills count as spools of filament.

### Card

All of this only with `refills_enabled` on.

- Icon: approach **B** from the sketches — a refill is drawn as a smaller coil inside a dashed circle
  where the spool would be. Spools with spool keep today's icon.
- In a colour's row and detail: sealed/ordered counts say how many are refills, e.g.
  `2 dicht (1 refill)`.
- A spool's detail: a switch "refill" for sealed and ordered spools (calls `set_refill`).
- Two buttons, each with a confirmation: "all sealed and ordered → refill" and back to "with
  spool" (`set_refill` without `id`). Placement: the builder's call, out of the way of daily use.
- Add form: a checkbox "refill (zonder spoel)". It remembers the last choice (in the browser), since
  someone who buys refills mostly buys refills.
- Top of the card: a line *Lege spoelen* with an empty-spool icon, the count and − / + buttons
  (calls `set_empty_spools`). Tapping the count lets you type a number. Shown always, also with
  *track empty spools* off.
- Texts in English and Dutch, like the rest of the card.

### Existing stock

The update changes nothing by itself: every stored spool is "with spool", `empty_spools` is 0. Every
user converts their own stock on the card, no help needed: the "all → refill" button, the switch on
the few exceptions, and typing in the number of empty spools they have.

### Release

Version 2.2.0. README: what a refill is here, the two settings, the new services and attribute.

## Left to the builder

- Exact wording and placement on the card, within the above.
- How `−` / `+` debounce rapid taps.
- Test cases: at least every rule under *Logic*, each with both settings on and off.
