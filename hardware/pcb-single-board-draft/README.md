# Kids Music Player v2 board (2-layer, 100 x 84 mm)

> **Superseded (20 December 2026):** the player is now two boards joined by a ribbon cable (see `docs/design.md`). The circuit for the two boards is in [`../pcb/`](../pcb/). The boards themselves are not drawn yet: outlines wait for the screen, switches, encoder and cell holders to be measured. Everything below describes the older single board, kept for reference until then.

Status: **draft, routed**. KiCad design-rule check clean on 2026-12-19 (0 violations, 0 unconnected pads), manufacturing files exported. Do not order yet: see "Before ordering". Not fabricated, and the circuit has not been reviewed by anyone else or tested.

One board that stands behind the front panel of the "wide" enclosure concept (`hardware/enclosure/mockups/`, 182 x 112 x 52 mm). The screen, the two buttons and the volume knob are soldered straight onto it, and it charges and monitors one or two 18650 cells.

## What is on it

| Block | Parts | Notes |
| --- | --- | --- |
| Processor | ESP32-S3-WROOM-1-N16R8 | Same module as the first player's board, and the same pins for the encoder, audio, I2C and card switch. Antenna at the board edge, copper kept clear. USB goes straight to the module (no hub or serial bridge). |
| Screen | 2.42" SSD1309 I2C module, 128 x 64 (Core Electronics CE09964) | On the face side, on a 1x4 header and four 5 mm standoffs. Power comes from a switched 3.3 V rail. |
| Controls | EC11 encoder with push switch, two 12 mm tactile buttons | Through-hole, face side, in one row 68 mm below the top edge. Seen from the front: PLAY, NEXT, VOLUME. |
| Audio | One MAX98357A, screw terminal for the speaker | Runs from the battery rail. The shutdown pin is driven by GPIO47 through 200 k. Correction (21 December 2026): per the datasheet that value selects the right channel only, not the left+right mix; the mix needs about 634 k. |
| Batteries | Two screw terminals (BAT 1, BAT 2) for single-cell holders on leads | Cells in parallel. Each input has a 2 A resettable fuse and a reverse-polarity switch (AO3401A with an AO3400A driving its gate), so a cell put in backwards is simply ignored. |
| Protection | DW01A with two AO3400A in the negative lead | Over-discharge, over-charge and short-circuit cut-off. |
| Charging | TP4056, 1 A, from USB-C | Red LED charging, green LED done. Power path: with USB plugged in the player runs from USB (SS34), otherwise from the cells (AO3401A). |
| Fuel gauge | MAX17048 on the I2C bus | Voltage and percentage. |
| 3.3 V | TLV75733 (1 A, with enable) | The slide switch on the board edge drives the enable pin; charging still works when it is off. |
| Sleep | Two switched rails, both on GPIO21 | 3.3 V for the screen and the battery rail for the NFC reader are off in deep sleep. The buttons, the knob's push switch and the card switch have pull-ups and are on pins that can wake the chip. |
| microSD | Hirose DM3AT push-push socket at the top edge, SPI | For playing music from a card with no Wi-Fi. Card goes in from above, contacts facing the board. Power comes from the switched 3.3 V rail, so the card is off in deep sleep. 10 k pull-ups on CS, MOSI and MISO. The card-detect contact is not connected. No clock chip. |
| Connectors | 1x4 NFC reader (GND, VCC, SDA, SCL), 1x2 card switch, 1x8 spare pins | 2.54 mm headers for plug-in leads. |

JLCPCB assembles everything on the component side (single-sided assembly). The through-hole parts are soldered by hand: encoder, two buttons, screen header, three screw terminals and the pin headers.

## Pin use

| GPIO | Use | | GPIO | Use |
| --- | --- | --- | --- | --- |
| 1, 2 | Encoder A, B | | 16 | Play/pause button (new) |
| 4 | Encoder push | | 14 | Next button |
| 5, 6, 7 | I2S BCLK, LRCLK, data | | 15 | Card switch |
| 8, 9 | I2C SDA, SCL | | 19, 20 | USB |
| 10, 11, 12, 13 | microSD CS, MOSI, CLK, MISO (new) | | 21 | Screen and reader power, high = on (new) |
| 47 | Amplifier enable, high = on (new) | | 38, 39, 40, 41 | Spare header |
| 48 | USB power present, high = plugged in (new) | | | |

## Before ordering

1. **Measure the screen module.** The four mounting holes and the header position (`OLED_*` constants at the top of `tools/generate_board.py`) are scaled from the product photo, not measured. Check the header reads GND, VDD, SCL, SDA from the front, left to right.
2. **Placement rotations were checked against JLCPCB's preview on 2026-12-19.** `tools/export_jlcpcb.py` adds the corrections JLCPCB's part library needs (180 degrees for SOT-23, 270 for the other chips) and places each part by the centre of its pads. Check the preview again after changing a part or a footprint. Upload to a new quote; replacing the placement file in a saved quote scattered the parts.
3. **Part numbers** were checked against JLCPCB's library on 2026-12-19 (stock and package). The TLV75733 pinout (1 IN, 2 GND, 3 EN, 5 OUT) was not re-read from the datasheet.
4. The DW01A often stays off after a cell is first connected until USB power is applied once.
5. The NFC reader runs from the battery rail (3.4 to 4.7 V), not 5 V. It was unreliable on 3.3 V; whether it is reliable at the low end of the battery range is untested.

6. **microSD.** The enclosure needs a slot above the socket (board X 42 to 57 mm from the component side) or the card is fitted before the case is closed. Playing from the card needs firmware that does not exist yet.

## Files

- `tools/generate_board.py` - placement and netlist (KiCad's Python). Coordinates look at the component side, so the face side is mirrored left to right.
- `tools/autoroute.py`, `tools/build.sh`, `tools/export_jlcpcb.py`, `tools/check_gnd_islands.py` - the routing flow. It needs KiCad's Python, Java 25 or newer and the Freerouting jar saved as `tools/freerouting.jar` (not included; download it from the Freerouting project).
- `tools/post_route.py` - one zone-connection fix applied after routing.
- `kids-music-player-v2.kicad_pcb` - the board. `kids-music-player-v2-components.svg` and `-face.svg` are layer previews.
- `manufacturing/` - Gerber zip, JLCPCB BOM and placement files, full parts list, design-rule report.

The board is autorouted: connections are complete and rule-clean, not tidy.
