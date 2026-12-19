# Research: supporting printers other than Bambu Lab (19-12-2026)

Trigger: a user asked whether it works with the Snapmaker U1. Answer given: not now, only as a manual
stock list; asked them to open an issue with screenshots of the U1's sensor attributes. Nothing built.

## What the integration needs from a printer

| Need | Why | Bambu (ha-bambulab) today |
|---|---|---|
| Unique ID per spool (RFID UID) | Ties a loaded spool to exactly one stock spool | `tray_uuid` |
| Type + colour per slot | Which spool it is | `name`, `color` |
| Remaining (g or %) + spool size | Weight updates | `remain`, `remaining_weight_g`, `tray_weight` |
| Print status | Print costs: start/end | `print_status` |
| Grams per slot per print | Print costs: which spool used what | `print_weight` |

The spool ID is the key. Without it only type+colour matching is possible (two black PLA rolls are
indistinguishable). In code: a second "source" next to ha-bambulab that yields the same per-slot and
per-printer shape; `logic.py` and `costs.py` can stay as they are.

## Printers

| Printer + multi-material | RFID | Route into HA | Verdict |
|---|---|---|---|
| Snapmaker U1 (4 toolheads) | Yes, Snapmaker tags only (extended firmware: others too, via OpenRFID) | Moonraker; per-slot object `filament_detect` (`/printer/objects/query?filament_detect`, `info[]`, `VENDOR: NONE` = no tag) | Best candidate. HA's Moonraker integration likely doesn't expose it, so we'd query Moonraker ourselves. Users report flaky detection; a drybox blocks the reader. Reader is ISO 14443 only (no OpenPrintTag). |
| Creality K2 Plus + CFS | Yes, Creality tags | Community `ha_creality_ws`; no CFS/RFID data found | Unclear, needs a tester |
| Anycubic Kobra S1 + ACE Pro | No | Community Anycubic Cloud fork or LAN integration: ACE slots (material/colour), grams used | Type+colour only, no ID |
| Elegoo Centauri Carbon + CANVAS | Yes, Elegoo tags | Community "Elegoo Printers" (has Spoolman link); CANVAS slots unknown | Unclear |
| QIDI Plus4/Q2 + QIDI Box | Yes, but no unique ID per spool | None found | Weak |
| Prusa Core One/MK4 + MMU3 | No | PrusaLink (core): MMU only on/off | No |

Spoolman: Klipper users often already track stock there (usage flows via Moonraker, not HA). An
"import from Spoolman" path might serve them better than per-printer support.

## Proposal (not decided)

1. Now: build nothing. Wait for a U1 user to share real `filament_detect` data — what is known comes
   from forums and the third-party extended firmware, not official docs.
2. Then: Moonraker as a second source, U1 first; it also opens the door to other Klipper printers.
3. Anycubic / Elegoo only on request, with someone to test.

## Sources

- https://forum.snapmaker.com/t/u1-and-rfid-standard/39948
- https://forum.snapmaker.com/t/rfid-and-dryboxes/40217
- https://forum.snapmaker.com/t/spool-detection-hardly-ever-works/41480
- https://snapmakeru1-extended-firmware.pages.dev/design/filament_detect.html
- https://snapmakeru1-extended-firmware.pages.dev/rfid_support.html
- https://www.snapmaker.com/blog/snapmaker-u1-firmware-now-on-github
- https://clawhub.ai/skills/snapmaker
- https://community.home-assistant.io/t/ha-creality-ws-thread/940980
- https://wiki.creality.com/en/cfs/function-work-flow-cfs
- https://community.home-assistant.io/t/anycubic-cloud-lan-a-maintained-integration-filament-tracking-in-grams-direct-lan-control-and-a-fix-if-your-slicer-token-vanished/1021360
- https://community.home-assistant.io/t/anycubic-cloud-integration-for-home-assistant-maintained-fork-with-mqtt-ace-files-and-camera/1017393
- https://github.com/danielcherubini/elegoo-homeassistant
- https://help.simplyprint.io/en/article/the-qidi-material-standard-nfcrfid-for-the-qidi-box-ns0c8d/
- https://wiki.qidi3d.com/en/QIDIBOX/basic-function
- https://home-assistant.io/integrations/prusalink
- https://github.com/Disane87/spoolman-homeassistant
