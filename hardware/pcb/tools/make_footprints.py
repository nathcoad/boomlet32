#!/usr/bin/env python3
"""Write the four footprints that KiCad's own libraries lack into boomlet32.pretty.

Plain Python, no KiCad needed. Dimensions are from the makers' drawings:
  USB-C socket   Shouhan TYPE-C 16PLC-H10.0 (LCSC C3151747): upright, 16 pins, 10 mm tall
  Slide switch   Shouhan SS12D07 / SK12D07 family: upright, 3 pins at 2 mm, body 4.7 mm tall. The
                 VG4 (4 mm lever) drawing was used; the board carries the VG6 (6 mm lever, LCSC
                 C2939728), whose lever tip is 10.7 mm above the board.
  Screw terminal Cixi Kefa KF128-2.54-2P (LCSC C474920): two pins at 2.54 mm in 1.3 mm holes, no
                 locating pegs. Hole size and body outline from the maker's part in the EasyEDA library.
                 Drawn with the wire openings towards +y; which side of the real part that is has not
                 been checked, but without pegs it can be soldered in either way round.
  Inductor       Sunltech SLO0420T series (LCSC C19192531 for 1 uH): 4 x 4 x 2 mm

The USB-C pin order is read from the drawing as seen from the component side. Check it against
a real part before ordering boards in quantity.
"""
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "boomlet32.pretty"
LIB.mkdir(exist_ok=True)

FONT = "(effects (font (size 0.8 0.8) (thickness 0.12)))"


def footprint(name, description, attr, body, courtyard, pads):
    bw, bh = body
    cw, ch = courtyard
    lines = [
        f'(footprint "{name}" (version 20240108) (generator "boomlet32") (layer "F.Cu")',
        f'  (descr "{description}")',
        f"  (attr {attr})",
        f'  (fp_text reference "REF**" (at 0 {-ch / 2 - 0.8:.2f}) (layer "F.SilkS") {FONT})',
        f'  (fp_text value "{name}" (at 0 {ch / 2 + 0.8:.2f}) (layer "F.Fab") {FONT})',
        f'  (fp_rect (start {-bw / 2} {-bh / 2}) (end {bw / 2} {bh / 2}) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
        f'  (fp_rect (start {-cw / 2} {-ch / 2}) (end {cw / 2} {ch / 2}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
    ]
    lines += ["  " + p for p in pads]
    lines.append(")")
    (LIB / f"{name}.kicad_mod").write_text("\n".join(lines) + "\n")


def hole(number, x, y, size, drill):
    drill_text = f"(drill oval {drill[0]} {drill[1]})" if isinstance(drill, tuple) else f"(drill {drill})"
    return (f'(pad "{number}" thru_hole oval (at {x} {y}) (size {size[0]} {size[1]}) {drill_text} '
            f'(layers "*.Cu" "*.Mask"))')


def smd(number, x, y, size):
    return (f'(pad "{number}" smd roundrect (at {x} {y}) (size {size[0]} {size[1]}) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.1))')


# USB-C: two rows 1.4 mm apart, 0.4 mm holes; four shell slots 1.4 x 0.5 mm. Pads are 0.76 mm wide so that the
# ring round each hole is 0.18 mm, JLCPCB's minimum on a two-layer board.
xs = (-3.25, -2.30, -1.35, -0.45, 0.45, 1.35, 2.30, 3.25)
row_a = ("A1", "A4", "A5", "A6", "A7", "A8", "A9", "A12")
row_b = ("B12", "B9", "B8", "B7", "B6", "B5", "B4", "B1")
pads = [hole(n, x, -0.7, (0.76, 0.9), 0.4) for n, x in zip(row_a, xs)]
pads += [hole(n, x, 0.7, (0.76, 0.9), 0.4) for n, x in zip(row_b, xs)]
pads += [hole("SH", x, y, (1.8, 0.9), (1.4, 0.5)) for x in (-2.0, 2.0) for y in (-1.93, 1.93)]
footprint("USB_C_Receptacle_Shouhan_16PLC-H10.0_Vertical",
          "Upright USB-C 2.0 socket, through-hole, 10 mm tall, Shouhan TYPE-C 16PLC-H10.0",
          "through_hole", (9.5, 3.86), (10.0, 5.4), pads)

# Slide switch: pins 1-2-3 at 2 mm; two frame tabs 8.3 mm apart (1.2 x 0.4 mm, across the row).
pads = [hole(str(i + 1), x, 0, (1.3, 1.9), 0.9) for i, x in enumerate((-2.0, 0.0, 2.0))]
pads += [hole("SH", x, 0, (1.3, 2.1), (0.7, 1.5)) for x in (-4.15, 4.15)]
footprint("SW_Slide_SPDT_Shouhan_12D07_Vertical",
          "Upright slide switch, 8.7 x 4.4 mm body 4.7 mm tall, Shouhan SS12D07 / SK12D07 family",
          "through_hole", (8.7, 4.4), (10.0, 4.9), pads)

# Inductor: pads 1.5 x 4.3 mm with a 1.5 mm gap.
footprint("L_Sunltech_SLO0420T",
          "Molded power inductor 4 x 4 x 2 mm, Sunltech SLO0420T series",
          "smd", (4.0, 4.0), (5.0, 4.8), [smd("1", -1.5, 0, (1.5, 4.3)), smd("2", 1.5, 0, (1.5, 4.3))])

# Screw terminal: origin on pin 1, like KiCad's own terminal blocks.
name = "TerminalBlock_Kefa_KF128-2.54-2P"
(LIB / f"{name}.kicad_mod").write_text("\n".join([
    f'(footprint "{name}" (version 20240108) (generator "boomlet32") (layer "F.Cu")',
    '  (descr "Screw terminal, 2 way, 2.54 mm, Cixi Kefa KF128-2.54-2P, wires enter from +y")',
    "  (attr through_hole)",
    f'  (fp_text reference "REF**" (at 1.27 -4.4) (layer "F.SilkS") {FONT})',
    f'  (fp_text value "{name}" (at 1.27 4.4) (layer "F.Fab") {FONT})',
    '  (fp_rect (start -1.47 -3.2) (end 4.01 3.2) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))',
    '  (fp_line (start -1.47 2.6) (end 4.01 2.6) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
    '  (fp_rect (start -1.47 -3.2) (end 4.01 3.2) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
    '  (fp_rect (start -1.72 -3.6) (end 4.26 3.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
    "  " + hole("1", 0, 0, (2.2, 2.2), 1.3), "  " + hole("2", 2.54, 0, (2.2, 2.2), 1.3), ")"]) + "\n")

print("wrote", ", ".join(sorted(p.name for p in LIB.glob("*.kicad_mod"))))
