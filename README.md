# Filament stock for Home Assistant + Bambu Lab AMS

A filament stock list that keeps itself up to date from your Bambu Lab AMS, plus a Lovelace card to view and edit it. It covers sealed spools on the shelf, open spools in or next to the AMS, and spools still on order.

![Tiles view](images/hero.png)

It is plain Home Assistant. You need one template sensor, one Jinja macro, a few scripts and one card. There is no extra integration, no database and no add-on.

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

1. **Home Assistant 2024.10 or newer.** It was built and tested on 2026.12.
2. **The [ha-bambulab](https://github.com/greghesp/ha-bambulab) integration** with your printer and AMS added. It was tested with v3.0. The AMS slots show up as sensors such as `sensor.<printer>_ams_1_tray_1`.
3. **A way to edit files in your `/config` folder.** For example the *File editor* or *Studio Code Server* add-on, or a Samba share.

Quick check that your AMS is compatible: go to **Developer tools → States**, open one of your `..._tray_1` sensors and look at the attributes. You should see `tray_uuid`, `filament_id`, `color` and `remain`. If those are there, you're good.

## Installation, step by step

The repository has three folders. Each one goes into the folder with the same name in your HA `/config`:

```
filament-stock/                       your Home Assistant /config
├── packages/filament_stock.yaml   →  /config/packages/filament_stock.yaml
├── custom_templates/filament_stock.jinja
│                                  →  /config/custom_templates/filament_stock.jinja
└── www/filament-stock-card.js     →  /config/www/filament-stock-card.js
    www/filament-colors.json       →  /config/www/filament-colors.json
```

Create a folder if it doesn't exist yet.

### Step 1: Turn on packages (skip if you already use them)

Open `/config/configuration.yaml` and add this under `homeassistant:`. If there is no `homeassistant:` section yet, add the whole block:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

This lets HA load every `.yaml` file in `/config/packages/`. The sensor, the scripts and the automation are all in one such file.

### Step 2: Copy the package and the macro

- Copy `packages/filament_stock.yaml` to `/config/packages/`.
- Copy `custom_templates/filament_stock.jinja` to `/config/custom_templates/`.

### Step 3: Choose where the notification goes

At the bottom of `filament_stock.yaml` is the automation that tells you when a spool appears that wasn't in stock. It uses `notify.notify`. To send it to your phone, change it to your own notify action:

```yaml
    actions:
      - action: notify.mobile_app_your_phone   # ← your own
```

You can find the name under **Developer tools → Actions** by typing `notify.`.

### Step 4: Check and restart

1. Go to **Developer tools → YAML** and click **Check configuration**. It should say *Configuration will not prevent Home Assistant from starting*.
2. Restart Home Assistant: **Settings → System → ⏻ (top right) → Restart Home Assistant**.

A full restart is needed this first time, because packages and custom templates are only loaded at startup. Later changes to the package only need **Developer tools → YAML → Template entities / Scripts / Automations** reloads.

After the restart, **Developer tools → States** should show `sensor.filament_stock` with state `0`.

### Step 5: Copy the card

- Copy `www/filament-stock-card.js` and `www/filament-colors.json` to `/config/www/`.

If you had to create the `www` folder, restart HA once more, so it gets served under `/local/`.

### Step 6: Register the card

1. Click your user name (bottom left) and turn on **Advanced mode**.
2. Go to **Settings → Dashboards**. Click **⋮** (top right), then **Resources**, then **+ Add resource**.
3. Fill in:
   - URL: `/local/filament-stock-card.js?v=1`
   - Resource type: **JavaScript module**
4. Click **Create**, then reload the browser page (Ctrl+F5, or pull down on the phone app).

### Step 7: Start tracking

Go to **Settings → Automations & scenes → Scripts**, open **Filament: start tracking** and click **Run**.

This takes every spool that is in your AMS right now and adds it as *open*, without notifications. From now on, new spools are picked up automatically. Until you run it, the sync adds nothing. That way you don't get a notification for every spool already loaded.

`sensor.filament_stock` now shows the number of spools in your AMS.

### Step 8: Add the card to a dashboard

Edit a dashboard, click **+ Add card**, scroll down to **Manual** and paste:

```yaml
type: custom:filament-stock-card
view: tiles
```

### Step 9: Add your sealed spools

Tap **+** on the card, choose a type (*PLA Basic*, *PETG HF*, …) and tap a colour once for every sealed spool you have. Tap **Done** when finished. The type chips show the types you already own first; **more…** shows the rest.

That's it. 🎉

---

## Card options

| Option | Default | What it does |
| --- | --- | --- |
| `view` | `tiles` | `tiles`: one spool per colour with counts. `shelf`: every spool drawn on its own, filled to what's left. `list`: one line per colour, heaviest first. |
| `compact` | `false` | Only for `tiles`: smaller tiles in one grid, no type headings. Nice for a wall tablet. |
| `title` | `Filament` | The card heading. |
| `entity` | `sensor.filament_stock` | Only needed if you renamed the sensor. |

```yaml
type: custom:filament-stock-card
view: shelf
title: Filament shelf
```

## Everyday use

| You… | Do this |
| --- | --- |
| load a new Bambu spool into the AMS | Nothing. The oldest sealed spool of that colour becomes open. |
| finish a spool | Nothing. At 10 g it is written off. Took it out earlier? Tap the colour, then **Empty → Sure?**. |
| buy filament | **+** → *Ordered* → tap the colours. When the parcel arrives: **Arrived** or **All arrived**. |
| buy filament and put it straight on the shelf | **+** → *In stock* → tap the colours. |
| added one too many | Tap the colour, then **−** on a sealed spool. |
| use a spool without RFID or on an external holder | Add it as sealed, then set its weight with the script `filament_set_weight` (this makes it open). |

### Scripts

The card calls these scripts. You can also use them yourself in automations or from **Developer tools → Actions**.

| Script | Fields | What it does |
| --- | --- | --- |
| `script.filament_start` | — | Run once: adopt the spools that are in the AMS now |
| `script.filament_add` | `fid`, `type`, `hex`, `color`, `count`, `status` (`sealed`/`ordered`) | Add spools |
| `script.filament_finished` | `id` | Remove one spool (empty) |
| `script.filament_remove_sealed` | `fid`, `hex` | Remove the newest sealed spool of that colour |
| `script.filament_arrived` | `id` (optional) | Ordered → sealed. Without `id`: all ordered spools |
| `script.filament_set_weight` | `id`, `g` | Set the remaining weight |

You can find a spool's `id` in **Developer tools → States → sensor.filament_stock**, attribute `spools`. Example:

```yaml
action: script.filament_set_weight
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

---

## How it works

```
AMS tray sensors (ha-bambulab)          card (+, Empty, Arrived, …)
        │ every minute                           │ calls a script
        ▼                                        ▼
   template sensor  ◄──── event filament_stock ──┘
   sensor.filament_stock
        │ reads its own list, runs filament_step(), writes the new list
        ▼
   attribute spools: [{id, fid, type, hex, color, status, uuid, g, since}, …]
```

- **The AMS slots** are found by their `tray_uuid` attribute, so every AMS is included without configuration. The sensor skips empty slots, slots without RFID (uuid all zeros) and `*_active_tray` (a copy of the active slot).
- **A trigger-based template sensor** fires every minute and on the custom event `filament_stock`. It reads its previous list from its own attributes, runs one step and stores the result.
- **All list logic is one Jinja macro** in `custom_templates/`. That keeps the YAML short and makes the logic testable.
- **Scripts are the API.** The card never changes state directly. It calls a script, which fires the event, so the sensor is the only thing that writes the list. This also works for users without admin rights, such as a wall tablet.
- **The sensor is kept out of the recorder.** The list is a big attribute and its history is useless. HA restores it after a restart.

## Troubleshooting

**The card says "Custom element doesn't exist: filament-stock-card".**
Check the resource URL from step 6, then hard-refresh the browser. In the phone app, go to **Settings → Companion app → Debugging → Reset frontend cache**.

**The card says "Filament stock not available".**
`sensor.filament_stock` doesn't exist. Run **Check configuration** and look at **Settings → System → Logs** for errors about `filament_stock`. Is the `.jinja` file in `/config/custom_templates/`? Did you restart after copying it?

**My spool in the AMS is not picked up.**
Only spools with a Bambu RFID tag are tracked automatically. Check the tray sensor: `tray_uuid` must not be all zeros. Did you run **Filament: start tracking**?

**The weight is wrong.**
The AMS can only estimate it for Bambu spools it has tracked from the start. Correct it with `script.filament_set_weight`. Because weights only go down, the sync won't undo your correction.

**I changed the card file, but nothing changes.**
Bump the version in the resource URL (`?v=2`) and refresh.

## Tests (optional)

```bash
npm install
npm test                                   # card logic
HA_LIVE=1 HA_URL=http://homeassistant.local:8123 HA_TOKEN=<long-lived token> npm test
                                           # also renders the macro on your HA via /api/template (read-only)
```

## Credits

- The colour names and codes in `filament-colors.json` come from `filaments_color_codes.json` in [BambuStudio](https://github.com/bambulab/BambuStudio), so they match the labels on the spools.
- The AMS data comes from [ha-bambulab](https://github.com/greghesp/ha-bambulab).

This is a personal project, not affiliated with Bambu Lab.

## License

MIT
