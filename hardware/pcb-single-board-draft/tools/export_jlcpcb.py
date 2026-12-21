#!/usr/bin/env python3
"""Write JLCPCB BOM/CPL files from tools/placement.json (all assembled parts are on the component side)."""
from __future__ import annotations

import csv
import json
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACEMENT = ROOT / "tools" / "placement.json"
OUT = ROOT / "manufacturing"
BOARD = ROOT / "kids-music-player-v2.kicad_pcb"

# JLCPCB's part library does not always share KiCad's zero-rotation direction. These are added to
# KiCad's angle (degrees, anticlockwise), worked out from JLCPCB's placement preview on 2026-12-19.
# First match wins, so the longer names come first.
ROTATION_FIX = (
    ("SOT-23-5", 270), ("SOT-23-6", 270), ("SOT-23", 180),
    ("SOIC-", 270), ("DFN-", 270), ("TQFN-", 270),
)


def rotation_fix(footprint: str) -> int:
    for prefix, add in ROTATION_FIX:
        if footprint.startswith(prefix):
            return add
    return 0


def pad_centres() -> dict:
    """Centre of each footprint's pads. JLCPCB places a part by that point, not by KiCad's footprint
    origin; the two differ for the ESP32 module, the USB-C socket and the slide switch."""
    import pcbnew

    board = pcbnew.LoadBoard(str(BOARD))
    out = {}
    for fp in board.GetFootprints():
        xs, ys = [], []
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            xs += [bb.GetX(), bb.GetRight()]
            ys += [bb.GetY(), bb.GetBottom()]
        if xs:
            out[fp.GetReference()] = ((min(xs) + max(xs)) / 2e6, (min(ys) + max(ys)) / 2e6)
    return out


def main() -> None:
    parts = json.loads(PLACEMENT.read_text())
    smt = [p for p in parts if p["assembly"] == "JLCPCB SMT" and not p["dnp"]]
    groups: "OrderedDict[tuple, list]" = OrderedDict()
    for p in smt:
        groups.setdefault((p["value"], p["footprint"], p["lcsc"]), []).append(p["ref"])
    with (OUT / "jlcpcb-bom-v2.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, footprint, lcsc), refs in groups.items():
            w.writerow([value, ",".join(refs), footprint, lcsc])
    with (OUT / "jlcpcb-cpl-v2.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        centres = pad_centres()
        for p in smt:
            x, y = centres.get(p["ref"], (p["x"], p["y"]))
            rot = (p["rot"] + rotation_fix(p["footprint"])) % 360
            w.writerow([p["ref"], f"{x:.3f}mm", f"{-y:.3f}mm", "Top" if p["side"] == "top" else "Bottom", f"{rot:.0f}"])
    with (OUT / "bom-v2-full.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Footprint", "Side", "LCSC Part #", "Assembly"])
        for p in parts:
            w.writerow([p["ref"], p["value"], p["footprint"], p["side"], p["lcsc"], p["assembly"]])
    print(f"wrote BOM ({len(groups)} lines), CPL ({len(smt)} parts), full BOM ({len(parts)} rows)")


if __name__ == "__main__":
    main()
