# Boards

The player has two boards joined by a 14-way ribbon cable: a main board (processor, amplifiers, power, microSD) and a control board (screen, encoder, four buttons).

**Status:** the main board is placed, routed and passes KiCad's rule check, but nobody else has reviewed it and none has been ordered or built. The control board is a draft: placed and routed, but the screen's position comes from the maker's drawing, so it is marked "do not order" until a real module has been measured.

## Files

| Path | Contents |
| --- | --- |
| `tools/circuit.py` | Every part and connection for both boards, with checks: every net has at least two pins, the ribbon is identical at both ends, no processor pin is used twice |
| `circuit-two-boards.md` | The readable list that script writes. Edit the Python file, not the list |
| `boomlet32-main.kicad_pcb` | The routed main board: 88 x 67 mm, two layers |
| `boomlet32-main-back.svg`, `boomlet32-main-front.svg` | Pictures of the two sides. "Back" faces the back panel and carries the machine-assembled parts |
| `boomlet32.pretty/` | Footprints for the USB-C socket, power switch and inductor, drawn from the makers' drawings |
| `manufacturing/` | Gerber and drill files (zipped), the JLCPCB parts list and placement file, a full parts list and the rule-check report |
| `tools/` | The scripts that produce all of the above |

## Ordering the main board

Upload to JLCPCB:

1. `manufacturing/boomlet32-main-gerbers.zip` as the board: two layers, 1.6 mm, 88 x 67 mm.
2. For assembly, `manufacturing/jlcpcb-bom-main.csv` and `manufacturing/jlcpcb-cpl-main.csv`. Assemble the top side only.

Check JLCPCB's placement preview before paying. Its library does not always agree with KiCad about which way a part faces; `tools/export_jlcpcb.py` corrects the cases found so far, and the correction for the boost converter (SOT-563) is an assumption.

Soldered by hand afterwards: the USB-C socket, the power switch, the ribbon header, the screw terminals and the pin headers. The USB-C socket and power switch go on the same side as the assembled parts; everything else goes on the other side.

Part numbers were looked up in a public copy of JLCPCB's library in December 2026. Stock changes, so expect to substitute a part or two.

## Why some parts are not JLCPCB basic parts

JLCPCB charges a loading fee for every BOM line that is not in its basic library, so the board uses basic parts wherever one does the same job. Twelve lines are not basic. The rule for swapping was that a basic part must not change what the board does or how long the battery lasts. Checked in December 2026.

| Part | LCSC | Why it stays |
|---|---|---|
| ESP32-S3-WROOM-1-N16R8 (U1) | C2913202 | The processor module. No module is a basic part. It also forces Standard assembly instead of Economic |
| MAX98357AETE+T (U7, U8) | C910544 | The two speaker amplifiers. No digital-input amplifier is a basic part |
| TPS61023DRLR (U9) | C919459 | 5 V boost converter for the amplifiers. No basic boost converter supplies the current two 3 W amplifiers need |
| 1 uH 4 x 4 mm inductor (L1) | C19192531 | Belongs to the boost converter; basic inductors are small signal types that cannot carry its current |
| 750k resistor (R39) | C122545 | With R40 (100k) it sets the boost output to 5 V. 750k is not basic in any size. Making the value from basic resistors would add a part and a joint to the feedback node, in the most crowded corner of the board |
| DM3AT-SF-PEJM5 (J9) | C114218 | microSD socket. No card socket is a basic part |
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

The control board is rebuilt with `tools/generate_control_board.py` followed by `BOARD=boomlet32-control.kicad_pcb tools/autoroute.py`; its screen position, mounting holes and the case's screen opening are set at the top of that file.

`tools/generate_main_board.py` holds the main board's placement. Large parts are placed by hand there; resistors and capacitors are packed automatically into a rectangle per function block. A few power tracks that the autorouter cannot manage (the boost converter and the USB-C socket's supply pins) are drawn there too. The autorouter gives a different result on every run, which is why `route_best.sh` runs it more than once.
