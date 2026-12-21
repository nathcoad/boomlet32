#!/usr/bin/env python3
"""Place the boomlet32 main board (2-layer, 88 x 67 mm) from the circuit in circuit.py.

Run with KiCad's bundled interpreter:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/generate_main_board.py

The board stands upright just inside the back panel of the case.

  F.Cu  faces the back panel (7.4 mm away). All machine-assembled parts are here, plus the upright
        USB-C socket (10 mm tall, ends just inside the panel's outer face) and power switch.
  B.Cu  faces into the case. The tall hand-soldered connectors are here: ribbon header, screw
        terminals and pin headers. They must sit above the battery cradle, so above y = 44.

Coordinates are KiCad's, looking at F.Cu from behind the player: x to the right, y down.
Case position: case height z = 73 - y, and case x = 44 - x (the view is from behind).

This script places parts and assigns nets; tools/autoroute.py routes the result. Small parts are
packed into a rectangle per function block, so positions inside a block are automatic.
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
OUT = ROOT / "boomlet32-main.kicad_pcb"
FP_DIR = Path(os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"))

BOARD_W, BOARD_H = 88.0, 67.0
U1_Y = 12.75
GAP = 0.3  # between courtyards when packing

OWN = "boomlet32"  # this project's own library, written by tools/make_footprints.py

# circuit.py footprint name -> (KiCad library, footprint)
FOOTPRINTS = {
    "R_0402": ("Resistor_SMD", "R_0402_1005Metric"),
    "R_0603": ("Resistor_SMD", "R_0603_1608Metric"),
    "C_0402": ("Capacitor_SMD", "C_0402_1005Metric"),
    "C_0805": ("Capacitor_SMD", "C_0805_2012Metric"),
    "L_0805": ("Inductor_SMD", "L_0805_2012Metric"),
    "SOT-23": ("Package_TO_SOT_SMD", "SOT-23"),
    "SOT-23-5": ("Package_TO_SOT_SMD", "SOT-23-5"),
    "SOT-23-6": ("Package_TO_SOT_SMD", "SOT-23-6"),
    "SOT-563": ("Package_TO_SOT_SMD", "SOT-563"),
    "ESP32-S3-WROOM-1": ("RF_Module", "ESP32-S3-WROOM-1"),
    "SW_Push_TS-1187A": ("Button_Switch_SMD", "SW_Push_1P1T_XKB_TS-1187A"),
    "IDC-Header_2x07_P2.54mm_Vertical": ("Connector_IDC", "IDC-Header_2x07_P2.54mm_Vertical"),
    "microSD_Hirose_DM3AT": ("Connector_Card", "microSD_HC_Hirose_DM3AT-SF-PEJM5"),
    "USB_C_Receptacle_Shouhan_16PLC-H10.0_Vertical": (OWN, "USB_C_Receptacle_Shouhan_16PLC-H10.0_Vertical"),
    "LED_0603": ("LED_SMD", "LED_0603_1608Metric"),
    "LED_0805": ("LED_SMD", "LED_0805_2012Metric"),
    "SW_Slide_SPDT_Shouhan_12D07_Vertical": (OWN, "SW_Slide_SPDT_Shouhan_12D07_Vertical"),
    "TerminalBlock_1x02_P2.54mm": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MPT-0,5-2-2.54_1x02_P2.54mm_Horizontal"),
    "Fuse_1812": ("Fuse", "Fuse_1812_4532Metric"),
    "TQFN-16-1EP_3x3mm": ("Package_DFN_QFN", "TQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm"),
    "SOIC-8-1EP": ("Package_SO", "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm"),
    "D_SMA": ("Diode_SMD", "D_SMA"),
    "DFN-8-1EP_2x2mm": ("Package_DFN_QFN", "DFN-8-1EP_2x2mm_P0.5mm_EP0.8x1.6mm"),
    "L_Sunltech_SLO0420T": (OWN, "L_Sunltech_SLO0420T"),
    "PinHeader_1x04_P2.54mm": ("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical"),
    "PinHeader_1x02_P2.54mm": ("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical"),
    "PinHeader_1x06_P2.54mm": ("Connector_PinHeader_2.54mm", "PinHeader_1x06_P2.54mm_Vertical"),
    "TestPoint_Pad_D1.5mm": ("TestPoint", "TestPoint_Pad_D1.5mm"),
}

board = pcbnew.BOARD()
NETS: dict[str, pcbnew.NETINFO_ITEM] = {}
PLACED: list[dict] = []
PARTS = {p["ref"]: p for p in circuit.MAIN.parts}
DONE: set[str] = set()


def net(name: str) -> pcbnew.NETINFO_ITEM:
    if name not in NETS:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        NETS[name] = n
    return NETS[name]


def load(part):
    lib, name = FOOTPRINTS[part["footprint"]]
    folder = ROOT / "boomlet32.pretty" if lib == OWN else FP_DIR / f"{lib}.pretty"
    fp = pcbnew.FootprintLoad(str(folder), name)
    if fp is None:
        raise FileNotFoundError(f"{lib}:{name}")
    return fp, name


def courtyard(fp):
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        c = fp.GetCourtyard(layer)
        if c.OutlineCount():
            return c.BBox()
    return fp.GetBoundingBox(False)


def put(ref, x, y, rot=0, back=False, by_origin=False):
    """Place a part so the centre of its courtyard (or its own origin) lands on (x, y)."""
    if ref in DONE:
        raise ValueError(f"{ref} placed twice")
    part = PARTS[ref]
    fp, name = load(part)
    fp.SetReference(ref)
    fp.SetValue(part["value"])
    board.Add(fp)
    if back:
        fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.SetPosition(VECTOR2I_MM(x, y))
    fp.SetOrientationDegrees(rot)
    if not by_origin:
        c = courtyard(fp).GetCenter()
        fp.Move(pcbnew.VECTOR2I(int(FromMM(x) - c.x), int(FromMM(y) - c.y)))
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    for pad in fp.Pads():
        n = part["nets"].get(pad.GetNumber())
        if n:
            pad.SetNet(net(n))
    pos = fp.GetPosition()
    PLACED.append({"ref": ref, "footprint": name, "value": part["value"], "x": pos.x / 1e6, "y": pos.y / 1e6,
                   "rot": rot, "side": "bottom" if back else "top", "lcsc": part["lcsc"],
                   "assembly": part["assembly"], "dnp": False})
    DONE.add(ref)
    return fp


_SIZE: dict[str, tuple[float, float]] = {}


def size(ref):
    key = PARTS[ref]["footprint"]
    if key not in _SIZE:
        fp, _ = load(PARTS[ref])
        bb = courtyard(fp)
        _SIZE[key] = (bb.GetWidth() / 1e6, bb.GetHeight() / 1e6)
    return _SIZE[key]


def pack(name, refs, x0, y0, x1, y1, rot=0):
    """Fill a rectangle with parts, left to right then top to bottom."""
    x, y, row_h = x0, y0, 0.0
    for ref in refs:
        w, h = size(ref)
        if rot in (90, 270):
            w, h = h, w
        if x + w > x1 + 1e-6:
            x, y, row_h = x0, y + row_h + GAP, 0.0
        if y + h > y1 + 1e-6:
            raise SystemExit(f"block '{name}' does not fit in {x0},{y0} to {x1},{y1}: stopped at {ref}")
        put(ref, x + w / 2, y + h / 2, rot)
        x += w + GAP
        row_h = max(row_h, h)


def group(prefix):
    """Parts of the function block whose name starts with prefix, in circuit order, not yet placed."""
    return [p["ref"] for p in circuit.MAIN.parts if p["group"].startswith(prefix) and p["ref"] not in DONE]


def text(s, x, y, rot=0, size_mm=1.0, back=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(VECTOR2I_MM(x, y))
    t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
    t.SetTextSize(VECTOR2I_MM(size_mm, size_mm))
    t.SetTextThickness(FromMM(max(0.15, size_mm * 0.15)))
    t.SetTextAngleDegrees(rot)
    if back:
        t.SetMirrored(True)
    board.Add(t)


def track(net_name, points, width=0.3, layer=pcbnew.F_Cu):
    """A hand-drawn, locked track. The autorouter keeps locked tracks and routes on from them."""
    for a, b in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(VECTOR2I_MM(*a))
        t.SetEnd(VECTOR2I_MM(*b))
        t.SetWidth(FromMM(width))
        t.SetLayer(layer)
        t.SetNet(net(net_name))
        t.SetLocked(True)
        board.Add(t)


def via(net_name, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetPosition(VECTOR2I_MM(x, y))
    v.SetWidth(FromMM(0.6))
    v.SetDrill(FromMM(0.3))
    v.SetNet(net(net_name))
    v.SetLocked(True)
    board.Add(v)


def pad_xy(ref, pad_number):
    for fp in board.GetFootprints():
        if fp.GetReference() == ref:
            for pad in fp.Pads():
                if pad.GetNumber() == pad_number:
                    return pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
    raise KeyError(f"{ref} pad {pad_number}")


def solid_ground(ref, pad_number):
    """Join a ground pad to the pour without thermal spokes (the spokes do not fit here)."""
    for fp in board.GetFootprints():
        if fp.GetReference() == ref:
            for pad in fp.Pads():
                if pad.GetNumber() == pad_number:
                    pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


def rect(x1, y1, x2, y2, layer, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(VECTOR2I_MM(x1, y1))
    s.SetEnd(VECTOR2I_MM(x2, y2))
    s.SetLayer(layer)
    s.SetWidth(FromMM(width))
    board.Add(s)


# ---------------------------------------------------------------------------
# Design rules: 2-layer, JLCPCB standard. 0.15 mm tracks and gaps where needed.
# ---------------------------------------------------------------------------
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.m_MinClearance = FromMM(0.15)
ds.m_CopperEdgeClearance = FromMM(0.3)
ds.m_HoleClearance = FromMM(0.25)
ds.m_HoleToHoleMin = FromMM(0.25)
ds.m_MinThroughDrill = FromMM(0.3)
ds.m_ViasMinSize = FromMM(0.6)
ds.m_ViasMinAnnularWidth = FromMM(0.13)
ds.m_TrackMinWidth = FromMM(0.15)
ns = ds.m_NetSettings
dc = ns.GetDefaultNetclass()
dc.SetClearance(FromMM(0.15))
dc.SetTrackWidth(FromMM(0.2))
dc.SetViaDiameter(FromMM(0.6))
dc.SetViaDrill(FromMM(0.3))
power = pcbnew.NETCLASS("Power")
power.SetClearance(FromMM(0.15))
power.SetTrackWidth(FromMM(0.5))
power.SetViaDiameter(FromMM(0.8))
power.SetViaDrill(FromMM(0.4))
ns.SetNetclass("Power", power)
for n in ("VSYS", "VBAT", "BATN", "PROT_D", "PROT_D2", "C1_RAW", "C1_F", "C2_RAW", "C2_F", "+3V3", "+3V3_SW",
          "VSYS_SW", "GND", "+5V_AMP", "BST_SW", "VBUS"):
    ns.SetNetclassPatternAssignment(n, "Power")

rect(0, 0, BOARD_W, BOARD_H, pcbnew.Edge_Cuts, 0.1)

# Mounting holes (M3). Case height 65 and 32 mm, 3 mm in from each side edge.
HOLES = ((3.0, 8.0), (85.0, 8.0), (3.0, 41.0), (85.0, 41.0))
for i, (x, y) in enumerate(HOLES, 1):
    fp = pcbnew.FootprintLoad(str(FP_DIR / "MountingHole.pretty"), "MountingHole_3.2mm_M3")
    fp.SetReference(f"H{i}")
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)
    fp.SetPosition(VECTOR2I_MM(x, y))

# ---------------------------------------------------------------------------
# Processor: module at the top centre, antenna at the top edge
# ---------------------------------------------------------------------------
# The module's courtyard includes the antenna clearance, so it is placed by its origin.
esp = put("U1", 44.0, U1_Y, by_origin=True)
for pad in esp.Pads():   # the library's 0.2 mm ground-pad holes are below JLCPCB's standard minimum
    if 0 < pad.GetDrillSize().x < FromMM(0.3):
        pad.SetDrillSize(pcbnew.VECTOR2I(FromMM(0.3), FromMM(0.3)))
put("SW2", 58.0, 10.0)   # nothing may sit beside the antenna: x 20 to 68, y 0 to 6
put("SW3", 58.0, 16.5)
pack("processor", group("Processor"), 54.5, 19.8, 63.6, 27.6)

ko = pcbnew.ZONE(board)
ko.SetIsRuleArea(True)
ko.SetLayerSet(pcbnew.LSET.AllCuMask())
ko.SetDoNotAllowTracks(True)
ko.SetDoNotAllowVias(True)
ko.SetDoNotAllowZoneFills(True)
ko.SetDoNotAllowPads(False)
ko.SetDoNotAllowFootprints(False)
ko.SetZoneName("ANTENNA_KEEPOUT")
ol = ko.Outline()
ol.NewOutline()
for x, y in ((33.0, 0.0), (55.0, 0.0), (55.0, 6.6), (33.0, 6.6)):
    ol.Append(FromMM(x), FromMM(y))
board.Add(ko)

# ---------------------------------------------------------------------------
# Amplifiers (top left) with the 5 V boost under them
# ---------------------------------------------------------------------------
put("U7", 10.5, 4.0)
put("U8", 16.5, 4.0)
put("FB1", 9.0, 8.3)
put("FB2", 13.0, 8.3)
put("FB3", 17.0, 8.3)
put("FB4", 21.0, 8.3)
pack("amplifiers", [r for r in group("Amplifiers") if r not in ("J3", "J10")], 7.0, 9.8, 33.5, 16.4)
put("J10", 4.5, 20.0, 90, back=True)   # right speaker: this edge is the player's right-hand side
put("J3", 83.5, 30.0, 90, back=True)   # left speaker

put("L1", 12.0, 21.0)
put("U9", 17.5, 19.6, 180)          # switch pin towards the inductor
# The boost chip's pins are 0.5 mm apart, too fine for the 0.5 mm power tracks, so its power
# pins get short narrow tracks drawn here.
track("BST_SW", [(16.79, 19.6), (15.2, 19.6), (14.0, 20.8)])
track("GND", [(16.79, 19.1), (16.1, 19.1), (16.1, 18.0)])
via("GND", 16.1, 18.0)
pack("boost", group("5 V boost"), 19.5, 17.6, 32.0, 24.6)
# Input: chip pin 3 to the input capacitor, then over the top of the chip to the inductor.
cx, cy = pad_xy("C16", "1")
lx, ly = pad_xy("L1", "1")
track("VSYS", [(18.21, 19.1), (18.9, 19.1), (cx - 0.9, cy), (cx, cy)])
track("VSYS", [(lx, ly - 2.0), (lx, 17.0), (cx, 17.0), (cx, cy)], width=0.5)
# Output: chip pin 6 to the top of the feedback divider.
rx, ry = pad_xy("R39", "1")
track("+5V_AMP", [(16.79, 20.1), (16.1, 20.1), (16.1, 20.9), (rx - 0.8, 20.9), (rx - 0.4, ry), (rx, ry)])
# ...and on the back to the output capacitors, which the input tracks fence off on the front.
# The link runs below the input capacitor so the back stays clear for the supply coming in.
ox, oy = pad_xy("C17", "1")
fx, fy = pad_xy("C19", "1")
via("+5V_AMP", 17.5, 20.9)
via("+5V_AMP", fx, 19.75)
track("+5V_AMP", [(17.5, 20.9), (18.65, 19.75), (fx, 19.75)], width=0.5, layer=pcbnew.B_Cu)
track("+5V_AMP", [(ox, oy), (fx, oy + 0.4), (fx, fy)], width=0.5)

# ---------------------------------------------------------------------------
# microSD (top right). The card goes in from the top edge before the board is fitted.
# ---------------------------------------------------------------------------
# Turned so the card slot faces the top edge, with nothing on the board in the card's path.
put("J9", 72.0, 17.5, 180)
pack("microSD", group("microSD"), 80.6, 11.5, 84.4, 27.0, rot=90)

# Test pads down the right-hand edge
for i, ref in enumerate(("TP1", "TP2", "TP3", "TP4", "TP5")):
    put(ref, 86.3, 14.0 + 3.0 * i)   # moved below if the microSD parts need the room

# ---------------------------------------------------------------------------
# Middle band: ribbon header, power switch, USB-C, fuel gauge, reader and card-switch headers
# ---------------------------------------------------------------------------
put("J1", 20.0, 32.6, 90, back=True)
pack("ribbon", group("Ribbon"), 30.5, 27.0, 33.0, 29.0)
put("SW4", 32.0, 42.0)                 # case x = +12, height 31; the lever slides sideways
put("J2", 56.0, 41.5)                  # case x = -12, height 31.5
# The socket's four power pins are boxed in by their neighbours and the shell slots, so the only
# way out is the 0.5 mm channel between the two pin rows. Join the pairs and bring the supply out
# both ends of that channel, on both layers, for the router to pick up.
for dx in (-2.3, 2.3):
    track("VBUS", [(56.0 + dx, 40.8), (56.0 + dx, 42.2)])
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    track("VBUS", [(51.6, 41.5), (60.4, 41.5)], width=0.18, layer=layer)
via("VBUS", 50.6, 41.5)
via("VBUS", 61.4, 41.5)
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    track("VBUS", [(50.6, 41.5), (51.6, 41.5)], width=0.4, layer=layer)
    track("VBUS", [(60.4, 41.5), (61.4, 41.5)], width=0.4, layer=layer)
pack("fuel gauge", group("Fuel gauge"), 36.0, 28.2, 47.0, 31.5)
pack("usb", group("USB-C"), 62.5, 31.5, 78.5, 37.5)
put("J4", 68.0, 41.5, 90, back=True)
put("J5", 77.0, 41.5, 90, back=True)
put("J7", 11.0, 41.6, 0, back=True)
put("J8", 18.0, 41.6, 0, back=True)

# ---------------------------------------------------------------------------
# Bottom band (behind the battery cradle: machine-assembled parts only)
# ---------------------------------------------------------------------------
pack("battery inputs", group("Battery inputs"), 1.5, 47.5, 30.0, 61.0)
pack("switched rails", group("Switched rails"), 31.5, 48.5, 46.0, 59.0)
# Charge on/off switch: in the clear strip along the bottom edge, beside the spare header whose
# pin 4 carries its control signal. Packed with the rest it landed where that signal could not reach.
put("Q14", 57.0, 64.4, 0)
put("R45", 53.5, 64.9, 0)
pack("protection and charger", group("Protection"), 47.5, 48.5, 86.5, 62.5)
put("J6", 40.0, 64.6, 90, back=True)   # spare pins, not fitted

solid_ground("U9", "4")
solid_ground("SW4", "3")
solid_ground("SW4", "SH")
for n in ("A1", "A12", "B1", "B12", "SH"):
    solid_ground("J2", n)
solid_ground("J5", "2")
solid_ground("J4", "1")
solid_ground("J1", "2")
solid_ground("J1", "6")

missing = [r for r in PARTS if r not in DONE]
if missing:
    raise SystemExit(f"not placed: {missing}")

text("boomlet32 main", 76.0, 65.3, size_mm=1.0)
text("USB", 56.0, 47.6, size_mm=0.9)
text("ON/OFF", 32.0, 46.2, size_mm=0.9)

# GND pours on both layers
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    z.SetZoneName({pcbnew.F_Cu: "GND_F", pcbnew.B_Cu: "GND_B"}[layer])
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.5, 0.5), (BOARD_W - 0.5, 0.5), (BOARD_W - 0.5, BOARD_H - 0.5), (0.5, BOARD_H - 0.5)):
        ol.Append(FromMM(x), FromMM(y))
    z.SetLocalClearance(FromMM(0.25))
    z.SetMinThickness(FromMM(0.2))
    z.SetThermalReliefGap(FromMM(0.25))
    z.SetThermalReliefSpokeWidth(FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)

board.SetFileName(str(OUT))
pcbnew.SaveBoard(str(OUT), board)
(ROOT / "tools" / "placement-main.json").write_text(json.dumps(PLACED, indent=2) + "\n")
print(f"wrote {OUT.name}: {len(PLACED)} parts, {len(NETS)} nets")
