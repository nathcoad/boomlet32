#!/usr/bin/env python3
"""Build the v2 player board (2-layer, 100 x 84 mm) with KiCad's pcbnew Python API.

Run with KiCad's bundled interpreter:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/generate_board.py

Coordinates are KiCad's: looking at the COMPONENT side (F.Cu), x to the right, y down.
The FACE side (B.Cu) points at the child: 2.42" OLED module, encoder and button are
mounted there, so from the front of the player everything appears mirrored left-right.

The script places parts and assigns nets; tools/autoroute.py routes it.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pcbnew
from pcbnew import FromMM, VECTOR2I_MM

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "kids-music-player-v2.kicad_pcb"
FP_DIR = Path(os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"))

BOARD_W, BOARD_H = 100.0, 84.0

# 2.42" SSD1309 I2C module (Core Electronics CE09964, "2.42OLED-IIC VER:1.1"), 70 x 48 mm.
# PROVISIONAL: hole and header positions are scaled from the product photo, not measured.
OLED_X0, OLED_Y0, OLED_W, OLED_H = 30.0, 2.0, 70.0, 48.0
OLED_HOLE_INSET_X = 2.3      # hole centre from the left/right module edge
OLED_HOLE_TOP = 2.05         # top hole centres from the top module edge
OLED_HOLE_DY = 43.15         # top to bottom hole spacing
OLED_HDR_Y = 2.2             # header row from the top module edge (header is centred in x)

board = pcbnew.BOARD()
NETS: dict[str, pcbnew.NETINFO_ITEM] = {}
PLACED: list[dict] = []


def net(name: str) -> pcbnew.NETINFO_ITEM:
    if name not in NETS:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        NETS[name] = n
    return NETS[name]


def place(ref, lib, name, x, y, rot=0, back=False, value="", nets=None, lcsc="", assembly="JLCPCB SMT",
          centre=False, strip_silk=False, show_ref=False):
    """Place a footprint. centre=True moves it so the centre of its pads lands on (x, y)."""
    fp = pcbnew.FootprintLoad(str(FP_DIR / f"{lib}.pretty"), name)
    if fp is None:
        raise FileNotFoundError(f"{lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(value or name)
    board.Add(fp)
    if back:
        fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.SetPosition(VECTOR2I_MM(x, y))
    fp.SetOrientationDegrees(rot)
    if centre:
        xs = [p.GetPosition().x for p in fp.Pads()]
        ys = [p.GetPosition().y for p in fp.Pads()]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        fp.Move(pcbnew.VECTOR2I(int(FromMM(x) - cx), int(FromMM(y) - cy)))
    fp.Reference().SetVisible(show_ref)
    fp.Value().SetVisible(False)
    for pad in fp.Pads():
        n = (nets or {}).get(pad.GetNumber())
        if n:
            pad.SetNet(net(n))
    if strip_silk:
        for g in fp.GraphicalItems():
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                g.SetLayer(pcbnew.Cmts_User)
    pos = fp.GetPosition()
    PLACED.append({"ref": ref, "footprint": name, "value": value or name, "x": pos.x / 1e6, "y": pos.y / 1e6, "rot": rot,
                   "side": "bottom" if back else "top", "lcsc": lcsc, "assembly": assembly, "dnp": False})
    return fp


def text(s, x, y, rot=0, size=1.0, back=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(VECTOR2I_MM(x, y))
    t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
    t.SetTextSize(VECTOR2I_MM(size, size))
    t.SetTextThickness(FromMM(max(0.15, size * 0.15)))
    t.SetTextAngleDegrees(rot)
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


R, C, Q = "Resistor_SMD", "Capacitor_SMD", "Package_TO_SOT_SMD"
R0603, C0603, C0805 = "R_0603_1608Metric", "C_0603_1608Metric", "C_0805_2012Metric"
PARTS = {  # value -> LCSC number (all JLCPCB basic parts unless noted in the README)
    "10k": "C25804", "100k": "C25803", "1M": "C22935", "1k": "C21190", "1.2k": "C22765", "5.1k": "C23186",
    "100R": "C22775", "200k": "C25811", "100nF": "C14663", "1uF": "C15849", "220pF": "C1603",
    "10uF": "C15850", "22uF": "C45783",
}
_n = {"R": 0, "C": 0}


def res(val, x, y, a, b, rot=0):
    _n["R"] += 1
    return place(f"R{_n['R']}", R, R0603, x, y, rot, value=val, nets={"1": a, "2": b}, lcsc=PARTS[val])


def cap(val, x, y, a, b, rot=0):
    _n["C"] += 1
    fp = C0805 if val in ("10uF", "22uF") else C0603
    return place(f"C{_n['C']}", C, fp, x, y, rot, value=val, nets={"1": a, "2": b}, lcsc=PARTS[val])


def pfet(ref, x, y, g, s, d, rot=0):
    return place(ref, Q, "SOT-23", x, y, rot, value="AO3401A", nets={"1": g, "2": s, "3": d}, lcsc="C15127")


def nfet(ref, x, y, g, s, d, rot=0):
    return place(ref, Q, "SOT-23", x, y, rot, value="AO3400A", nets={"1": g, "2": s, "3": d}, lcsc="C20917")


# ---------------------------------------------------------------------------
# Design rules: relaxed 2-layer (JLCPCB minimum is 0.127 mm; this board uses 0.2 mm or more)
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
ds.m_MinSilkTextHeight = FromMM(0.5)
ds.m_MinSilkTextThickness = FromMM(0.1)
ns = ds.m_NetSettings
dc = ns.GetDefaultNetclass()
dc.SetClearance(FromMM(0.2))
dc.SetTrackWidth(FromMM(0.25))
dc.SetViaDiameter(FromMM(0.7))
dc.SetViaDrill(FromMM(0.35))
power = pcbnew.NETCLASS("Power")
power.SetClearance(FromMM(0.2))
power.SetTrackWidth(FromMM(0.6))
power.SetViaDiameter(FromMM(0.9))
power.SetViaDrill(FromMM(0.5))
ns.SetNetclass("Power", power)
POWER_NETS = ("VSYS", "VBAT", "BATN", "PROT_D", "C1_RAW", "C1_F", "C2_RAW", "C2_F", "+3V3", "+3V3_SW", "VSYS_SW",
              "GND", "SPK_P", "SPK_N")
for n in POWER_NETS:
    ns.SetNetclassPatternAssignment(n, "Power")
# these power nets end on fine-pitch pads (USB-C socket, amplifier), so they get a narrower track
thin = pcbnew.NETCLASS("PowerThin")
thin.SetClearance(FromMM(0.2)); thin.SetTrackWidth(FromMM(0.3)); thin.SetViaDiameter(FromMM(0.7)); thin.SetViaDrill(FromMM(0.35))
ns.SetNetclass("PowerThin", thin)
for n in ("VBUS", "AMP_OUTP", "AMP_OUTN"):
    ns.SetNetclassPatternAssignment(n, "PowerThin")

rect(0, 0, BOARD_W, BOARD_H, pcbnew.Edge_Cuts, 0.1)

# board mounting holes (M3): screws go in from the component side into bosses on the front panel
for i, (x, y) in enumerate(((16.0, 3.5), (96.5, 58.0), (3.5, 80.5), (96.5, 80.5)), 1):
    place(f"H{i}", "MountingHole", "MountingHole_3.2mm_M3", x, y, assembly="Mechanical")

# ---------------------------------------------------------------------------
# FACE side: OLED module, encoder, button
# ---------------------------------------------------------------------------
ocx = OLED_X0 + OLED_W / 2
rect(OLED_X0, OLED_Y0, min(OLED_X0 + OLED_W, BOARD_W - 0.6), OLED_Y0 + OLED_H, pcbnew.B_SilkS)
rect(OLED_X0, OLED_Y0, OLED_X0 + OLED_W, OLED_Y0 + OLED_H, pcbnew.Cmts_User)
text('2.42" OLED module on 5 mm standoffs', ocx, OLED_Y0 + 35.5, size=1.5, back=True)
text("fit this LAST, after everything else is soldered", ocx, OLED_Y0 + 38.5, size=1.2, back=True)
hy = OLED_Y0 + OLED_HDR_Y
j = place("J1", "Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", ocx, hy, 90, back=True, centre=True,
          value="OLED 1x4 header", assembly="THT / hand solder", strip_silk=True)
# as seen in KiCad (from behind the module) the pins read SDA SCL VDD GND, left to right
for pad, (n, lab) in zip(sorted(j.Pads(), key=lambda p: p.GetPosition().x),
                         (("I2C_SDA", "SDA"), ("I2C_SCL", "SCL"), ("+3V3_SW", "VDD"), ("GND", "GND"))):
    pad.SetNet(net(n))
    text(lab, pad.GetPosition().x / 1e6, hy + 3.4, 90, 0.8, back=True)
k = 0
for dx in (OLED_HOLE_INSET_X, OLED_W - OLED_HOLE_INSET_X):
    for dy in (OLED_HOLE_TOP, OLED_HOLE_TOP + OLED_HOLE_DY):
        k += 1
        place(f"H{4 + k}", "MountingHole", "MountingHole_3.2mm_M3", OLED_X0 + dx, OLED_Y0 + dy, assembly="Mechanical")

# controls in one row, 68 mm below the top edge: seen from the front they read PLAY, NEXT, VOLUME
ROW_Y, ENC_X, PLAY_X, NEXT_X = 68.0, 19.0, 81.0, 50.0
enc = place("ENC1", "Rotary_Encoder", "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm", ENC_X, ROW_Y, 0, back=True, centre=True,
            value="EC11 encoder with switch, 20 mm shaft", assembly="THT / hand solder",
            nets={"A": "ENC_A", "B": "ENC_B", "C": "GND", "S1": "ENC_SW", "S2": "GND", "MP": "GND"})
place("SW1", "Button_Switch_THT", "SW_PUSH-12mm", PLAY_X, ROW_Y, 0, back=True, centre=True,
      value="12 mm tactile switch, tall actuator", assembly="THT / hand solder", nets={"1": "BTN_PLAY", "2": "GND"})
place("SW5", "Button_Switch_THT", "SW_PUSH-12mm", NEXT_X, ROW_Y, 0, back=True, centre=True,
      value="12 mm tactile switch, tall actuator", assembly="THT / hand solder", nets={"1": "BTN_NEXT", "2": "GND"})
text("VOLUME", ENC_X, ROW_Y - 10.0, size=1.0, back=True)
text("PLAY", PLAY_X, ROW_Y - 9.0, size=1.0, back=True)
text("NEXT", NEXT_X, ROW_Y - 9.0, size=1.0, back=True)

# ---------------------------------------------------------------------------
# COMPONENT side: ESP32-S3 module, antenna at the left edge
# ---------------------------------------------------------------------------
esp_nets = {
    "1": "GND", "2": "+3V3", "3": "EN", "4": "ENC_SW", "5": "I2S_BCLK", "6": "I2S_LRCLK", "7": "I2S_DATA",
    "8": "CARD_SW", "9": "BTN_PLAY", "12": "I2C_SDA", "13": "USB_DM", "14": "USB_DP",
    "17": "I2C_SCL", "18": "SD_CS", "19": "SD_MOSI", "20": "SD_CLK", "21": "SD_MISO", "22": "BTN_NEXT", "23": "PERIPH_EN", "24": "AMP_EN", "25": "USB_SENSE", "27": "IO0",
    "31": "IO38", "32": "IO39", "33": "IO40", "34": "IO41", "36": "RXD0", "37": "TXD0", "38": "ENC_B", "39": "ENC_A", "40": "GND", "41": "GND",
}
ESP_X, ESP_Y = 12.75, 18.0
esp = place("U1", "RF_Module", "ESP32-S3-WROOM-1", ESP_X, ESP_Y, 90, value="ESP32-S3-WROOM-1-N16R8", nets=esp_nets, lcsc="C2913202", strip_silk=True)
for pad in esp.Pads():   # the library's 0.2 mm ground-pad holes are below JLCPCB's standard minimum
    if pad.GetNumber() == "41" and pad.GetDrillSizeX() > 0:
        pad.SetDrillSize(pcbnew.VECTOR2I(FromMM(0.3), FromMM(0.3)))
        pad.SetSize(pcbnew.VECTOR2I(FromMM(0.6), FromMM(0.6)))
for z in esp.Zones():   # replace the library's oversized keep-out with one that fits this board
    for setter in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowZoneFills, z.SetDoNotAllowFootprints):
        setter(False)
for g in esp.GraphicalItems():
    if g.GetLayer() == pcbnew.F_CrtYd:
        g.SetLayer(pcbnew.Cmts_User)
ko = pcbnew.ZONE(board)
ko.SetIsRuleArea(True)
ko.SetLayerSet(pcbnew.LSET.AllCuMask())
ko.SetDoNotAllowTracks(True); ko.SetDoNotAllowVias(True); ko.SetDoNotAllowZoneFills(True)
ko.SetDoNotAllowPads(False); ko.SetDoNotAllowFootprints(False)
ko.SetZoneName("ANTENNA_KEEPOUT")
o = ko.Outline(); o.NewOutline()
for x, y in ((0, 7.5), (6.6, 7.5), (6.6, 28.5), (0, 28.5)):
    o.Append(FromMM(x), FromMM(y))
board.Add(ko)

cap("10uF", 9.0, 29.9, "+3V3", "GND")
cap("100nF", 12.6, 29.9, "+3V3", "GND")
res("10k", 9.0, 32.2, "+3V3", "EN")
cap("1uF", 12.6, 32.2, "EN", "GND")
place("SW2", "Button_Switch_SMD", "SW_Push_1P1T_XKB_TS-1187A", 32.5, 12.0, 0, value="TS-1187A-B-A-B", nets={"1": "IO0", "2": "GND"}, lcsc="C318884")
place("SW3", "Button_Switch_SMD", "SW_Push_1P1T_XKB_TS-1187A", 32.5, 20.5, 0, value="TS-1187A-B-A-B", nets={"1": "EN", "2": "GND"}, lcsc="C318884")
text("BOOT", 32.5, 8.2, size=0.9)
text("RESET", 32.5, 24.3, size=0.9)
for i, n in enumerate(("ENC_A", "ENC_B", "ENC_SW", "BTN_PLAY", "BTN_NEXT", "CARD_SW")):   # pull-ups; the buttons and card switch can wake it from deep sleep
    res("10k", 39.5, 8.6 + 2.2 * i, "+3V3", n)
res("100k", 39.5, 22.6, "VBUS", "USB_SENSE")
res("200k", 39.5, 24.8, "USB_SENSE", "GND")   # 5 V in gives 3.3 V on GPIO48, a plain digital input

# ---------------------------------------------------------------------------
# microSD socket at the top edge (card goes in from above), on the switched 3.3 V rail
# ---------------------------------------------------------------------------
place("J9", "Connector_Card", "microSD_HC_Hirose_DM3AT-SF-PEJM5", 49.5, 8.7, 180, value="DM3AT-SF-PEJM5",
      nets={"2": "SD_CS", "3": "SD_MOSI", "4": "+3V3_SW", "5": "SD_CLK", "6": "GND", "7": "SD_MISO", "SH": "GND"},
      lcsc="C114218", strip_silk=True)
for i, n in enumerate(("SD_CS", "SD_MOSI", "SD_MISO")):
    res("10k", 59.0, 9.0 + 2.2 * i, "+3V3_SW", n)
cap("100nF", 59.0, 15.8, "+3V3_SW", "GND")
text("microSD", 49.5, 17.6, size=0.9)

# ---------------------------------------------------------------------------
# USB-C, ESD, charge LEDs, power switch (left edge, beside the batteries)
# ---------------------------------------------------------------------------
place("J2", "Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", 2.55, 40.0, 270, value="TYPE-C-31-M-12",
      nets={"A1": "GND", "B12": "GND", "A12": "GND", "B1": "GND", "A4": "VBUS", "B9": "VBUS", "A9": "VBUS", "B4": "VBUS",
            "A5": "CC1", "B5": "CC2", "A6": "USB_DP_A", "B6": "USB_DP", "A7": "USB_DM_A", "B7": "USB_DM", "SH": "GND"},
      lcsc="C165948", strip_silk=True)
for q in board.FindFootprintByReference("J2").Pads():
    if q.GetNetname() == "GND":
        q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
# The socket has each data line on two pins, interleaved (D-, D+, D-, D+). The protection chip has
# each of its two channels on two pins joined inside the package, so it doubles as the bridge:
# channel 1 (pins 1, 6) carries D+, channel 2 (pins 3, 4) carries D-. No track has to cross.
place("U2", Q, "SOT-23-6", 11.6, 40.0, 90, value="USBLC6-2SC6",
      nets={"6": "USB_DP_A", "1": "USB_DP", "3": "USB_DM_A", "4": "USB_DM", "2": "GND", "5": "VBUS"}, lcsc="C7519")
res("5.1k", 11.6, 34.6, "CC1", "GND")
res("5.1k", 11.6, 45.4, "CC2", "GND")
place("LED1", "LED_SMD", "LED_0603_1608Metric", 2.2, 48.4, 0, value="LED red (charging)", nets={"1": "CHRG_N", "2": "LED1_A"}, lcsc="C2286")
res("1k", 6.0, 48.4, "LED1_A", "VBUS")
place("LED2", "LED_SMD", "LED_0805_2012Metric", 2.4, 50.9, 0, value="LED green (charged)", nets={"1": "STDBY_N", "2": "LED2_A"}, lcsc="C2297")
res("1k", 6.3, 50.9, "LED2_A", "VBUS")
text("CHG", 10.5, 49.6, size=0.8)
place("SW4", "Button_Switch_SMD", "SW_SPDT_Shouhan_MSK12C02", 1.75, 57.0, 270, value="MSK12C02 power switch",
      nets={"1": "SW_HI", "2": "PWR_EN", "3": "GND", "SH": "GND"}, lcsc="C431540")
res("10k", 7.6, 54.4, "VSYS", "SW_HI", 90)
res("1M", 7.6, 59.6, "PWR_EN", "GND", 90)
text("POWER", 12.5, 57.0, 90, size=0.8)

# ---------------------------------------------------------------------------
# Two battery inputs (screw terminals for single-cell holders on leads, cells in parallel),
# each with its own fuse and reverse-polarity switch
# ---------------------------------------------------------------------------
for k, bx in ((1, 59.0), (2, 29.0)):
    j = place(f"J{6 + k}", "TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MPT-0,5-2-2.54_1x02_P2.54mm_Horizontal", bx + 4.0, 78.0, 0,
              centre=True, value=f"KF128-2.54-2P battery {k}", lcsc="C474920", assembly="THT / hand solder")
    pins = sorted((q for q in j.Pads() if q.GetNumber() in ("1", "2")), key=lambda q: q.GetPosition().x)   # skip the unnumbered holes
    for pad, (nm, lab) in zip(pins, ((f"C{k}_RAW", "+"), ("BATN", "-"))):
        pad.SetNet(net(nm))
        text(lab, pad.GetPosition().x / 1e6, 72.2, size=1.2)
    text(f"BAT {k}", bx + 4.0, 70.2, size=0.9)
    place(f"F{k}", "Fuse", "Fuse_1812_4532Metric", bx + 10.6, 76.5, 90, value="PTC 2A 16V 1812L200/16GR",
          nets={"1": f"C{k}_RAW", "2": f"C{k}_F"}, lcsc="C18198340")
    pfet(f"Q{k}", bx + 10.6, 68.6, f"C{k}_G", "VBAT", f"C{k}_F")
    nfet(f"Q{k + 2}", bx + 10.6, 64.2, f"C{k}_NG", "BATN", f"C{k}_G")
    res("100k", bx + 10.6, 60.8, f"C{k}_G", "VBAT")
    res("100k", bx + 10.6, 58.6, f"C{k}_F", f"C{k}_NG")
    res("1M", bx + 10.6, 56.4, f"C{k}_NG", "BATN")

# ---------------------------------------------------------------------------
# Protection (DW01A + two AO3400A in the negative lead), charger, power path, regulator
# ---------------------------------------------------------------------------
gx, gy = 36.5, 41.0
place("U3", Q, "SOT-23-6", gx + 2, gy + 2.2, 0, value="DW01A",
      nets={"1": "PROT_OD", "2": "PROT_CS", "3": "PROT_OC", "5": "PROT_VCC", "6": "BATN"}, lcsc="C351410")
res("100R", gx + 6.2, gy + 0.8, "VBAT", "PROT_VCC")
cap("100nF", gx + 6.2, gy + 3.0, "PROT_VCC", "BATN")
res("1k", gx + 6.2, gy + 5.2, "PROT_CS", "GND")
nfet("Q5", gx + 10.6, gy + 1.6, "PROT_OD", "BATN", "PROT_D")
nfet("Q6", gx + 10.6, gy + 5.8, "PROT_OC", "GND", "PROT_D")

gx, gy = 51.5, 40.5
place("U4", "Package_SO", "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm", gx + 3.6, gy + 3.6, 0, value="TP4056",
      nets={"1": "GND", "2": "CHG_PROG", "3": "GND", "4": "VBUS", "5": "VBAT", "6": "STDBY_N", "7": "CHRG_N", "8": "VBUS", "9": "GND"},
      lcsc="C16581")
res("1.2k", gx + 9.6, gy + 0.8, "CHG_PROG", "GND")
cap("10uF", gx + 9.8, gy + 3.4, "VBUS", "GND")
cap("10uF", gx + 9.8, gy + 6.2, "VBAT", "GND")

gx, gy = 65.0, 40.5
place("D1", "Diode_SMD", "D_SMA", gx + 3.4, gy + 1.8, 0, value="SS34", nets={"1": "VSYS", "2": "VBUS"}, lcsc="C8678")
pfet("Q7", gx + 2.0, gy + 6.4, "VBUS", "VSYS", "VBAT")
res("10k", gx + 6.0, gy + 6.4, "VBUS", "GND")
cap("22uF", gx + 9.8, gy + 1.4, "VSYS", "GND")
cap("22uF", gx + 9.8, gy + 4.4, "VBAT", "GND")

gx, gy = 79.5, 40.5
place("U5", Q, "SOT-23-5", gx + 2, gy + 2.2, 0, value="TLV75733PDBVR",
      nets={"1": "VSYS", "2": "GND", "3": "PWR_EN", "5": "+3V3"}, lcsc="C485517")
cap("10uF", gx + 6.4, gy + 1.0, "VSYS", "GND")
cap("10uF", gx + 6.4, gy + 3.8, "+3V3", "GND")
cap("100nF", gx + 2.0, gy + 6.0, "+3V3", "GND")

# fuel gauge and I2C pull-ups
gx, gy = 31.0, 30.0
place("U6", "Package_DFN_QFN", "DFN-8-1EP_2x2mm_P0.5mm_EP0.8x1.6mm", gx + 2, gy + 2, 0, value="MAX17048G+T10",
      nets={"1": "GND", "2": "VBAT", "3": "VBAT", "4": "GND", "6": "GND", "7": "I2C_SCL", "8": "I2C_SDA", "9": "GND"}, lcsc="C2682616")
cap("100nF", gx + 2.0, gy + 5.2, "VBAT", "GND")
res("10k", gx + 6.6, gy + 0.8, "+3V3_SW", "I2C_SDA")
res("10k", gx + 6.6, gy + 3.0, "+3V3_SW", "I2C_SCL")

# switched rails for the screen (3.3 V) and the NFC reader (battery voltage), off in deep sleep
gx, gy = 45.0, 27.5
pfet("Q8", gx + 2.0, gy + 1.8, "PSW1_G", "+3V3", "+3V3_SW")
nfet("Q9", gx + 6.4, gy + 1.8, "PERIPH_EN", "GND", "PSW1_D")
res("100k", gx + 10.4, gy + 0.6, "PSW1_G", "+3V3")
res("10k", gx + 10.4, gy + 2.8, "PSW1_G", "PSW1_D")
cap("100nF", gx + 14.0, gy + 0.6, "PSW1_G", "+3V3")
pfet("Q10", gx + 2.0, gy + 6.6, "PSW2_G", "VSYS", "VSYS_SW")
nfet("Q11", gx + 6.4, gy + 6.6, "PERIPH_EN", "GND", "PSW2_D")
res("100k", gx + 10.4, gy + 5.4, "PSW2_G", "VSYS")
res("10k", gx + 10.4, gy + 7.6, "PSW2_G", "PSW2_D")
cap("100nF", gx + 14.0, gy + 5.4, "PSW2_G", "VSYS")
res("100k", gx + 14.0, gy + 2.8, "PERIPH_EN", "GND")

# ---------------------------------------------------------------------------
# Amplifier and speaker terminal
# ---------------------------------------------------------------------------
gx, gy = 66.0, 9.0
place("U7", "Package_DFN_QFN", "TQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm", gx + 3, gy + 3, 0, value="MAX98357AETE+T",
      nets={"1": "I2S_DATA", "2": "GND", "3": "GND", "4": "AMP_SD", "7": "VSYS", "8": "VSYS", "9": "AMP_OUTP", "10": "AMP_OUTN",
            "11": "GND", "14": "I2S_LRCLK", "15": "GND", "16": "I2S_BCLK", "17": "GND"}, lcsc="C910544")
res("200k", gx - 1.6, gy + 3.0, "AMP_EN", "AMP_SD", 90)
u7 = board.FindFootprintByReference("U7")
ep = [q for q in u7.Pads() if q.GetNumber() == "17"][0].GetPosition()
for q in u7.Pads():   # tie the amplifier's ground pins to its centre pad
    if q.GetNumber() in ("2", "3", "11", "15"):
        t = pcbnew.PCB_TRACK(board)
        a = q.GetPosition()
        end = pcbnew.VECTOR2I(ep.x, a.y) if abs(a.x - ep.x) > abs(a.y - ep.y) else pcbnew.VECTOR2I(a.x, ep.y)
        t.SetStart(a); t.SetEnd(end); t.SetWidth(FromMM(0.25)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net("GND")); t.SetLocked(True)
        board.Add(t)
cap("100nF", gx + 3.0, gy + 7.0, "VSYS", "GND")
cap("10uF", gx + 7.4, gy + 7.0, "VSYS", "GND")
place("FB1", "Inductor_SMD", "L_0805_2012Metric", gx + 9.0, gy + 1.4, 0, value="GZ2012D601TF", nets={"1": "AMP_OUTP", "2": "SPK_P"}, lcsc="C1017")
place("FB2", "Inductor_SMD", "L_0805_2012Metric", gx + 9.0, gy + 4.2, 0, value="GZ2012D601TF", nets={"1": "AMP_OUTN", "2": "SPK_N"}, lcsc="C1017")
cap("220pF", gx + 13.0, gy + 1.4, "SPK_P", "GND")
cap("220pF", gx + 13.0, gy + 4.2, "SPK_N", "GND")
place("J3", "TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MPT-0,5-2-2.54_1x02_P2.54mm_Horizontal", 86.0, 13.0, 90, centre=True,
      value="KF128-2.54-2P speaker", nets={"1": "SPK_P", "2": "SPK_N"}, lcsc="C474920", assembly="THT / hand solder")
text("SPEAKER", 86.0, 18.6, size=0.9)

# ---------------------------------------------------------------------------
# Connectors: NFC reader, card switch, spare pins (2.54 mm headers for plug-in leads)
# ---------------------------------------------------------------------------
def header(ref, n, x, y, names, labels, value):
    fp = place(ref, "Connector_PinHeader_2.54mm", f"PinHeader_1x{n:02d}_P2.54mm_Vertical", x, y, 90, centre=True,
               value=value, assembly="THT / hand solder", strip_silk=True)
    for pad, nm, lab in zip(sorted(fp.Pads(), key=lambda p: p.GetPosition().x), names, labels):
        pad.SetNet(net(nm))
        text(lab, pad.GetPosition().x / 1e6, y + 3.2, 90, 0.8)
    xs = [p.GetPosition().x / 1e6 for p in fp.Pads()]
    rect(min(xs) - 1.4, y - 1.4, max(xs) + 1.4, y + 1.4, pcbnew.F_SilkS)
    return (min(xs) + max(xs)) / 2

cx = header("J4", 4, 70.0, 23.0, ("GND", "VSYS_SW", "I2C_SDA", "I2C_SCL"), ("GND", "VCC", "SDA", "SCL"), "NFC reader 1x4")
text("NFC READER", cx, 20.6, size=0.9)
cx = header("J5", 2, 82.0, 23.0, ("CARD_SW", "GND"), ("SW", "GND"), "Card switch 1x2")
text("CARD SW", cx, 20.6, size=0.9)
cx = header("J6", 8, 76.0, 32.5, ("+3V3", "GND", "IO38", "IO39", "IO40", "IO41", "TXD0", "RXD0"),
            ("3V3", "GND", "38", "39", "40", "41", "TX", "RX"), "Spare pins 1x8 (not fitted)")
PLACED[-1]["assembly"] = "Not fitted"

for i, (n, lab) in enumerate((("VBAT", "BAT"), ("VSYS", "SYS"), ("+3V3", "3V3"), ("GND", "GND"))):
    place(f"TP{i + 1}", "TestPoint", "TestPoint_Pad_D1.5mm", 46.0 + 4.0 * i, 21.5, value=lab, nets={"1": n}, assembly="Test pad")
    text(lab, 46.0 + 4.0 * i, 23.6, size=0.8)

text("cardtunes player v2", 50.0, 82.6, size=1.0)

# thermal vias under the charger and the amplifier
for x, y in ((54.5, 43.3), (55.7, 43.3), (54.5, 44.9), (55.7, 44.9), (69.0, 12.0)):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(VECTOR2I_MM(x, y))
    v.SetWidth(FromMM(0.7)); v.SetDrill(FromMM(0.35))
    v.SetNet(net("GND")); v.SetLocked(True)
    board.Add(v)

# GND pours on both layers
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    z.SetZoneName({pcbnew.F_Cu: "GND_F", pcbnew.B_Cu: "GND_B"}[layer])
    ol = z.Outline(); ol.NewOutline()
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
(ROOT / "tools" / "placement.json").write_text(json.dumps(PLACED, indent=2) + "\n")
print(f"wrote {OUT.name}: {len(PLACED)} footprints, {len(NETS)} nets")
