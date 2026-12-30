#!/usr/bin/env python3
"""The v2 circuit as two boards: parts and connections only, no positions.

This is the "schematic" for the two-board design in docs/design.md. The older single 100 x 84 mm
board (../pcb-single-board-draft) is superseded but kept until the new boards are drawn.

  MAIN     ESP32-S3 module, two amplifiers, power, microSD, reader header, ribbon header
  CONTROL  screen, encoder, four buttons, ribbon header (all through-hole)

Run it to check the circuit and rewrite ../circuit-two-boards.md:
    python3 tools/circuit.py

Plain Python, no KiCad needed. The board generators will import MAIN and CONTROL and add positions
once the parts are measured and the outlines are fixed.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# LCSC numbers. Resistors and the small capacitors are 0402 (the main board does not route on two
# layers with 0603), except the one value that is a JLCPCB basic part only in 0603. Looked up on 2026-12-21 in a public copy of JLCPCB's library; stock figures
# there can be stale, so check availability when the order is uploaded.
LCSC = {
    "10k": "C25744", "100k": "C25741", "1M": "C26083", "1k": "C11702", "1.2k/0603": "C22765", "5.1k": "C25905",
    "100R": "C25076", "200k": "C25764", "47k": "C25792", "750k": "C122545", "100nF": "C1525", "1uF": "C52923", "220pF": "C1530",
    "10uF": "C15850", "22uF": "C45783",
}
UNCHECKED: set[str] = set()


class Board:
    def __init__(self, name: str, title: str):
        self.name, self.title, self.parts, self._count = name, title, [], defaultdict(int)
        self.group = ""

    def section(self, group: str):
        self.group = group

    def part(self, ref, value, footprint, nets, lcsc="", assembly="JLCPCB SMT", note=""):
        if any(p["ref"] == ref for p in self.parts):
            raise ValueError(f"{self.name}: {ref} used twice")
        self.parts.append({"ref": ref, "value": value, "footprint": footprint, "nets": dict(nets), "lcsc": lcsc,
                           "assembly": assembly, "note": note, "group": self.group})

    def _auto(self, prefix, value, footprint, a, b, note=""):
        self._count[prefix] += 1
        self.part(f"{prefix}{self._count[prefix]}", value.split("/")[0], footprint, {"1": a, "2": b}, LCSC[value], note=note)

    def res(self, value, a, b, note="", size="0402"):
        self._auto("R", value if size == "0402" else f"{value}/{size}", f"R_{size}", a, b, note)

    def cap(self, value, a, b, note=""):
        self._auto("C", value, "C_0805" if value in ("10uF", "22uF") else "C_0402", a, b, note)

    def pfet(self, ref, g, s, d, note=""):
        self.part(ref, "AO3401A", "SOT-23", {"1": g, "2": s, "3": d}, "C15127", note=note)

    def nfet(self, ref, g, s, d, note=""):
        self.part(ref, "AO3400A", "SOT-23", {"1": g, "2": s, "3": d}, "C20917", note=note)

    def nets(self) -> dict[str, list[str]]:
        out = defaultdict(list)
        for p in self.parts:
            for pin, n in p["nets"].items():
                out[n].append(f"{p['ref']}.{pin}")
        return out


# ---------------------------------------------------------------------------------------------
# Ribbon cable: 14-way, 2 x 7 IDC box header, 2.54 mm. Pin 1 is the red stripe. Odd pins are one
# row, even pins the other. Grounds sit beside the screen lines and between them and the knob.
# ---------------------------------------------------------------------------------------------
RIBBON = {
    1: "+3V3_SW",  2: "GND",
    3: "I2C_SDA",  4: "I2C_SCL",
    5: "OLED_RES", 6: "GND",
    7: "ENC_A",    8: "ENC_B",
    9: "ENC_SW",   10: "BTN_PLAY",
    11: "BTN_STOP", 12: "BTN_PREV",
    13: "BTN_NEXT", 14: "RIB_SPARE",
}
RIBBON_NETS = {str(k): v for k, v in RIBBON.items()}
HAND = "THT / hand solder"

# ESP32-S3-WROOM-1 module pin -> (GPIO, net). GPIO35-37 are taken by the N16R8's memory.
ESP = {
    "1": ("", "GND"), "2": ("", "+3V3"), "3": ("EN", "EN"), "40": ("", "GND"), "41": ("", "GND"),
    "39": ("1", "ENC_A"), "38": ("2", "ENC_B"), "4": ("4", "ENC_SW"),
    "5": ("5", "I2S_BCLK"), "6": ("6", "I2S_LRCLK"), "7": ("7", "I2S_DATA"),
    "12": ("8", "I2C_SDA"), "17": ("9", "I2C_SCL"),
    "18": ("10", "SD_CS"), "19": ("11", "SD_MOSI"), "20": ("12", "SD_CLK"), "21": ("13", "SD_MISO"),
    "22": ("14", "BTN_NEXT"), "8": ("15", "CARD_SW"), "9": ("16", "BTN_PLAY"),
    "10": ("17", "BTN_PREV"), "11": ("18", "BTN_STOP"),        # new for v2 two-board; both can wake from deep sleep
    "13": ("19", "USB_DM"), "14": ("20", "USB_DP"),
    "23": ("21", "PERIPH_EN"), "24": ("47", "AMP_EN"), "25": ("48", "USB_SENSE"), "27": ("0", "IO0"),
    "31": ("38", "OLED_RES"), "32": ("39", "RIB_SPARE"),       # new: screen reset and the spare ribbon wire
    "33": ("40", "IO40"), "34": ("41", "CHG_OFF"), "36": ("RX", "RXD0"), "37": ("TX", "TXD0"),
}

# =============================================================================================
# MAIN BOARD
# =============================================================================================
MAIN = Board("main", "Main board")
m = MAIN

m.section("Processor")
m.part("U1", "ESP32-S3-WROOM-1-N16R8", "ESP32-S3-WROOM-1", {pin: n for pin, (_, n) in ESP.items()}, "C2913202")
m.cap("10uF", "+3V3", "GND")
m.cap("100nF", "+3V3", "GND")
m.res("10k", "+3V3", "EN")
m.cap("1uF", "EN", "GND")
m.part("SW2", "TS-1187A-B-A-B", "SW_Push_TS-1187A", {"1": "IO0", "2": "GND"}, "C318884", note="BOOT")
m.part("SW3", "TS-1187A-B-A-B", "SW_Push_TS-1187A", {"1": "EN", "2": "GND"}, "C318884", note="RESET")
for n in ("ENC_A", "ENC_B", "ENC_SW", "BTN_PLAY", "BTN_STOP", "BTN_PREV", "BTN_NEXT", "CARD_SW"):
    m.res("10k", "+3V3", n, note=f"pull-up, {n}")
m.res("100k", "VBUS", "USB_SENSE")
m.res("200k", "USB_SENSE", "GND", note="5 V in gives 3.3 V on GPIO48")

m.section("Ribbon to the control board")
m.part("J1", "2x7 shrouded box header, 2.54 mm", "IDC-Header_2x07_P2.54mm_Vertical", RIBBON_NETS, assembly=HAND)
m.res("10k", "+3V3_SW", "OLED_RES", note="holds the screen out of reset if the pin is not driven")

m.section("microSD (SPI, on the switched 3.3 V rail)")
m.part("J9", "DM3AT-SF-PEJM5", "microSD_Hirose_DM3AT",
       {"2": "SD_CS", "3": "SD_MOSI", "4": "+3V3_SW", "5": "SD_CLK", "6": "GND", "7": "SD_MISO", "SH": "GND"}, "C49260564")
for n in ("SD_CS", "SD_MOSI", "SD_MISO"):
    m.res("10k", "+3V3_SW", n, note=f"pull-up, {n}")
m.cap("100nF", "+3V3_SW", "GND")
m.part("C28", "10uF", "C_0805", {"1": "+3V3_SW", "2": "GND"}, LCSC["10uF"], note="beside the socket: cards draw short bursts")

m.section("USB-C, charge lights, power switch")
m.part("J2", "TYPE-C 16PLC-H10.0 upright USB-C socket", "USB_C_Receptacle_Shouhan_16PLC-H10.0_Vertical",
       {"A1": "GND", "B12": "GND", "A12": "GND", "B1": "GND", "A4": "VBUS", "B9": "VBUS", "A9": "VBUS", "B4": "VBUS",
        "A5": "CC1", "B5": "CC2", "A6": "USB_DP_A", "B6": "USB_DP", "A7": "USB_DM_A", "B7": "USB_DM", "SH": "GND"}, "C3151747", assembly=HAND)
m.part("U2", "USBLC6-2SC6", "SOT-23-6",
       {"6": "USB_DP_A", "1": "USB_DP", "3": "USB_DM_A", "4": "USB_DM", "2": "GND", "5": "VBUS"}, "C7519",
       note="protection; also joins the socket's doubled data pins")
m.res("5.1k", "CC1", "GND")
m.res("5.1k", "CC2", "GND")
m.part("LED1", "LED red (charging)", "LED_0603", {"1": "CHRG_N", "2": "LED1_A"}, "C2286")
m.res("1k", "LED1_A", "VBUS")
m.part("LED2", "LED green (charged)", "LED_0805", {"1": "STDBY_N", "2": "LED2_A"}, "C2297")
m.res("1k", "LED2_A", "VBUS")
m.part("SW4", "SS12D07VG6 upright power switch, 6 mm lever", "SW_Slide_SPDT_Shouhan_12D07_Vertical",
       {"1": "SW_HI", "2": "PWR_EN", "3": "GND", "SH": "GND"}, "C2939728", assembly=HAND)
m.res("10k", "VSYS", "SW_HI")
m.res("1M", "PWR_EN", "GND")

m.section("Battery inputs (two cells in parallel, each fused and reverse-protected)")
for k in (1, 2):
    m.part(f"J{6 + k}", f"KF128-2.54-2P battery {k}", "TerminalBlock_1x02_P2.54mm", {"1": f"C{k}_RAW", "2": "BATN"},
           "C474920", assembly=HAND)
    m.part(f"F{k}", "PTC 2A 16V 1812L200/16GR", "Fuse_1812", {"1": f"C{k}_RAW", "2": f"C{k}_F"}, "C18198340")
    m.pfet(f"Q{k}", f"C{k}_G", "VBAT", f"C{k}_F")
    m.nfet(f"Q{k + 2}", f"C{k}_NG", "BATN", f"C{k}_G")
    # 1M, not 100k: this pair draws from the cell all the time, also with the player off and after
    # the low-battery cut-off, so it must be small enough not to empty a stored cell.
    m.res("1M", f"C{k}_G", "VBAT")
    m.res("100k", f"C{k}_F", f"C{k}_NG")
    m.res("1M", f"C{k}_NG", "BATN")

m.section("Protection, charger, power path, regulator")
m.part("U3", "DW01A", "SOT-23-6", {"1": "PROT_OD", "2": "PROT_CS", "3": "PROT_OC", "5": "PROT_VCC", "6": "BATN"}, "C351410")
m.res("100R", "VBAT", "PROT_VCC")
m.cap("100nF", "PROT_VCC", "BATN")
m.res("1k", "PROT_CS", "GND")
m.nfet("Q5", "PROT_OD", "BATN", "PROT_D")
m.nfet("Q6", "PROT_OC", "GND", "PROT_D")
# Second pair in parallel. The DW01A trips on the voltage across these switches (about 150 mV), so
# their resistance sets the cut-off current. One pair gave roughly 2 A at a low battery, which the
# boosted amplifiers can exceed (about 2.8 A at 3.0 V and full volume); two pairs give roughly double.
# ESTIMATE from typical figures, not from the datasheets: check on the bench.
m.nfet("Q12", "PROT_OD", "BATN", "PROT_D2", note="parallel with Q5")
m.nfet("Q13", "PROT_OC", "GND", "PROT_D2", note="parallel with Q6")
m.part("U4", "TP4056", "SOIC-8-1EP",
       {"1": "GND", "2": "CHG_PROG", "3": "GND", "4": "VBUS", "5": "VBAT", "6": "STDBY_N", "7": "CHRG_N", "8": "CHG_EN", "9": "GND"},
       "C16581")
m.res("1.2k", "CHG_PROG", "GND", note="1 A charge current; 0603 because that size is a JLCPCB basic part", size="0603")
m.cap("10uF", "VBUS", "GND")
m.cap("10uF", "VBAT", "GND")
m.part("D1", "SS34", "D_SMA", {"1": "VSYS", "2": "VBUS"}, "C8678")
m.pfet("Q7", "VBUS", "VSYS", "VBAT", note="runs from the cells when USB is unplugged")
m.pfet("Q15", "VBUS", "VSYS", "VBAT", note="in parallel with Q7: together they carry all the battery current, up to about 2.8 A")
m.res("1k", "VBUS", "GND", note="empties VBUS quickly after unplugging, so that Q7 switches to the cells sooner")
m.cap("22uF", "VSYS", "GND")
m.cap("22uF", "VBAT", "GND")
m.part("U5", "TLV75733PDBVR", "SOT-23-5", {"1": "VSYS", "2": "GND", "3": "PWR_EN", "5": "+3V3"}, "C485517")
m.cap("10uF", "VSYS", "GND")
m.cap("10uF", "+3V3", "GND")
m.cap("100nF", "+3V3", "GND")

# Charging can be switched off from software (GPIO41 high). The charger's enable pin is held high
# by R44, so the board charges at 1 A whenever the processor is off, asleep or not yet programmed.
# For USB audio from a phone: a phone cannot supply 1 A, so the player would stop charging and
# only run from the cable. GPIO41 because its track already ran to the spare header (J6 pin 4)
# beside the charger; GPIO40 is no longer on that header. Explicit part numbers so that the other resistors keep theirs.
m.part("R44", "100k", "R_0402", {"1": "VBUS", "2": "CHG_EN"}, LCSC["100k"], note="charging on unless Q14 pulls this low")
m.nfet("Q14", "CHG_OFF", "GND", "CHG_EN", note="GPIO41 high stops charging")
m.part("R45", "100k", "R_0402", {"1": "CHG_OFF", "2": "GND"}, LCSC["100k"], note="keeps Q14 off while GPIO41 floats")

m.section("Fuel gauge and I2C pull-ups")
m.part("U6", "MAX17048G+T10", "DFN-8-1EP_2x2mm",
       {"1": "GND", "2": "VBAT", "3": "VBAT", "4": "GND", "6": "GND", "7": "I2C_SCL", "8": "I2C_SDA", "9": "GND"}, "C2682616")
m.cap("100nF", "VBAT", "GND")
m.res("10k", "+3V3_SW", "I2C_SDA")
m.res("10k", "+3V3_SW", "I2C_SCL")

m.section("Switched rails (screen 3.3 V, reader battery voltage; off in deep sleep)")
m.pfet("Q8", "PSW1_G", "+3V3", "+3V3_SW")
m.nfet("Q9", "PERIPH_EN", "GND", "PSW1_D")
m.res("100k", "PSW1_G", "+3V3")
m.res("10k", "PSW1_G", "PSW1_D")
m.cap("100nF", "PSW1_G", "+3V3")
m.pfet("Q10", "PSW2_G", "VSYS", "VSYS_SW")
m.nfet("Q11", "PERIPH_EN", "GND", "PSW2_D")
m.res("100k", "PSW2_G", "VSYS")
m.res("10k", "PSW2_G", "PSW2_D")
m.cap("100nF", "PSW2_G", "VSYS")
m.res("100k", "PERIPH_EN", "GND")

# 5 V for the amplifiers. On one cell a 4 ohm speaker gets about 1.5 W; on 5 V about 3 W, and the
# volume is the same on battery as on USB. TPS61023 (datasheet SLVSF14B read 2026-12-21): pins
# 1 FB, 2 EN, 3 VIN, 4 GND, 5 SW, 6 VOUT; FB reference 0.595 V; the 5 V 1.5 A example uses 1 uH,
# 10 uF in, 2 x 22 uF out, 732 k / 100 k. 750 k is used here because 732 k is not stocked: 5.06 V.
# Enabled by AMP_EN, so it is off (output disconnected) whenever the amplifiers are off or the
# player is switched off. With USB plugged in its input is about 4.7 V and it still makes 5 V.
m.section("5 V boost for the amplifiers")
m.part("U9", "TPS61023DRLR", "SOT-563",
       {"1": "BST_FB", "2": "AMP_EN", "3": "VSYS", "4": "GND", "5": "BST_SW", "6": "+5V_AMP"}, "C919459")
m.part("L1", "1uH molded, 4x4 mm, SLO0420T1R0MTT", "L_Sunltech_SLO0420T", {"1": "VSYS", "2": "BST_SW"}, "C19192531",
       note="needs 4 A or more before saturating; listing says 6.5 A / 12.5 A")
m.cap("10uF", "VSYS", "GND", note="boost input")
m.cap("22uF", "+5V_AMP", "GND", note="boost output")
m.cap("22uF", "+5V_AMP", "GND", note="boost output")
m.res("750k", "+5V_AMP", "BST_FB", note="sets 5.06 V with the 100 k")
m.res("100k", "BST_FB", "GND")
m.cap("220pF", "+5V_AMP", "BST_FB", note="feedforward; the datasheet asks for one above 40 uF of output capacitance")
m.res("100k", "AMP_EN", "GND", note="boost and amplifiers stay off until the processor drives the pin")

# Two MAX98357A on the same I2S lines. Each picks its channel from how its SD_MODE pin is driven
# (datasheet tables 5 and 6, page 17, read 2026-12-21): driven high = left; pulled up through
# "Rsmall" = right; through "Rlarge" = (left + right) / 2; low = shutdown. For 3.3 V logic the
# datasheet's examples are Rsmall 210.2 k and Rlarge 634 k.
# One GPIO drives both: the left amplifier through 10 k (as good as driven high, about 3.0 V on the
# pin, and it limits the current into the pin), the right through 200 k (the stocked value next to
# 210.2 k). GPIO low switches both off.
# Worst case from the datasheet's limits (trip points B1 0.65-0.825 V, B2 1.245-1.5 V; internal
# pull-down 92-108 k): the right pin sits at 1.04 to 1.16 V, inside the 0.825-1.245 V window with
# about 0.09 V to spare at the top; the left pin at 2.98 V or more, against 1.5 V needed.
# Pin 2 (GAIN_SLOT) is tied to ground: 12 dB gain, the setting the 3.2 W at 5 V / 4 ohm figure uses.
# Pin numbers below were checked against the datasheet's TQFN pin table.
m.section("Amplifiers and speaker terminals")
for k, (side, rsd, uref, jref) in enumerate((("L", "10k", "U7", "J3"), ("R", "200k", "U8", "J10")), 1):
    m.part(uref, "MAX98357AETE+T", "TQFN-16-1EP_3x3mm",
           {"1": "I2S_DATA", "2": "GND", "3": "GND", "4": f"AMP{side}_SD", "7": "+5V_AMP", "8": "+5V_AMP", "9": f"AMP{side}_OUTP",
            "10": f"AMP{side}_OUTN", "11": "GND", "14": "I2S_LRCLK", "15": "GND", "16": "I2S_BCLK", "17": "GND"},
           "C910544", note=f"{'left' if side == 'L' else 'right'} speaker")
    m.res(rsd, "AMP_EN", f"AMP{side}_SD", note=f"selects the {'left' if side == 'L' else 'right'} channel")
    m.cap("100nF", "+5V_AMP", "GND")
    m.cap("10uF", "+5V_AMP", "GND")
    m.part(f"FB{2 * k - 1}", "MPZ2012S601AT000", "L_0805", {"1": f"AMP{side}_OUTP", "2": f"SPK{side}_P"}, "C21519", note="rated 2 A; 3 W into 4 ohm is about 0.9 A")
    m.part(f"FB{2 * k}", "MPZ2012S601AT000", "L_0805", {"1": f"AMP{side}_OUTN", "2": f"SPK{side}_N"}, "C21519", note="rated 2 A; 3 W into 4 ohm is about 0.9 A")
    m.cap("220pF", f"SPK{side}_P", "GND")
    m.cap("220pF", f"SPK{side}_N", "GND")
    # The right terminal is turned round so that its wires come in from the middle of the case.
    m.part(jref, f"KF128-2.54-2P speaker {side}", "TerminalBlock_1x02_P2.54mm",
           {"1": f"SPK{side}_P", "2": f"SPK{side}_N"} if side == "L" else {"1": f"SPK{side}_N", "2": f"SPK{side}_P"},
           "C474920", assembly=HAND)

m.section("Connectors and test pads")
m.part("J4", "NFC reader 1x4", "PinHeader_1x04_P2.54mm", {"1": "GND", "2": "VSYS_SW", "3": "I2C_SDA", "4": "I2C_SCL"}, assembly=HAND)
m.part("J5", "Card switch 1x2", "PinHeader_1x02_P2.54mm", {"1": "CARD_SW", "2": "GND"}, assembly=HAND)
m.part("J6", "Spare pins 1x6", "PinHeader_1x06_P2.54mm",
       {"1": "+3V3", "2": "GND", "4": "CHG_OFF", "5": "TXD0", "6": "RXD0"}, assembly="Not fitted")
for i, (n, lab) in enumerate((("VBAT", "BAT"), ("VSYS", "SYS"), ("+3V3", "3V3"), ("+5V_AMP", "5V"), ("GND", "GND")), 1):
    m.part(f"TP{i}", lab, "TestPoint_Pad_D1.5mm", {"1": n}, assembly="Test pad")

# =============================================================================================
# CONTROL BOARD (everything through-hole, soldered by hand in the jig)
# =============================================================================================
CONTROL = Board("control", "Control board")
c = CONTROL

c.section("Ribbon to the main board")
c.part("J1", "2x7 shrouded box header, 2.54 mm", "IDC-Header_2x07_P2.54mm_Vertical", RIBBON_NETS, assembly=HAND)

c.section("Screen")
# Five pads, so a 4-pin module (GND VDD SCL SDA) or one with a reset pin can both be wired.
c.part("J2", '2.42" SSD1309 I2C OLED header', "PinHeader_1x05_P2.54mm",
       {"1": "GND", "2": "+3V3_SW", "3": "I2C_SCL", "4": "I2C_SDA", "5": "OLED_RES"}, assembly=HAND,
       note="a 4-pin module uses pads 1 to 4; pad 5 stays empty")
c.part("C1", "100nF", "C_Disc_P2.5mm", {"1": "+3V3_SW", "2": "GND"}, assembly=HAND, note="screen supply")
c.part("C2", "10uF", "CP_Radial_D5.0mm_P2.0mm", {"1": "+3V3_SW", "2": "GND"}, assembly=HAND,
       note="screen supply at the end of the cable")
c.part("C3", "100nF", "C_Disc_P2.5mm", {"1": "OLED_RES", "2": "GND"}, assembly=HAND,
       note="with the 10 k on the main board, gives a reset pulse at power-on")

c.section("Controls")
c.part("ENC1", "EC11 encoder with switch", "RotaryEncoder_Alps_EC11E-Switch_Vertical",
       {"A": "ENC_A", "B": "ENC_B", "C": "GND", "S1": "ENC_SW", "S2": "GND", "MP": "GND"}, assembly=HAND)
for ref, n, label in (("SW1", "BTN_PREV", "previous"), ("SW2", "BTN_NEXT", "next"), ("SW3", "BTN_PLAY", "play/pause"),
                      ("SW4", "BTN_STOP", "stop")):
    c.part(ref, "12 mm tactile switch", "SW_PUSH-12mm", {"1": n, "2": "GND"}, assembly=HAND, note=label)
c.part("TP1", "spare ribbon wire", "TestPoint_Pad_D1.5mm", {"1": "RIB_SPARE"}, assembly="Test pad")


# ---------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------
# nets that are meant to end on one pad
SINGLE_OK = {"main": {"IO40", "TXD0", "RXD0"}, "control": set()}


def check() -> list[str]:
    problems = []
    for board in (MAIN, CONTROL):
        for n, pins in board.nets().items():
            if len(pins) < 2 and n not in SINGLE_OK[board.name]:
                problems.append(f"{board.name}: net {n} has only one connection ({pins[0]})")
    mj = next(p for p in MAIN.parts if p["ref"] == "J1")["nets"]
    cj = next(p for p in CONTROL.parts if p["ref"] == "J1")["nets"]
    if mj != cj:
        problems.append("ribbon pin-out differs between the boards")
    if len(RIBBON) != 14:
        problems.append("ribbon is not 14-way")
    gpios = [g for g, _ in ESP.values() if g]
    if len(gpios) != len(set(gpios)):
        problems.append("a GPIO is assigned twice")
    for n in set(RIBBON.values()) - {"GND"}:   # every ribbon signal must go somewhere on both boards
        for board in (MAIN, CONTROL):
            if len(board.nets().get(n, [])) < 2:
                problems.append(f"{board.name}: ribbon signal {n} goes nowhere")
    main_nets = MAIN.nets()
    for pin, (gpio, n) in ESP.items():         # every used GPIO reaches something other than the module
        if gpio and len(main_nets[n]) < 2 and n not in SINGLE_OK["main"]:
            problems.append(f"main: GPIO{gpio} ({n}) is not connected to anything")
    return problems


def markdown() -> str:
    out = ["# v2 circuit, two boards", "",
           "Generated by `tools/circuit.py`; edit that file, not this one. Connections only: the boards are not",
           "drawn yet. Not reviewed by anyone else and not built.", "",
           "## Ribbon cable (14-way, 2 x 7, pin 1 at the red stripe)", "",
           "| Pin | Signal | Pin | Signal |", "| --- | --- | --- | --- |"]
    for i in range(1, 15, 2):
        out.append(f"| {i} | {RIBBON[i]} | {i + 1} | {RIBBON[i + 1]} |")
    out += ["", "## Processor pins", "", "| GPIO | Signal | Module pin |", "| --- | --- | --- |"]
    for pin, (gpio, n) in sorted(ESP.items(), key=lambda kv: (not kv[1][0].isdigit(), int(kv[1][0]) if kv[1][0].isdigit() else 0)):
        if gpio:
            out.append(f"| {gpio} | {n} | {pin} |")
    for board in (MAIN, CONTROL):
        out += ["", f"## {board.title}: parts", ""]
        group = None
        for p in board.parts:
            if p["group"] != group:
                group = p["group"]
                out += ["", f"### {group}", "", "| Ref | Part | Connections | LCSC | Note |", "| --- | --- | --- | --- | --- |"]
            conns = ", ".join(f"{pin}={n}" for pin, n in p["nets"].items())
            lcsc = p["lcsc"] + (" (unchecked)" if p["value"] in UNCHECKED else "")
            out.append(f"| {p['ref']} | {p['value']} | {conns} | {lcsc or p['assembly']} | {p['note']} |")
        out += ["", f"## {board.title}: nets", "", "| Net | Connected pins |", "| --- | --- |"]
        for n, pins in sorted(board.nets().items()):
            out.append(f"| {n} | {', '.join(pins)} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    problems = check()
    for board in (MAIN, CONTROL):
        print(f"{board.title}: {len(board.parts)} parts, {len(board.nets())} nets")
    for p in problems:
        print("PROBLEM:", p)
    if problems:
        sys.exit(1)
    (ROOT / "circuit-two-boards.md").write_text(markdown())
    print("checks passed; wrote circuit-two-boards.md")
