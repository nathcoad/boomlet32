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

## Rebuilding

The circuit list needs only Python 3:

    python3 tools/circuit.py

The board needs KiCad 10 and, for routing, [Freerouting](https://github.com/freerouting/freerouting) with a Java 25 runtime:

    python3 tools/make_footprints.py                               # writes boomlet32.pretty
    FREEROUTING_JAR=/path/to/freerouting.jar tools/route_best.sh   # place, route several times, keep the best
    tools/build.sh                                                 # rule check, parts lists, gerbers, pictures

The control board is rebuilt with `tools/generate_control_board.py` followed by `BOARD=boomlet32-control.kicad_pcb tools/autoroute.py`; its screen position, mounting holes and the case's screen opening are set at the top of that file.

`tools/generate_main_board.py` holds the main board's placement. Large parts are placed by hand there; resistors and capacitors are packed automatically into a rectangle per function block. A few power tracks that the autorouter cannot manage (the boost converter and the USB-C socket's supply pins) are drawn there too. The autorouter gives a different result on every run, which is why `route_best.sh` runs it more than once.
