# Boards

The player has two boards joined by a 14-way ribbon cable: a main board (processor, amplifiers, power, microSD) and a control board (screen, encoder, four buttons).

**Status:** the main board is placed, routed and passes KiCad's rule check, but nobody else has reviewed it. Both boards were ordered from JLCPCB on 30 December 2026 and none has been built or tested yet. The control board is placed, routed and passes the same check. Its screen position was checked with a real module on a 3D-printed copy of the board (`tools/make_mockup.py`). The screen was tried on 3.3 V on 30 December 2026 and works, so neither board needs the 5 V change described in [design.md](../../docs/design.md).

## Files

| Path | Contents |
| --- | --- |
| `tools/circuit.py` | Every part and connection for both boards, with checks: every net has at least two pins, the ribbon is identical at both ends, no processor pin is used twice |
| `circuit-two-boards.md` | The readable list that script writes. Edit the Python file, not the list |
| `boomlet32-main.kicad_pcb` | The routed main board: 88 x 67 mm, two layers |
| `boomlet32-main-back.svg`, `boomlet32-main-front.svg` | Pictures of the two sides. "Back" faces the back panel and carries the machine-assembled parts |
| `boomlet32.pretty/` | Footprints for the USB-C socket, power switch, screw terminals and inductor, drawn from the makers' drawings or published parts |
| `boomlet32-*.kicad_dru` | Extra checks for JLCPCB's limits on component holes |
| `manufacturing/` | Gerber and drill files (zipped) for both boards, the JLCPCB parts list and placement file for the main board, a full parts list and the rule-check reports |
| `tools/` | The scripts that produce all of the above |

## Ordering the main board

Upload to JLCPCB:

1. `manufacturing/boomlet32-main-gerbers.zip` as the board: two layers, 1.6 mm, 88 x 67 mm.
2. For assembly, `manufacturing/jlcpcb-bom-main.csv` and `manufacturing/jlcpcb-cpl-main.csv`. Assemble the top side only.

Check JLCPCB's placement preview before paying. Its library does not always agree with KiCad about which way a part faces; `tools/export_jlcpcb.py` corrects the cases found so far, from the previews of earlier versions of this board.

Soldered by hand afterwards: the USB-C socket, the power switch, the ribbon header, the screw terminals and the pin headers. The USB-C socket and power switch go on the same side as the assembled parts; everything else goes on the other side, where the labels name each connector.

**Screw terminals:** the thin line on each printed outline marks the side the wires go in. Hold a terminal over it and turn it so its wire openings are on that side before soldering. Battery openings face up, away from the row of machine-assembled parts below; speaker openings face the middle of the board.

Part numbers were looked up in a public copy of JLCPCB's library in December 2026. Stock changes, so expect to substitute a part or two.

## Ordering the control board

Upload `manufacturing/boomlet32-control-gerbers.zip` as a separate order item: two layers, 1.6 mm, 84 x 94 mm, no assembly. Every part on it is soldered by hand.

## Why some parts are not JLCPCB basic parts

JLCPCB charges a loading fee for every BOM line that is not in its basic library, so the board uses basic parts wherever one does the same job. Thirteen lines are not basic, or not confirmed to be. The rule for swapping was that a basic part must not change what the board does or how long the battery lasts. Checked in December 2026.

| Part | LCSC | Why it stays |
|---|---|---|
| ESP32-S3-WROOM-1-N16R8 (U1) | C2913202 | The processor module. No module is a basic part. It also forces Standard assembly instead of Economic |
| MAX98357AETE+T (U7, U8) | C910544 | The two speaker amplifiers. No digital-input amplifier is a basic part |
| TPS61023DRLR (U9) | C919459 | 5 V boost converter for the amplifiers. No basic boost converter supplies the current two 3 W amplifiers need |
| MPZ2012S601AT000 bead (FB1 to FB4) | C21519 | Carries the speaker current, about 0.9 A at 3 W into 4 ohm, and is rated 2 A. The basic bead of the same size (C1017) is listed at 500 mA. Whether C21519 is basic was not confirmed |
| 1 uH 4 x 4 mm inductor (L1) | C19192531 | Belongs to the boost converter; basic inductors are small signal types that cannot carry its current |
| 750k resistor (R39) | C122545 | With R40 (100k) it sets the boost output to 5 V. 750k is not basic in any size. Making the value from basic resistors would add a part and a joint to the feedback node, in the most crowded corner of the board |
| DM3AT-SF-PEJM5 (J9) | C49260564 | microSD socket. No card socket is a basic part. C49260564 is listed as DM3AT-SF-PEJM5(21); the usual listing, C114218, was out of stock on 30 December 2026. The shop's photos show the same socket. JLCPCB's preview does not draw this part or L1 |
| MAX17048G+T10 (U6) | C2682616 | Battery gauge. No basic equivalent |
| TLV75733PDBVR (U5) | C485517 | 3.3 V regulator. The basic regulators lose more voltage and draw more current themselves, which would shorten battery life |
| TP4056 (U4) | C16581 | Charger. Listed as "preferred", not basic |
| DW01A (U3) | C351410 | Battery protection. No basic equivalent was found |
| USBLC6-2SC6 (U2) | C7519 | USB protection. No basic equivalent was found |
| 2 A resettable fuse (F1, F2) | C18198340 | No basic equivalent was found |

For the last three, "not found" means a search of a public copy of the library turned up nothing; it is not proof that none exists.

One part went the other way: the 1.2k charge-current resistor (R30) is 0603 while every other resistor is 0402, because 1.2k is a basic part only in 0603 (C22765).

## Switching charging off from software

GPIO41 high stops the charger (Q14 pulls the TP4056's enable pin low). The pin's default is the other way: R44 holds the enable pin high and R45 holds Q14 off, so the board charges at 1 A whenever the processor is off, asleep or not programmed, and a flat battery always charges.

This is there to keep USB audio from a phone possible. A phone will not supply the 1 A the charger takes; with charging off the player takes only what it needs to run. No firmware uses the pin yet, and it has not been tested on a built board.

The control signal is also on pin 4 of the unfitted spare header (J6). GPIO40 used to be on pin 3 of that header and no longer is: with the charge switch added, the board would not route with it connected (three attempts each left one link open). GPIO40 is still free and can be reached at pad 33 of the processor module.

## Rebuilding

The circuit list needs only Python 3:

    python3 tools/circuit.py

The board needs KiCad 10 and, for routing, [Freerouting](https://github.com/freerouting/freerouting) with a Java 25 runtime:

    python3 tools/make_footprints.py                               # writes boomlet32.pretty
    FREEROUTING_JAR=/path/to/freerouting.jar tools/route_best.sh   # place, route several times, keep the best
    tools/build.sh                                                 # rule check, parts lists, gerbers, pictures

The control board is rebuilt with `tools/generate_control_board.py` followed by `BOARD=boomlet32-control.kicad_pcb tools/autoroute.py`; its screen position, the module's mounting holes and the case's screen opening are set at the top of that file.

`tools/generate_main_board.py` holds the main board's placement. The power parts, the amplifiers and every capacitor that belongs beside a particular pin are placed by hand; pull-ups and similar parts are packed automatically into a rectangle per function block. All tracks that carry real current are drawn there too, so the autorouter only does the signals. `route_best.sh` runs the autorouter with several settings side by side (`JOBS` limits how many at once) and keeps the first result with nothing open. The autorouter usually leaves a few links; `tools/finish.py` closes those, moving light tracks aside where it has to.

Ground is not routed. `tools/ground.py` puts a via beside every ground pad and a grid of vias between the two ground areas, and after filling it joins any patch that is still separate.

## Screen header

The control board has five pads for the screen. The 4-pin module (GND, VDD, SCL, SDA) goes in the four on the left, seen from the front. The fifth, marked RST, stays empty: it is for modules that have a reset pin.

## Layout review (23 December 2026)

The first routed version of the main board passed KiCad's rule check but had faults such a check does not look for: capacitors up to 33 mm from the chips they serve, only three ground vias, and thin tracks to the cells and the left speaker. It was never ordered. The board was placed again with these rules:

- **Boost converter:** laid out like the example in the TPS61023 datasheet (figure 10-1), with the output capacitors directly across the output and ground pins.
- **Regulator:** moved next to the module's supply pin.
- **Current path:** cells, fuses and protection at the bottom left, then up the left edge to the boost converter.
- **Pull-ups and test pads:** next to the parts and copper they belong to, instead of across the board from them. On the board the test pads are TP1 battery, TP2 system supply, TP3 3.3 V, TP4 amplifier 5 V and TP5 ground.
- **Heat pads:** the charger, both amplifiers and the battery gauge have vias under them.

The battery current goes through two transistors side by side (Q7 and Q15) instead of one, so each runs cooler.

A second look the same day, at a 3D picture of the board with its parts on, found faults on the wiring side:

- **Battery terminals:** their wire openings were 1.4 mm from the ribbon header, so no wire would have gone in. The header moved to the middle of the board, which leaves about 10 mm free above the terminals.
- **Right speaker terminal:** its openings faced the case wall, 4 mm away. It is turned round, and its two connections are swapped to match.
- **Terminal holes:** the borrowed footprint had 1.1 mm holes and two locating pegs. The maker's part (KF128-2.54-2P) uses 1.3 mm holes and has no pegs, so it now has a footprint of its own.
- **Labels:** polarity, pin names and purpose are printed beside every connector on both boards.

Three part values changed at the same time: R22 and R25 went from 100k to 1M (they drain each cell all the time, also after the low-battery cut-off), R31 from 10k to 1k (faster change-over to the cells when USB is unplugged), and C28 was added beside the memory card socket.

## Review before ordering (30 December 2026)

- Both boards' connections match the circuit list, and the chips' pin numbers were checked against KiCad's own symbols. The amplifier, boost converter, regulator and processor were also checked against their datasheets. The battery gauge and the charger were checked against published pin lists.
- The rings round the USB socket's pin holes were 0.13 mm, below JLCPCB's 0.18 mm minimum for a two-layer board. The pads are now 0.76 mm wide instead of 0.66 mm.
- `tools/make_mockup.py main` makes a printable copy of the main board, to try the screw terminals, headers, USB socket and power switch before ordering. The four screw terminals fit it; the print's holes are 0.3 mm larger than the board's.
- JLCPCB's placement preview showed pin 1 in the right place on all 24 chips and transistors, and both LEDs and D1 the right way round. J9 and L1 are not drawn in the preview.
- JLCPCB's matched parts list agreed with `manufacturing/jlcpcb-bom-main.csv` for all 110 parts.
