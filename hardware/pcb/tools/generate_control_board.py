#!/usr/bin/env python3
"""Place the boomlet32 control board (2-layer, 84 x 94 mm, all through-hole) from circuit.py.

Run with KiCad's bundled interpreter:
  python3 tools/generate_control_board.py

The board stands upright behind the front of the case.

  F.Cu  faces the front. The knob, the four buttons and the screen are here.
  B.Cu  faces into the case. The ribbon header and the three capacitors are here.

Coordinates are KiCad's, looking at F.Cu from the front of the player: x to the right, y down.
Case position: case x = x - 42, case height z = 100 - y.

The screen's position was checked on 23 December 2026 with a real module on a 3D-printed copy of this
board (make_mockup.py).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pcbnew
from pcbnew import FromMM, VECTOR2I_MM

sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuit  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "boomlet32-control.kicad_pcb"
FP_DIR = Path(os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"))

BOARD_W, BOARD_H = 84.0, 94.0

# --- from the case front ---------------------------------------------------------------------
KNOB = (42.0, 70.0)                     # case x 0, height 30
BUTTONS = {"SW1": (11.0, 60.0),         # previous: top left
           "SW2": (73.0, 60.0),         # next: top right
           "SW3": (11.0, 81.0),         # play/pause: bottom left
           "SW4": (73.0, 81.0)}         # stop: bottom right
SCREEN_WINDOW = (13.0, 5.5, 71.0, 36.5)  # the opening in the case: 58 x 31 mm

# --- from the screen module, M242-12864-4-V2.0 -------------------------------------------------
# Measured: board 70.20 x 48.19 mm, SDA pin 31.45 mm from the side edge, pins 1.95 mm from the top
# edge (to about 0.5 mm). The lit area is centred in the case's screen opening.
SCREEN_MODULE = (6.90, 0.1, 77.10, 48.29)   # the module's board outline
# Centre x, y and rotation of the five pads. The module's four pins (GND VDD SCL SDA, left to
# right from the front) use pads 1 to 4, centred on x 42; pad 5, on the right, is the spare reset pad.
SCREEN_HEADER = (43.27, 2.5, 90)
SCREEN_HOLES: tuple = ()                # centres of the module's mounting holes, if it is to be screwed down

FOOTPRINTS = {
    "IDC-Header_2x07_P2.54mm_Vertical": ("Connector_IDC", "IDC-Header_2x07_P2.54mm_Vertical"),
    "PinHeader_1x05_P2.54mm": ("Connector_PinSocket_2.54mm", "PinSocket_1x05_P2.54mm_Vertical"),
    "C_Disc_P2.5mm": ("Capacitor_THT", "C_Disc_D3.0mm_W1.6mm_P2.50mm"),
    "CP_Radial_D5.0mm_P2.0mm": ("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm"),
    "RotaryEncoder_Alps_EC11E-Switch_Vertical": ("Rotary_Encoder", "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm"),
    "SW_PUSH-12mm": ("Button_Switch_THT", "SW_PUSH-12mm"),
    "TestPoint_Pad_D1.5mm": ("TestPoint", "TestPoint_Pad_D1.5mm"),
}

board = pcbnew.BOARD()
NETS: dict[str, pcbnew.NETINFO_ITEM] = {}
PLACED: list[dict] = []
PARTS = {p["ref"]: p for p in circuit.CONTROL.parts}
DONE: set[str] = set()


def net(name):
    if name not in NETS:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        NETS[name] = n
    return NETS[name]


def courtyard(fp):
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        c = fp.GetCourtyard(layer)
        if c.OutlineCount():
            return c.BBox()
    return fp.GetBoundingBox(False)


def put(ref, x, y, rot=0, back=False):
    """Place a part so the centre of its courtyard lands on (x, y)."""
    part = PARTS[ref]
    lib, name = FOOTPRINTS[part["footprint"]]
    fp = pcbnew.FootprintLoad(str(FP_DIR / f"{lib}.pretty"), name)
    if fp is None:
        raise FileNotFoundError(f"{lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(part["value"])
    board.Add(fp)
    if back:
        fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.SetPosition(VECTOR2I_MM(x, y))
    fp.SetOrientationDegrees(rot)
    c = courtyard(fp).GetCenter()
    fp.Move(pcbnew.VECTOR2I(int(FromMM(x) - c.x), int(FromMM(y) - c.y)))
    fp.Value().SetVisible(False)
    unknown = {pad.GetNumber() for pad in fp.Pads()} - set(part["nets"]) - {""}
    if unknown and ref != "J2":
        raise SystemExit(f"{ref}: footprint pads {sorted(unknown)} have no net in circuit.py")
    for pad in fp.Pads():
        n = part["nets"].get(pad.GetNumber())
        if n:
            pad.SetNet(net(n))
    pos = fp.GetPosition()
    PLACED.append({"ref": ref, "footprint": name, "value": part["value"], "x": pos.x / 1e6, "y": pos.y / 1e6,
                   "rot": rot, "side": "bottom" if back else "top", "assembly": part["assembly"]})
    DONE.add(ref)
    return fp


def text(s, x, y, size_mm=1.0, back=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(VECTOR2I_MM(x, y))
    t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
    t.SetTextSize(VECTOR2I_MM(size_mm, size_mm))
    t.SetTextThickness(FromMM(max(0.15, size_mm * 0.15)))
    if back:
        t.SetMirrored(True)
    board.Add(t)


def rect(x1, y1, x2, y2, layer, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(VECTOR2I_MM(x1, y1))
    s.SetEnd(VECTOR2I_MM(x2, y2))
    s.SetLayer(layer)
    s.SetWidth(FromMM(width))
    board.Add(s)


def hole(ref, x, y):
    fp = pcbnew.FootprintLoad(str(FP_DIR / "MountingHole.pretty"), "MountingHole_3.2mm_M3")
    fp.SetReference(ref)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)
    fp.SetPosition(VECTOR2I_MM(x, y))


# Design rules: plain 2-layer, wide tracks (there is plenty of room).
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.m_MinClearance = FromMM(0.2)
ds.m_CopperEdgeClearance = FromMM(0.3)
ds.m_MinThroughDrill = FromMM(0.3)
ds.m_ViasMinSize = FromMM(0.6)
ds.m_TrackMinWidth = FromMM(0.2)
dc = ds.m_NetSettings.GetDefaultNetclass()
dc.SetClearance(FromMM(0.25))
dc.SetTrackWidth(FromMM(0.4))
dc.SetViaDiameter(FromMM(0.8))
dc.SetViaDrill(FromMM(0.4))

rect(0, 0, BOARD_W, BOARD_H, pcbnew.Edge_Cuts, 0.1)
# Six M3 screws into posts on the inside of the case front: beside the screen at the top, beside
# it again just above the upper buttons, and two at the bottom. Case positions x +/-39 at heights
# 96 and 54, and x +/-15 at height 10.5.
for i, (x, y) in enumerate(((3.0, 4.0), (81.0, 4.0), (3.0, 46.0), (81.0, 46.0), (27.0, 89.5), (57.0, 89.5)), 1):
    hole(f"H{i}", x, y)
for i, (x, y) in enumerate(SCREEN_HOLES, 7):
    hole(f"H{i}", x, y)

put("ENC1", *KNOB)
for ref, (x, y) in BUTTONS.items():
    put(ref, x, y)
put("J2", SCREEN_HEADER[0], SCREEN_HEADER[1], SCREEN_HEADER[2])

# Back of the board: ribbon header between the screen and the knob, capacitors beside it. All
# are below the screen module, so no soldered lead ends sit under it or its flex cable.
put("J1", 42.0, 55.0, 90, back=True)
put("C1", 62.0, 51.5, back=True)
put("C2", 62.0, 57.0, back=True)
put("C3", 22.0, 52.0, back=True)
put("TP1", 22.0, 57.0, back=True)

missing = [r for r in PARTS if r not in DONE]
if missing:
    raise SystemExit(f"not placed: {missing}")

rect(*SCREEN_WINDOW, pcbnew.Dwgs_User)   # the case's screen opening, for reference only
rect(*SCREEN_MODULE, pcbnew.Cmts_User)   # the screen module's board, for reference only
text("boomlet32 control", 42.0, 91.5, back=True)
for i, label in enumerate(("GND", "3V3", "SCL", "SDA", "RST")):
    text(label, SCREEN_HEADER[0] + 2.54 * (i - 2), 5.0, size_mm=0.8)
text("4-pin screen: leave RST empty", 42.0, 7.0, size_mm=1.0)
for ref, label in (("SW1", "PREVIOUS"), ("SW2", "NEXT"), ("SW3", "PLAY/PAUSE"), ("SW4", "STOP")):
    text(label, BUTTONS[ref][0], BUTTONS[ref][1] + 7.4, size_mm=1.0)
    text(label, BUTTONS[ref][0], BUTTONS[ref][1] + 7.4, size_mm=1.0, back=True)
text("VOLUME / MENU", 42.0, 79.0, size_mm=1.0)
text("SCREEN", 42.0, 5.6, size_mm=1.0, back=True)
text("MAIN BOARD", 42.0, 48.8, size_mm=1.0, back=True)
text("RED STRIPE", 51.0, 62.9, size_mm=1.0, back=True)

for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    z.SetZoneName({pcbnew.F_Cu: "GND_F", pcbnew.B_Cu: "GND_B"}[layer])
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.5, 0.5), (BOARD_W - 0.5, 0.5), (BOARD_W - 0.5, BOARD_H - 0.5), (0.5, BOARD_H - 0.5)):
        ol.Append(FromMM(x), FromMM(y))
    z.SetLocalClearance(FromMM(0.3))
    z.SetMinThickness(FromMM(0.25))
    z.SetThermalReliefGap(FromMM(0.3))
    z.SetThermalReliefSpokeWidth(FromMM(0.5))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)

board.SetFileName(str(OUT))
pcbnew.SaveBoard(str(OUT), board)
(ROOT / "tools" / "placement-control.json").write_text(json.dumps(PLACED, indent=2) + "\n")
print(f"wrote {OUT.name}: {len(PLACED)} parts, {len(NETS)} nets")
