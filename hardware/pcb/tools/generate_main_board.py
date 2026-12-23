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

This script places parts, assigns nets and draws every track that carries real current; then
tools/autoroute.py routes the signals. Parts that must sit beside a particular pin (all the power
parts and their capacitors) are placed by hand. Only the rest is packed into rectangles.

Current path: cells -> fuses -> Q1/Q2 -> VBAT bar -> Q7 -> VSYS, up the left edge -> boost -> amplifiers.
USB comes in through D1 and joins VSYS along the bar at the bottom.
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
import ground  # noqa: E402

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
    "TerminalBlock_1x02_P2.54mm": (OWN, "TerminalBlock_Kefa_KF128-2.54-2P"),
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


def via(net_name, x, y, size=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetPosition(VECTOR2I_MM(x, y))
    v.SetWidth(FromMM(size))
    v.SetDrill(FromMM(drill))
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
# VBUS, VBAT and BATN are not here: their high-current tracks are all drawn by hand below, and what is
# left for the router (sensing, gates, charge lights) carries a few milliamps.
for n in ("VSYS", "PROT_D", "PROT_D2", "C1_RAW", "C1_F", "C2_RAW", "C2_F", "+3V3", "+3V3_SW",
          "VSYS_SW", "GND", "+5V_AMP", "BST_SW"):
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


def at(ref, x, y, rot=0):
    """Place by the part's own origin: for parts whose pads must land in an exact place."""
    return put(ref, x, y, rot, by_origin=True)


# 3.3 V regulator beside the module's supply pin (pin 2, at 35.25, 8.76), capacitors in between.
at("U5", 26.9, 8.2)
at("C10", 23.77, 8.2, 270)
at("C11", 30.05, 8.2, 270)
at("C2", 31.6, 7.73, 270)
at("C1", 33.13, 8.2, 270)
at("C3", 33.0, 10.9, 180)            # reset delay, at the module's EN pin
track("+3V3", [(28.04, 7.25), (33.1, 7.25)], 0.8)
track("+3V3", [(33.1, 7.45), (34.2, 8.55), (35.25, 8.76)], 0.5)
track("VSYS", [(23.77, 7.25), (25.76, 7.25)], 0.8)

# Reset and card-switch pull-ups beside the supply; the USB divider beside the USB socket; the button and
# knob pull-ups in a row under the ribbon header, joined by one supply track.
at("R1", 31.8, 15.3)
at("R9", 29.5, 16.6)
at("R10", 64.6, 44.3)
at("R11", 66.8, 44.3)
track("USB_SENSE", [(65.1, 44.3), (66.3, 44.3)], 0.2)
track("VBUS", [(61.4, 44.3), (64.1, 44.3)], 0.25)
for ref, x in (("R8", 32.4), ("R7", 33.8), ("R6", 35.1), ("R5", 36.4), ("R4", 37.7), ("R3", 39.0), ("R2", 40.3)):
    at(ref, x, 38.45, 90)
track("+3V3", [(32.4, 38.96), (40.3, 38.96)], 0.5)
x, y = pad_xy("R9", "1")
track("+3V3", [(x, y), (29.2, 17.6), (29.2, 36.7), (31.46, 38.96), (32.4, 38.96)], 0.5)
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
# Amplifiers (top left)
# ---------------------------------------------------------------------------
# Both speaker terminals have their wire openings towards the middle of the case: the chamber walls are
# only 2.5 mm from the board's side edges.
put("J10", 4.5, 20.0, 270, back=True)   # right speaker: this edge is the player's right-hand side
put("J3", 83.5, 30.0, 90, back=True)   # left speaker

# Left amplifier: outputs to the right, supply pins at the bottom.
at("U7", 11.5, 3.2)
at("C20", 11.8, 5.9, 180)
at("C21", 11.5, 7.4, 180)
at("R42", 8.4, 4.9, 90)
at("FB2", 15.8, 2.3)
at("FB1", 15.8, 4.4)
at("C22", 16.4, 6.5, 180)
at("C23", 21.75, 12.0, 270)
track("+5V_AMP", [(11.75, 4.64), (11.75, 5.1), (12.28, 5.5)], 0.25)
track("+5V_AMP", [(12.25, 4.64), (12.28, 5.9)], 0.25)
track("+5V_AMP", [(12.45, 5.9), (12.45, 9.1)], 0.8)
track("AMPL_OUTN", [(12.94, 3.45), (13.5, 3.45), (14.1, 2.7), (14.74, 2.3)], 0.25)
track("AMPL_OUTP", [(12.94, 3.95), (13.9, 3.95), (14.74, 4.4)], 0.25)
track("GND", [(12.94, 2.95), (11.5, 2.95)], 0.25)
# Speaker wires: 1 mm wide, down beside the boost converter, then across the back below the module.
# They stay left of x = 20 until they are below the antenna's keep-out.
track("SPKL_N", [(16.86, 2.3), (18.3, 2.3), (19.3, 3.3), (19.3, 6.7), (20.7, 8.6), (20.7, 26.2)], 1.0)
track("SPKL_P", [(16.86, 4.4), (17.6, 4.4), (18.0, 4.8), (18.0, 7.0), (19.4, 9.0), (19.4, 27.6)], 1.0)
track("SPKL_N", [(20.7, 11.52), (21.75, 11.52)], 0.5)
track("SPKL_P", [(16.88, 6.5), (18.0, 6.0)], 0.5)
for y in (24.2, 25.2, 26.2):
    via("SPKL_N", 20.7, y, 0.8, 0.4)
for y in (25.6, 26.6, 27.6):
    via("SPKL_P", 19.4, y, 0.8, 0.4)
track("SPKL_N", [(20.7, 24.2), (20.7, 26.2), (81.0, 26.2), (83.5, 28.73)], 1.0, pcbnew.B_Cu)
track("SPKL_P", [(19.4, 25.6), (19.4, 27.6), (78.4, 27.6), (79.4, 28.6), (79.4, 32.2), (80.6, 33.4), (82.6, 33.4), (83.5, 32.5),
                 (83.5, 31.27)], 1.0, pcbnew.B_Cu)

# Right amplifier: turned round, so its outputs face its own terminal and its supply pins face up.
at("U8", 13.0, 15.0, 180)
at("C24", 12.9, 12.3)
at("C25", 13.1, 10.75)
at("R43", 15.9, 13.25, 270)
at("R41", 15.9, 11.2, 90)
at("FB3", 8.6, 13.7, 180)
at("FB4", 8.6, 15.9, 180)
at("C26", 7.5, 11.8, 90)
at("C27", 7.5, 17.85, 270)
track("+5V_AMP", [(12.15, 9.1), (12.15, 12.3)], 0.8)
track("+5V_AMP", [(12.25, 12.3), (12.25, 13.56)], 0.25)
track("+5V_AMP", [(12.42, 12.3), (12.75, 12.9), (12.75, 13.56)], 0.25)
track("AMPR_OUTP", [(11.56, 14.25), (10.6, 14.25), (9.66, 13.7)], 0.25)
track("AMPR_OUTN", [(11.56, 14.75), (10.8, 14.75), (9.66, 15.9)], 0.25)
track("GND", [(11.56, 15.25), (13.0, 15.25)], 0.25)
track("SPKR_N", [(7.54, 15.9), (6.4, 15.9), (4.5, 17.8), (4.5, 18.73)], 1.0)
track("SPKR_N", [(7.54, 15.9), (7.5, 17.37)], 0.5)
track("SPKR_P", [(7.5, 12.28), (7.54, 13.7)], 0.5)
track("SPKR_P", [(7.54, 13.7), (5.2, 13.7)], 1.0)
via("SPKR_P", 6.2, 13.7, 0.8, 0.4)
via("SPKR_P", 5.2, 13.7, 0.8, 0.4)
track("SPKR_P", [(5.2, 13.7), (6.2, 13.7), (7.0, 14.5), (7.0, 19.6), (5.33, 21.27), (4.5, 21.27)], 1.0, pcbnew.B_Cu)

# ---------------------------------------------------------------------------
# 5 V boost, laid out like the example in the TPS61023 datasheet (figure 10-1): output capacitors
# straight across the output and ground pins, switch track under the chip to the inductor.
# ---------------------------------------------------------------------------
at("U9", 11.5, 21.0)
at("L1", 10.6, 25.35)
at("C16", 8.4, 21.8, 180)
at("C17", 14.3, 21.2, 270)
at("C18", 16.3, 21.2, 270)
at("R40", 9.9, 18.5, 90)
at("R39", 11.0, 18.5, 270)
at("C19", 12.1, 18.5, 270)
track("BST_SW", [(12.21, 21.0), (11.5, 21.0), (11.5, 22.3), (12.1, 22.9), (12.1, 24.0)], 0.3)
track("VSYS", [(10.79, 21.5), (10.2, 21.5), (9.35, 21.8)], 0.35)
track("VSYS", [(9.35, 21.8), (9.1, 23.0), (9.1, 25.1)], 1.0)
track("+5V_AMP", [(12.21, 20.5), (13.4, 20.4)], 0.35)
track("+5V_AMP", [(13.4, 20.3), (17.5, 20.3), (17.5, 9.1), (12.15, 9.1)], 1.2)
track("+5V_AMP", [(12.1, 18.02), (11.0, 17.99)], 0.3)
track("+5V_AMP", [(12.1, 18.02), (13.0, 18.9), (13.7, 20.1)], 0.3)
track("GND", [(12.21, 21.5), (13.4, 21.9), (14.3, 22.15), (16.3, 22.15)], 0.35)
for x in (14.0, 14.8, 15.6, 16.4, 17.2):
    via("GND", x, 23.5)
track("GND", [(14.3, 22.15), (14.3, 23.3)], 1.0)
track("GND", [(16.3, 22.15), (16.3, 23.3)], 1.0)
track("GND", [(14.0, 23.5), (17.2, 23.5)], 0.6)
for y in (21.9, 22.7):
    via("GND", 6.5, y)
    track("GND", [(6.5, y), (7.45, 21.8)], 0.5)
track("BST_FB", [(10.79, 20.5), (10.79, 19.6), (11.0, 19.01)], 0.2)
track("BST_FB", [(9.9, 19.01), (12.1, 18.98)], 0.2)
track("AMP_EN", [(10.79, 21.0), (10.2, 21.0), (9.9, 20.7), (9.9, 20.4)], 0.2)
via("AMP_EN", 9.9, 20.4)

# ---------------------------------------------------------------------------
# microSD (top right). The card goes in from the top edge before the board is fitted.
# ---------------------------------------------------------------------------
# Turned so the card slot faces the top edge, with nothing on the board in the card's path.
put("J9", 72.0, 17.5, 180)
at("C28", 73.6, 28.6)
at("C4", 70.6, 28.4, 180)
# Ground for the socket's shell, past the card's signal lines.
track("GND", [(67.7, 25.3), (67.7, 21.5)], 0.4)
via("GND", 67.7, 21.5)
track("+3V3_SW", [(72.56, 25.25), (72.56, 28.6)], 0.5)
track("+3V3_SW", [(71.08, 28.4), (72.65, 28.6)], 0.5)
pack("microSD", group("microSD"), 80.6, 11.5, 84.4, 27.0, rot=90)

# Test pads, each on or beside the copper it measures
for ref, x, y in (("TP1", 25.0, 56.25), ("TP2", 25.0, 59.3), ("TP3", 46.4, 62.2), ("TP4", 17.5, 15.5), ("TP5", 28.0, 62.8)):
    put(ref, x, y)

# ---------------------------------------------------------------------------
# Middle band: ribbon header, power switch, USB-C, fuel gauge, reader and card-switch headers
# ---------------------------------------------------------------------------
# Clear of the battery terminals (J7, J8), whose wires come in from above.
put("J1", 40.0, 35.0, 90, back=True)
pack("ribbon", group("Ribbon"), 50.0, 32.0, 52.6, 34.0)
put("SW4", 32.0, 42.0)                 # case x = +12, height 31; the lever slides sideways
at("R20", 25.2, 38.3)
at("R21", 25.2, 40.0)
put("J2", 56.0, 41.5)                  # case x = -12, height 31.5
# The socket's four power pins are boxed in by their neighbours and the shell slots, so the only
# way out is the 0.5 mm channel between the two pin rows. Join the pairs and bring the supply out
# both ends of that channel, on both layers.
for dx in (-2.3, 2.3):
    track("VBUS", [(56.0 + dx, 40.8), (56.0 + dx, 42.2)])
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    track("VBUS", [(51.6, 41.5), (60.4, 41.5)], width=0.18, layer=layer)
via("VBUS", 50.6, 41.5)
via("VBUS", 61.4, 41.5)
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    track("VBUS", [(50.6, 41.5), (51.6, 41.5)], width=0.4, layer=layer)
    track("VBUS", [(60.4, 41.5), (61.4, 41.5)], width=0.4, layer=layer)
track("GND", [(54.0, 43.43), (58.0, 43.43)], 0.4)   # joins the socket's two lower shell legs
# West of the ribbon header, so that the space between it and the processor stays free for signals.
pack("fuel gauge", ["U6"], 17.0, 31.4, 20.5, 34.7)
# Room between the gauge and its capacitor for the clock and data tracks.
for ref, x in (("C13", 22.1), ("R32", 24.4), ("R33", 26.7)):
    at(ref, x, 31.9)
x2, y2 = pad_xy("U6", "2")
xc, yc = pad_xy("C13", "1")
track("VBAT", [(x2, pad_xy("U6", "3")[1]), (x2, y2), (16.8, y2), (16.8, 30.8), (xc, 30.8), (xc, yc)], 0.25)
pack("usb", group("USB-C"), 62.5, 31.5, 78.5, 37.5)
# A direct way to ground for the USB protection chip, clear of the data lines round it.
gx, gy = pad_xy("U2", "2")
track("GND", [(gx, gy), (60.6, gy)], 0.4)
for x in (60.6, 61.4):
    via("GND", x, gy)
ux, uy = pad_xy("U2", "5")
rx, ry = pad_xy("R19", "2")
track("VBUS", [(ux, uy), (ux + 1.0, uy), (ux + 1.0, ry - 1.2), (rx, ry - 0.5), (rx, ry)], 0.25)
track("VBUS", [(rx, ry), (rx, ry + 1.3), (rx - 0.8, ry + 2.1), (61.4, ry + 2.1)], 0.25)
via("VBUS", 61.4, ry + 2.1)
track("VBUS", [(61.4, ry + 2.1), (61.4, 41.5)], 0.25, pcbnew.B_Cu)
put("J4", 68.0, 41.5, 90, back=True)
put("J5", 77.0, 41.5, 90, back=True)
# Battery terminals: the wire openings face up, into the 10 mm left free above them.
put("J7", 11.0, 41.6, 0, back=True)
put("J8", 18.0, 41.6, 0, back=True)

# ---------------------------------------------------------------------------
# Bottom band (behind the battery cradle: machine-assembled parts only)
# ---------------------------------------------------------------------------
# Each cell: terminal, fuse, reverse-protection transistor, then the VBAT bar.
for k, x, jx in ((1, 9.73, 9.73), (2, 18.2, 16.73)):
    at(f"F{k}", x, 47.4, 270)
    at(f"Q{k}", x, 52.9, 90)
    track(f"C{k}_RAW", [(jx, 41.6), (x, 45.26)], 2.0)
    track(f"C{k}_F", [(x, 49.54), (x, 51.4)], 2.0)
    track("VBAT", [(x + 0.95, 53.84), (x + 0.95, 56.0)], 1.2)
at("Q3", 13.95, 47.5)
at("Q4", 13.95, 51.2, 180)
# Gate resistors, in a column between fuse 2 and the cells' negative track (drawn further down).
for i, ref in enumerate(("R23", "R24", "R26", "R27")):
    at(ref, 21.4, 46.12 + 1.34 * i)
    if ref in ("R24", "R27"):
        track("BATN", [(21.91, 46.12 + 1.34 * i), (23.35, 46.12 + 1.34 * i)], 0.3)
at("R25", 21.4, 51.48, 180)
at("R22", 21.4, 52.82, 180)
track("VBAT", [(20.89, 51.48), (20.89, 55.6)], 0.4)
track("VBAT", [(8.4, 56.25), (43.2, 56.25)], 2.8)
at("C9", 45.6, 56.2, 270)
track("VBAT", [(43.2, 55.6), (45.6, 55.25)], 1.4)

# Cells to VSYS when USB is unplugged, then up the left edge to the boost converter. The narrowest
# place is 1.8 mm, between the mounting hole's screw head and the first battery terminal.
at("Q7", 5.3, 55.5)
track("VBUS", [(4.36, 54.55), (4.95, 53.95)], 0.3)
via("VBUS", 4.95, 53.95)
# Q7's gate comes from VBUS at the other end of the board, along the bottom edge on the back.
track("VBUS", [(4.95, 53.95), (6.6, 55.6), (6.6, 61.6), (7.6, 62.6), (60.0, 62.6), (61.0, 61.6), (61.0, 46.0)], 0.2, pcbnew.B_Cu)
via("VBUS", 61.0, 46.0)
track("VBAT", [(6.24, 55.5), (7.4, 56.25), (8.4, 56.25)], 1.2)
track("VSYS", [(4.36, 56.45), (2.05, 56.45)], 1.2)
track("VSYS", [(2.05, 59.3), (2.05, 52.0)], 2.4)
track("VSYS", [(3.8, 51.0), (3.8, 47.2)], 5.0)
track("VSYS", [(5.4, 45.8), (7.45, 43.3), (7.45, 37.2)], 1.7)
track("VSYS", [(5.0, 35.4), (5.0, 27.2)], 6.0)
track("VSYS", [(6.6, 36.4), (7.45, 37.4)], 1.7)
track("VSYS", [(6.5, 26.6), (9.1, 26.6)], 1.2)
track("VSYS", [(7.0, 28.9), (23.0, 28.9), (23.0, 10.8), (22.4, 10.2), (22.4, 8.0), (23.1, 7.25), (23.77, 7.25)], 0.9)   # to the 3.3 V regulator
at("C8", 4.2, 62.3, 270)
track("VSYS", [(4.2, 59.3), (4.2, 61.35)], 1.2)
track("VSYS", [(2.05, 59.3), (8.0, 59.3), (10.4, 61.7), (15.6, 61.7), (18.0, 59.3), (58.8, 59.3), (58.8, 52.0)], 2.2)
# Q15 shares Q7's current. It bridges the two bars, and the VSYS bar steps down to clear its gate.
at("Q15", 12.5, 58.6, 90)
track("VBAT", [(12.5, 57.66), (12.5, 56.25)], 1.2)
track("VSYS", [(13.45, 59.54), (13.45, 61.7)], 1.2)
track("VBUS", [(11.55, 59.54), (10.6, 59.2)], 0.3)
via("VBUS", 10.6, 59.2)
track("VBUS", [(10.6, 59.2), (10.6, 62.6)], 0.2, pcbnew.B_Cu)

# Cell protection: the cells' negative side goes through two pairs of transistors to ground.
at("Q5", 26.0, 48.0)
at("Q6", 30.0, 48.0, 180)
at("Q12", 26.0, 51.8)
at("Q13", 30.0, 51.8, 180)
track("BATN", [(12.27, 41.6), (13.9, 44.0), (18.4, 44.1), (19.27, 43.0), (19.27, 41.6)], 2.0, pcbnew.B_Cu)
track("BATN", [(19.27, 41.6), (21.6, 42.9), (23.35, 44.9)], 2.0)
track("BATN", [(23.35, 44.9), (23.35, 52.75)], 1.3)
for y in (48.0, 51.8):
    track("BATN", [(23.35, y + 0.95), (25.06, y + 0.95)], 0.8)
    track({48.0: "PROT_D", 51.8: "PROT_D2"}[y], [(26.94, y), (29.06, y)], 1.2)
    track("GND", [(30.94, y - 0.95), (33.3, y - 0.95)], 0.8)
    for dx in (0.0, 0.8):
        for dy in (-0.4, 0.4):
            via("GND", 32.5 + dx, y - 0.95 + dy)
at("U3", 36.6, 49.5)
at("C5", 40.0, 49.0, 90)
at("R28", 40.0, 51.4, 90)
track("VBAT", [(40.0, 51.91), (40.0, 55.5)], 0.3)
at("R29", 36.2, 52.5)

# Charger: supply pin towards the USB socket, battery pin towards the VBAT bar.
at("U4", 49.5, 50.6, 180)
at("C6", 54.6, 49.4, 270)
at("C7", 44.5, 49.6, 270)
at("R30", 54.7, 52.4)
at("D1", 58.8, 50.0, 90)
track("VBAT", [(47.02, 48.69), (44.5, 48.65)], 0.6)
track("VBAT", [(44.5, 48.65), (42.9, 49.4), (42.9, 56.0)], 1.4)
track("CHG_PROG", [(51.98, 51.24), (52.9, 51.24), (53.88, 52.4)], 0.2)
track("VBUS", [(61.4, 41.5), (61.4, 45.4)], 1.0)
track("VBUS", [(50.6, 41.5), (50.6, 45.2), (51.4, 46.3)], 1.0)
track("VBUS", [(51.4, 46.3), (60.4, 46.3), (61.4, 45.3)], 1.4)
track("VBUS", [(58.8, 46.3), (58.8, 48.0)], 1.8)
track("VBUS", [(54.6, 46.3), (54.6, 48.45)], 1.0)
track("VBUS", [(52.6, 46.3), (51.98, 48.69)], 0.6)

# Switched rails: the 3.3 V one beside the regulator, the reader's one beside its header.
pack("switched 3.3 V", ["Q8", "Q9", "R34", "R35", "C14", "R38", "C12"], 24.0, 11.0, 32.4, 17.2)
x, y = pad_xy("Q9", "2")
cx, cy = pad_xy("C11", "2")
track("GND", [(x, y), (28.1, y), (28.1, 10.2), (cx - 0.6, 10.2), (cx, cy)], 0.4)
pack("switched reader supply", ["Q10", "Q11", "R36", "R37", "C15"], 62.6, 47.0, 74.0, 52.5)
pack("charge switch", ["Q14", "R44", "R45", "R31"], 48.8, 61.0, 60.8, 65.6)
for ref in ("R31", "R44"):
    x, y = pad_xy(ref, "1")
    track("VBUS", [(x, y), (x, 62.6)], 0.25)
    via("VBUS", x, 62.6)
left = [r for r in group("Protection") + group("Battery inputs") + group("Switched rails")]
if left:
    raise SystemExit(f"power parts not placed: {left}")
put("J6", 40.0, 64.6, 90, back=True)   # spare pins, not fitted

# Heat and ground under the exposed pads.
def heat_vias(ref, pad_number, offsets):
    x, y = pad_xy(ref, pad_number)
    for dx, dy in offsets:
        via("GND", x + dx, y + dy)


for ref in ("U7", "U8"):
    heat_vias(ref, "17", [(-0.45, -0.45), (0.45, -0.45), (-0.45, 0.45), (0.45, 0.45)])
heat_vias("U4", "9", [(dx, dy) for dx in (-0.8, 0.0, 0.8) for dy in (-1.2, -0.4, 0.4, 1.2)])
heat_vias("U6", "9", [(0.0, -0.45), (0.0, 0.45)])

solid_ground("U9", "4")
solid_ground("SW4", "3")
solid_ground("SW4", "SH")
for n in ("A1", "A12", "B1", "B12", "SH"):
    solid_ground("J2", n)
solid_ground("J5", "2")
solid_ground("J4", "1")
solid_ground("J1", "2")
solid_ground("J1", "6")
for ref, n in (("U4", "9"), ("U7", "17"), ("U8", "17"), ("C17", "2"), ("C18", "2"), ("C16", "2"), ("Q6", "2"), ("Q13", "2")):
    solid_ground(ref, n)

missed = ground.Finder(board).pad_vias()
print("ground pads without room for a via of their own:", missed or "none")

# The protection chip's own ground, taken from the cells' negative track.
x, y = pad_xy("U3", "6")
via("BATN", 23.35, 49.1)
track("BATN", [(23.35, 49.1), (36.05, 49.1), (36.6, y)], 0.25, pcbnew.B_Cu)
via("BATN", 36.6, y)
track("BATN", [(36.6, y), (x, y)], 0.25)

missing = [r for r in PARTS if r not in DONE]
if missing:
    raise SystemExit(f"not placed: {missing}")

text("boomlet32 main", 76.0, 65.3, size_mm=1.0)
text("USB", 56.0, 37.6, size_mm=0.9)
text("ON/OFF", 32.0, 45.0, size_mm=0.9)
text("BOOT", 62.7, 10.0, rot=90, size_mm=0.8)
text("RESET", 62.7, 16.5, rot=90, size_mm=0.8)
text("CHARGING", 73.0, 30.6, size_mm=0.8)
text("FULL", 64.2, 38.0, size_mm=0.8)
for s, x, y in (("BAT", 27.4, 56.25), ("SYS", 27.4, 59.3), ("3V3", 44.0, 62.0), ("5V", 19.4, 15.5), ("GND", 30.4, 62.8)):
    text(s, x, y, size_mm=0.8)   # test pads

# The wiring side: what each connector is for, and its polarity or pin names
text("boomlet32 main", 76.0, 65.3, size_mm=1.0, back=True)
for k, x in ((1, 11.0), (2, 18.0)):
    text("+", x - 1.27, 46.1, size_mm=1.4, back=True)
    text("-", x + 1.27, 46.1, size_mm=1.4, back=True)
    text(f"BAT {k}", x, 48.2, size_mm=1.2, back=True)
text("+", 9.4, 21.27, size_mm=1.4, back=True)
text("-", 9.4, 18.73, size_mm=1.4, back=True)
text("RIGHT SPEAKER", 7.8, 24.6, size_mm=1.0, back=True)
text("+", 78.6, 31.27, size_mm=1.4, back=True)
text("-", 78.6, 28.73, size_mm=1.4, back=True)
text("LEFT SPEAKER", 81.0, 24.6, size_mm=1.0, back=True)
text("CONTROL BOARD", 40.0, 29.3, size_mm=1.0, back=True)
text("RED STRIPE", 46.2, 41.6, size_mm=0.9, back=True)
for i, s in enumerate(("GND", "V+", "SDA", "SCL")):
    text(s, 71.81 - 2.54 * i, 44.0, size_mm=0.8, back=True)
text("CARD READER", 68.0, 45.8, size_mm=1.0, back=True)
text("CARD SWITCH", 78.4, 38.5, size_mm=1.0, back=True)
for i, s in enumerate(("3V3", "GND", "", "CHG", "TX", "RX")):
    if s:
        text(s, 46.35 - 2.54 * i, 62.2, size_mm=0.8, back=True)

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
    z.SetLocalClearance(FromMM(0.18))
    z.SetMinThickness(FromMM(0.2))
    z.SetThermalReliefGap(FromMM(0.25))
    z.SetThermalReliefSpokeWidth(FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)

board.SetFileName(str(OUT))
pcbnew.SaveBoard(str(OUT), board)
(ROOT / "tools" / "placement-main.json").write_text(json.dumps(PLACED, indent=2) + "\n")
print(f"wrote {OUT.name}: {len(PLACED)} parts, {len(NETS)} nets")
