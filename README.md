# Filament stock for Home Assistant + Bambu Lab AMS

A Home Assistant integration that keeps a filament stock list up to date from your Bambu Lab AMS, with a card to view and edit it. It tracks sealed spools on the shelf, open spools in or next to the AMS, and spools still on order. Optionally it also works out what each print cost.

![Tiles view](images/hero.png)

Install it from the Marketplace (HACS), add the integration and put the card on a dashboard. No YAML, no extra server, no database.

## What it does

- **Every spool is one entry** with a status: `sealed`, `open` or `ordered`. It stores the filament type, colour, remaining grams, the RFID uuid once known, and a date.
- **The AMS keeps it in sync, once a minute.** For every AMS slot holding a Bambu spool (with RFID tag):
  - **Known spool:** the remaining weight is updated.
  - **New spool:** the oldest *sealed* spool of the same type and colour becomes *open*. Loading a fresh spool needs no action from you.
  - **New spool and no sealed one of that colour:** it is added as open and you get a notification ("this wasn't in stock").
- **Empty spools are written off automatically.** At 10 g or less an open spool leaves the list.
- **Weights only go down.** The AMS reports a used spool it has never seen as full (1000 g). If you correct the weight by hand, the sync won't overwrite it.
- **Ordered spools** show up under *On the way* and don't count towards stock. Tap *Arrived* when the parcel comes in.
- **Spools without a chip** (other brands, external spool holder) can be added and corrected by hand.
- **Several AMS units** are picked up automatically. The card shows which AMS and slot a spool is in, for example `AMS 2 Pro · 4`.
- **Print costs, if you want them** (off by default): filament per spool plus an electricity estimate for every print, no energy meter needed. See [Print costs](#print-costs-optional).
- **Refills and empty spools, if you want them** (off by default): mark filament as refill (no spool) and keep count of your empty spools. See [Refills and empty spools](#refills-and-empty-spools-optional).
- **English and Dutch.** The card follows the language of your Home Assistant user.

| Shelf view | List view |
| --- | --- |
| ![Shelf](images/shelf.png) | ![List](images/list.png) |

Tap a colour to see each spool on its own. There you mark an open spool as **Empty** (with a "Sure?" step) or remove a sealed one with **−**:

![Detail](images/detail.png)

Adding spools: tap **+**, choose *In stock* or *Ordered*, pick a type, then tap colours. One tap adds one spool.

![Add spools](images/add.png)

![On the way](images/ordered.png)

---

## Before you start

You need:

1. **Home Assistant 2024.12 or newer.** It was built and tested on 2026.12.
2. **The [ha-bambulab](https://github.com/greghesp/ha-bambulab) integration** with your printer and AMS added. It was tested with v3.0.

Quick check that your AMS is compatible: go to **Developer tools → States**, open one of your `..._tray_1` sensors and look at the attributes. You should see `tray_uuid`, `filament_id`, `color` and `remain`.

## Installation, step by step

### Step 1: Download it from the Marketplace

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mwevromans&repository=filament-stock&category=integration)

Click the button above. If it doesn't work, do it by hand:

1. Go to **Settings → Marketplace** (on Home Assistant before 2026.11: **HACS**).
2. Click **⋮** (top right), then **Custom repositories**. On the Marketplace this is **Add**.
3. Paste `https://github.com/mwevromans/filament-stock` and choose type **Integration**.
4. Open **Filament stock** and click **Download**.

### Step 2: Restart Home Assistant

**Settings → System → ⏻ (top right) → Restart Home Assistant.** Home Assistant only loads a new integration after a restart.

### Step 3: Add the integration

1. Go to **Settings → Devices & services → + Add integration**.
2. Search for **Filament stock** and select it.
3. Choose your settings. You can change them later with the ⚙️ on the integration page.
   - **Notify when a spool wasn't in stock:** on or off.
   - **Notify action:** where that message goes, for example `notify.mobile_app_your_phone`. Leave it empty for a notification inside Home Assistant.
   - **Write off at:** an open spool at this weight or less counts as empty (default 10 g).
   - **Track print costs:** off by default. Turn it on and a second screen asks for your prices; see [Print costs](#print-costs-optional).
   - **Track refills and empty spools:** off by default. See [Refills and empty spools](#refills-and-empty-spools-optional).

Within a minute, the spools that are in your AMS right now are added as *open*, without notifications. `sensor.filament_stock` shows how many spools you have.

### Step 4: Add the card to a dashboard

Edit a dashboard, click **+ Add card**, search for **Filament stock** and pick it. Choose the view (tiles, shelf or list) and the title in the form. Or choose **Manual** and paste:

```yaml
type: custom:ams-filament-stock-card
view: tiles
```

The card is installed with the integration. You don't need to add a resource.

### Step 5: Add your sealed spools

Tap **+** on the card, choose a type (*PLA Basic*, *PETG HF*, …) and tap a colour once for every sealed spool you have. Tap **Done** when finished. The type chips show the types you already own first; **more…** shows the rest.

That's it. 🎉

---

## Card options

| Option | Default | What it does |
| --- | --- | --- |
| `view` | `tiles` | `tiles`: one spool per colour with counts. `shelf`: every spool drawn on its own, filled to what's left. `list`: one line per colour, heaviest first. |
| `compact` | `false` | Only for `tiles`: smaller tiles in one grid, no type headings. Nice for a wall tablet. |
| `title` | `Filament` | The card heading. |
| `language` | your HA language | `en` or `nl`. Only needed to show the card in another language than your Home Assistant user. |
| `entity` | found by itself | The stock sensor. Only needed if you have more than one. |

```yaml
type: custom:ams-filament-stock-card
view: shelf
title: Filament shelf
```

## Entities

The integration adds a device **Filament stock** with:

| Entity | What it shows |
| --- | --- |
| `sensor.filament_stock` | Spools in stock (ordered not counted). The full list is in the attribute `spools`; the card reads it. |
| `sensor.filament_stock_sealed_spools` | Sealed spools |
| `sensor.filament_stock_open_spools` | Open spools |
| `sensor.filament_stock_ordered_spools` | Spools on order |
| `sensor.filament_stock_spools_in_ams` | Spools sitting in an AMS right now |
| `sensor.filament_stock_total_filament` | Total filament in stock, in kg (sealed spools count as 1 kg) |
| `button.filament_stock_all_arrived` | All ordered spools arrived |

With print costs on, three cost sensors are added; see [Print costs](#print-costs-optional). With refills on, `sensor.filament_stock_spools` is added; see [Refills and empty spools](#refills-and-empty-spools-optional).

## Everyday use

| You… | Do this |
| --- | --- |
| load a new Bambu spool into the AMS | Nothing. The oldest sealed spool of that colour becomes open (with refills on: see [Refills and empty spools](#refills-and-empty-spools-optional)). |
| finish a spool | Nothing. At 10 g it is written off. Took it out earlier? Tap the colour, then **Empty → Sure?**. |
| buy filament | **+** → *Ordered* → tap the colours. When the parcel arrives: **Arrived** or **All arrived**. |
| buy filament and put it straight on the shelf | **+** → *In stock* → tap the colours. |
| added one too many | Tap the colour, then **−** on that sealed spool: exactly that one is removed. |
| use a spool without RFID or on an external holder | Add it as sealed, then set its weight with the action `ams_filament_stock.set_weight` (this makes it open). |

### Actions

The card uses these actions. You can also use them yourself in automations or from **Developer tools → Actions**.

| Action | Fields | What it does |
| --- | --- | --- |
| `ams_filament_stock.add` | `fid`, `type`, `hex`, `color`, `count`, `status` (`sealed`/`ordered`), `refill` (optional) | Add spools |
| `ams_filament_stock.finished` | `id` | Remove one spool (empty) |
| `ams_filament_stock.remove_sealed` | `fid`, `hex` | Remove the newest sealed spool of that colour (the card's **−** removes the exact spool instead, with `finished`) |
| `ams_filament_stock.arrived` | `id` (optional) | Ordered → sealed. Without `id`: all ordered spools |
| `ams_filament_stock.set_weight` | `id`, `g` | Set the remaining weight |
| `ams_filament_stock.set_refill` | `id` (optional), `refill` | Sealed or ordered spool → refill (`true`) or with spool (`false`). Without `id`: all sealed and ordered spools |
| `ams_filament_stock.set_empty_spools` | `count` | Set the number of empty spools |

You can find a spool's `id` in **Developer tools → States → sensor.filament_stock**, attribute `spools`. Example:

```yaml
action: ams_filament_stock.set_weight
data:
  id: "1734000000000-4"
  g: 273
```

### Using the stock in your own automations

The state is the number of spools in stock (ordered ones not included). The list is in the attribute `spools`, so you can use it in templates, for example:

```jinja
{# sealed PLA Basic Black spools left #}
{{ state_attr('sensor.filament_stock', 'spools')
   | selectattr('fid', 'eq', 'GFA00') | selectattr('hex', 'eq', '#000000')
   | selectattr('status', 'eq', 'sealed') | list | count }}
```

When a spool shows up that wasn't in stock, the integration also fires the event `ams_filament_stock_unexpected` with `uuid`, `type`, `color` and `hex`. You can trigger your own automations on it.

---

## Print costs (optional)

Off by default. Turn it on with ⚙️ **Configure** on the integration → **Track print costs**. A second screen asks for:

- **Default price per roll** (default €25): used for every filament type without its own price.
- **Electricity price**: a fixed price per kWh, or a **price sensor** (e.g. a dynamic tariff). The sensor wins when it's set.

Prices per type are optional: when print costs are on, the **+** screen of the card has a field *Price per roll*. It is remembered for that filament type and filled in next time.

**How it's calculated**
- **Filament:** ha-bambulab reports the grams per AMS tray for each print. Each tray's spool → its type → price per roll ÷ spool size (the tray's `tray_weight`, usually 1000 g). Multi-colour prints are split automatically. A failed print counts the share that was printed.
- **Electricity:** an estimate, not a meter: the average power of your printer model × the print time × the price *of that minute*. Values used: A1 mini 60 W, A1 90 W, P1P/P1S 110 W, P2S 120 W, X1/X1C 130 W, X1E 140 W, P3C 150 W, H2S 160 W, H2D 180 W, other models 120 W.

**What you get**

| Entity | What it shows |
| --- | --- |
| `sensor.filament_stock_last_print_cost` | Cost of the last print; attributes: name, outcome, grams, filament, electricity, duration, spools |
| `sensor.filament_stock_current_print_cost` | Cost so far of the running print (0 when idle) |
| `sensor.filament_stock_total_print_costs` | All print costs together. Home Assistant keeps its history, so you get months and years in the statistics graphs |

The card shows one line under the header ("Last print €2.65" or "Printing: €1.20 so far"); tap it for the recent prints.

After every print the event `ams_filament_stock_print_finished` fires with the same data. Want a permanent archive? Add a [File](https://www.home-assistant.io/integrations/file/) notify entity and an automation like:

```yaml
triggers:
  - trigger: event
    event_type: ams_filament_stock_print_finished
actions:
  - action: notify.send_message
    target: { entity_id: notify.print_log }   # your File notify entity
    data:
      message: >-
        {{ trigger.event.data.end[:16] }};{{ trigger.event.data.name }};{{ trigger.event.data.outcome }};{{ trigger.event.data.grams }};{{ trigger.event.data.total_eur }}
```

## Refills and empty spools (optional)

A **refill** is filament without a spool: you put it on an empty spool you already have, and that goes into the AMS. This part keeps track of which sealed filament is a refill, and how many empty spools you have left.

Off by default. Nothing changes until you switch it on.

### Switching it on

1. **Settings → Devices & services → Filament stock → Configure.**
2. Turn on **Track refills and empty spools** and press **Submit**.
3. A second screen opens with three settings (see below). Press **Submit** again.
4. Refresh the browser (Ctrl+F5). The card now shows a line **Empty spools**.

### The settings

| Setting | Default | On | Off |
| --- | --- | --- | --- |
| **Track empty spools automatically** | on | A refill that goes into the AMS takes one empty spool. An open spool that runs out (or that you mark *Empty*) gives one back. | The count only changes when you change it on the card. |
| **Assume a refill went in** | on | The AMS can't tell a refill from a spool. When you have both of that colour sealed, a **refill** is opened. | A **spool with spool** is opened. |
| **Unknown roll is a refill** | off | A roll that wasn't in stock at all counts as a refill on one of your empty spools: one empty spool fewer. | It counts as a spool with spool; the count stays the same. |

Buying mostly refills? Turn all three on.

### First time: set up your stock

Everything already in your stock counts as *with spool* when you switch this on. To correct it once:

1. Tap **+** on the card. At the bottom: **All sealed and ordered: refill** (tap twice to confirm). Every sealed and ordered spool is now a refill.
2. Open a colour. Each sealed spool has a **Refill** button: turn it off for the few that do have a spool.
3. Tap the number after **Empty spools** and type how many empty spools you have.

Mostly spools with spool? Skip step 1 and turn **Refill** on for the few refills instead.

### Every day

- **Buying:** in the **+** screen, turn on the chip **Refill (no spool)** before you tap the colours. The card remembers it.
- **Refills look different:** a smaller coil in a dashed circle. Counts say how many are refills, e.g. `2 sealed (1 refill)`. In the shelf view and the detail list every roll has its own icon. Tiles and the list show one icon per colour: that one is dashed only when nothing of that colour is on a spool (no open roll, every sealed and ordered roll a refill).
- **Ordered refills:** the *On the way* row has a **Refill** button for that colour.
- **The card's header counts rolls of filament**, refills included: setting a roll to refill doesn't change it. The number of physical spools is `sensor.filament_stock_spools` (see below).
- **Wrong guess?** Say *Assume a refill went in* is on, but you put in the spool with spool. Then a refill was opened and one empty spool taken. Fix: turn **Refill** on for the sealed spool that's left, and tap **+** once at **Empty spools**.

### What happens when

Example: PLA Basic Black, 2 sealed refills and 1 sealed spool with spool, 4 empty spools. A new black roll goes into the AMS.

| Track empty spools | Assume a refill | Opened | Empty spools |
| --- | --- | --- | --- |
| on | on | a refill | 4 → 3 |
| on | off | the spool with spool | 4 |
| off | on | a refill | 4 (change it yourself) |
| off | off | the spool with spool | 4 |

Also:

- Only refills of that colour sealed → a refill is opened (with tracking on: one empty spool fewer). Only spools with spool → that one is opened, the count stays.
- A colour that wasn't in stock → added as open, and you get the "not in stock" message. Empty spools: one fewer only with **Unknown roll is a refill** on.
- An open spool runs out → one empty spool back (with tracking on), refill or not: you have the spool now.
- Removing a sealed or ordered spool with **−** → the count stays (it wasn't printed empty).

### For automations

`sensor.filament_stock_spools` is the number of spools you physically have: **empty** + **in use** (open) + **sealed with spool**. Refills and ordered filament don't count: they have no spool yet. The three parts are attributes (`empty`, `in_use`, `sealed`). It only exists while this part is switched on.

`sensor.filament_stock` also has the attributes `refills_enabled` and `empty_spools`. Warn yourself when you run low:

```yaml
triggers:
  - trigger: template
    value_template: "{{ state_attr('sensor.filament_stock', 'empty_spools') | int(0) < 2 }}"
actions:
  - action: persistent_notification.create
    data:
      message: Fewer than 2 empty spools left for refills.
```

### Switching it off

Turn off **Track refills and empty spools**. The card looks as before and `sensor.filament_stock_spools` is removed. The refill marks and the count are kept and come back when you switch it on again.

## How it works

```
AMS tray sensors (ha-bambulab)          card (+, Empty, Arrived, …)
        │ every minute                           │ calls ams_filament_stock.<action>
        ▼                                        ▼
   ┌─────────────── Filament stock integration ───────────────┐
   │ reads the list from .storage/ams_filament_stock, runs one     │
   │ step, saves it and updates sensor.filament_stock          │
   └───────────────────────────────────────────────────────────┘
        ▼
   sensor.filament_stock, attribute spools:
   [{id, fid, type, hex, color, status, uuid, g, since}, …]
```

- **The AMS slots** are found by their `tray_uuid` attribute, so every AMS is included without configuration. The integration skips empty slots, slots without RFID (uuid all zeros) and `*_active_tray` (a copy of the active slot).
- **All list logic** is in `logic.py`, a plain Python module without Home Assistant imports, with its own tests.
- **The list is stored** in `.storage/ams_filament_stock`, so it survives restarts and crashes. The big `spools` attribute is kept out of the recorder.
- **The card** is served by the integration and loaded on every dashboard automatically.

## Upgrading from 1.x

Version 2.0 has a new internal name (`ams_filament_stock` instead of `filament_stock`), because another integration already used that name. If you installed 1.x:

1. Write down your spools or take a screenshot of the card (your list does not carry over automatically).
2. Delete the integration in **Settings → Devices & services** and remove it in the Marketplace/HACS.
3. Restart, then install 2.0 as described above.
4. In your dashboards, change `custom:filament-stock-card` to `custom:ams-filament-stock-card`. Actions are now `ams_filament_stock.*`.

## Good to know

- **Removing the integration deletes your list.** *Settings → Devices & services → Filament stock → Delete* also removes `.storage/ams_filament_stock`. To reinstall or update, use the Marketplace (that only replaces the code, your stock stays). Home Assistant backups include the list.
- **A spool from an order you didn't mark as arrived** opens the oldest *ordered* spool of that colour when there's no sealed one, so it isn't counted twice.
- **An AMS that drops out for a while** doesn't make written-off spools come back: they stay remembered until their slot is seen holding something else.

## Troubleshooting

**The card says "Custom element doesn't exist: ams-filament-stock-card".**
Refresh the browser (Ctrl+F5). In the phone app, go to **Settings → Companion app → Debugging → Reset frontend cache**. Also check that the integration is added (step 3).

**The card says "Filament stock not available".**
The card can't find the stock sensor. Since 2.1.4 it finds it even when it isn't called `sensor.filament_stock` (that name can be taken by another integration). Still there? Then the integration isn't loaded: look at **Settings → Devices & services → Filament stock** and **Settings → System → Logs**. Refresh the browser after updating (Ctrl+F5).

**My spool in the AMS is not picked up.**
Only spools with a Bambu RFID tag are tracked automatically. Check the tray sensor: `tray_uuid` must not be all zeros.

**The weight is wrong.**
The AMS can only estimate it for Bambu spools it has tracked from the start. Correct it with `ams_filament_stock.set_weight`. Because weights only go down, the sync won't undo your correction.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install pytest && .venv/bin/pytest   # list logic
npm install && npm test                                                     # card logic
```

## Credits

- The colour names and codes in `filament-colors.json` come from `filaments_color_codes.json` in [BambuStudio](https://github.com/bambulab/BambuStudio), so they match the labels on the spools.
- The AMS data comes from [ha-bambulab](https://github.com/greghesp/ha-bambulab).

This is a personal project, not affiliated with Bambu Lab.

## License

MIT
