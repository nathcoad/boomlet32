#!/usr/bin/env python3
"""Make a printable stand-in for the control board, to try the real parts in before ordering.

Plain Python 3, no KiCad needed. Needs OpenSCAD on the path (or set OPENSCAD):
  python3 tools/make_mockup.py

Reads boomlet32-control.kicad_pcb and writes, in ../enclosure/print/test/:
  control-board-mockup.scad   the model
  control-board-mockup.stl    the print

The print is a 1.6 mm plate with the board's outline and every drilled hole. Holes are made
HOLE_EXTRA wider than drilled, because small printed holes come out tight. The front face (the
side the screen, knob and buttons are on) is up, and carries three shallow grooves:
  - the outline of the screen module's own board, which the real module's edges should sit on
  - the case's screen opening, which the lit area should sit centred in
  - the word FRONT
Print it flat, front face up, 0.2 mm layers, no supports.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boomlet32-control.kicad_pcb"
OUT_DIR = ROOT.parent / "enclosure" / "print" / "test"

THICKNESS = 1.6     # the real board's thickness
HOLE_EXTRA = 0.3    # added to every hole's diameter
GROOVE_W = 0.5
GROOVE_D = 0.4


def parse(text):
    """KiCad's bracketed file format as nested lists of strings."""
    stack, cur = [], []
    for tok in re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', text):
        if tok == "(":
            stack.append(cur); cur = []
        elif tok == ")":
            done = cur; cur = stack.pop(); cur.append(done)
        else:
            cur.append(tok.strip('"'))
    return cur[0]


def find(node, name):
    return [n for n in node if isinstance(n, list) and n and n[0] == name]


def nums(node):
    return [float(v) for v in node[1:] if re.fullmatch(r"-?[0-9.]+", v)]


tree = parse(BOARD.read_text())

by_layer: dict[str, list] = {}
for r in find(tree, "gr_rect"):
    (a, b), (c, d) = nums(find(r, "start")[0]), nums(find(r, "end")[0])
    by_layer.setdefault(find(r, "layer")[0][1], []).append((min(a, c), min(b, d), max(a, c), max(b, d)))
x1, y1, x2, y2 = by_layer["Edge.Cuts"][0]
W, H = round(x2 - x1, 3), round(y2 - y1, 3)

holes = []   # (ref, x, y, drill x, drill y, angle)
for fp in find(tree, "footprint"):
    fx, fy, *frot = nums(find(fp, "at")[0])
    rot = math.radians(frot[0] if frot else 0.0)
    ref = next((p[2] for p in find(fp, "property") if p[1] == "Reference"), "?")
    for pad in find(fp, "pad"):
        drill = find(pad, "drill")
        if not drill:
            continue
        d = nums(drill[0])
        if not d:
            continue
        dx, dy = (d[0], d[1]) if "oval" in drill[0] else (d[0], d[0])
        px, py, *prot = nums(find(pad, "at")[0])
        # A pad's place is relative to its part and turns with it; its angle in the file is absolute.
        holes.append((ref, fx + px * math.cos(rot) + py * math.sin(rot) - x1,
                      fy - px * math.sin(rot) + py * math.cos(rot) - y1, dx, dy, prot[0] if prot else 0.0))
holes.sort(key=lambda h: (h[0], h[1], h[2]))

grooves = [(a - x1, b - y1, c - x1, d - y1) for layer in ("Dwgs.User", "Cmts.User") for a, b, c, d in by_layer.get(layer, [])]

# KiCad's y runs down the board; the model's y runs up, so the plate is seen from the front.
lines = [f"// Made by tools/make_mockup.py from {BOARD.name}. Do not edit: run the script again.",
         "$fn = 32;",
         f"W = {W}; H = {H}; T = {THICKNESS}; EXTRA = {HOLE_EXTRA}; GW = {GROOVE_W}; GD = {GROOVE_D};",
         "module hole(x, y, dx, dy, a) { translate([x, H - y, -1]) rotate([0, 0, -a]) hull() {",
         "  o = max(dx - dy, 0) / 2; p = max(dy - dx, 0) / 2; d = min(dx, dy) + EXTRA;",
         "  translate([-o, -p, 0]) cylinder(d = d, h = T + 2); translate([o, p, 0]) cylinder(d = d, h = T + 2); } }",
         "module frame(a, b, c, d) { translate([0, 0, T - GD]) linear_extrude(GD + 1) difference() {",
         "  translate([a - GW / 2, H - d - GW / 2]) square([c - a + GW, d - b + GW]);",
         "  translate([a + GW / 2, H - d + GW / 2]) square([c - a - GW, d - b - GW]); } }",
         "difference() {",
         "  cube([W, H, T]);"]
for ref, x, y, dx, dy, a in holes:
    lines.append(f"  hole({x:.3f}, {y:.3f}, {dx:.3f}, {dy:.3f}, {a:.1f});  // {ref}")
for a, b, c, d in grooves:
    lines.append(f"  frame({a:.3f}, {b:.3f}, {c:.3f}, {d:.3f});")
lines += ["  translate([W / 2, 8, T - GD]) linear_extrude(GD + 1) text(\"FRONT\", size = 5, halign = \"center\");",
          "}"]

OUT_DIR.mkdir(parents=True, exist_ok=True)
scad = OUT_DIR / "control-board-mockup.scad"
scad.write_text("\n".join(lines) + "\n")
print(f"{W} x {H} mm, {len(holes)} holes, {len(grooves)} grooves")
for ref in sorted({h[0] for h in holes}):
    hs = [h for h in holes if h[0] == ref]
    print(f"  {ref:5} {len(hs):2} holes, drilled {sorted({round(max(h[3], h[4]), 2) for h in hs})} mm")
openscad = os.environ.get("OPENSCAD") or shutil.which("openscad")
if not openscad:
    raise SystemExit("OpenSCAD not found: open the .scad file in OpenSCAD and export an STL by hand")
subprocess.run([openscad, "-o", str(scad.with_suffix(".stl")), str(scad)], check=True)
print(f"wrote {scad.with_suffix('.stl')}")
