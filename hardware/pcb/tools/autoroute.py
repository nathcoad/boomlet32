#!/usr/bin/env python3
"""Autoroute a boomlet32 board (BOARD=file name, default the main board) with Freerouting via Specctra DSN/SES.

Run with KiCad's bundled Python (needs pcbnew) and a Java 21+ runtime:
  FREEROUTING_JAR=... JAVA=... python3 tools/autoroute.py [passes]

The routed session is read back with a small parser here because
pcbnew.ImportSpecctraSES needs the KiCad GUI context.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pcbnew
from pcbnew import FromMM, VECTOR2I_MM

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / os.environ.get("BOARD", "boomlet32-main.kicad_pcb")
WORK = ROOT / "manufacturing" / "autoroute"
WORK.mkdir(parents=True, exist_ok=True)
DSN = WORK / "clone.dsn"
SES = WORK / "clone.ses"
JAR = os.environ.get("FREEROUTING_JAR", str(ROOT / "tools" / "freerouting.jar"))
JAVA = os.environ.get("JAVA", "/opt/homebrew/opt/openjdk/bin/java")  # Freerouting 2.4 needs Java 25+
PASSES = sys.argv[1] if len(sys.argv) > 1 else "60"

# Export a copy without tracks and without the GND pours (Freerouting treats
# planes as obstacles for other nets; the pours are filled afterwards).  The
# export runs in a subprocess because pcbnew cannot load a board twice.
if SES.exists():
    SES.unlink()
# On the main board ground is not routed: every ground pad has its own via to the pours. So the router
# does not try to join them, each piece of ground gets a net name of its own in the exported copy.
export_code = '''
import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1])
if "main" in sys.argv[1]:
    items = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == "GND"]
    items += [t for t in b.GetTracks() if t.GetNetname() == "GND" and t.IsLocked()]
    for i, item in enumerate(items):
        n = pcbnew.NETINFO_ITEM(b, f"GND_{i}")
        b.Add(n)
        item.SetNet(n)
# collect everything first: after a removal KiCad's Python objects can lose their methods
gone = [t for t in b.GetTracks() if not t.IsLocked()]
gone += [z for z in b.Zones() if not z.GetIsRuleArea()]
for item in gone: b.Remove(item)
assert pcbnew.ExportSpecctraDSN(b, sys.argv[2])
'''
subprocess.run([sys.executable, "-c", export_code, str(BOARD), str(DSN)], check=True, capture_output=True)
print("exported", DSN)
board = pcbnew.LoadBoard(str(BOARD))
for t in list(board.GetTracks()):
    if not t.IsLocked():
        board.Remove(t)

# Freerouting mis-handles absolute output paths, so run inside WORK with relative names.
# The router gives the same result for the same settings, so the attempts differ in their settings,
# and they run side by side. JOBS limits how many at once.
SETTINGS = [["-mp", str(int(PASSES) + 5 * i), "-is", how, "-mt", "1"]
            for i, how in enumerate(("prioritized", "sequential", "random", "prioritized", "random", "sequential"))]
ATTEMPTS = min(int(os.environ.get("ATTEMPTS", "3")), len(SETTINGS))
JOBS = int(os.environ.get("JOBS", "3"))
best = None


def attempt_route(i):
    out = WORK / f"attempt{i}.ses"
    out.unlink(missing_ok=True)
    cmd = [JAVA, "-XX:+UseSerialGC", "-XX:ActiveProcessorCount=2", "-Djava.awt.headless=true", "-Duser.home=" + str(WORK / f"home{i}"), "--enable-final-field-mutation=ALL-UNNAMED",
           "-jar", JAR, "-de", DSN.name, "-do", out.name, "-l", "en", *SETTINGS[i]]
    res = subprocess.run(cmd, cwd=str(WORK), capture_output=True, text=True, timeout=5400)
    log = res.stdout + res.stderr
    (WORK / f"freerouting-attempt{i}.log").write_text(log)
    m = re.findall(r"final score: [\d.]+ \((\d+) unrouted", log)
    ok = out.exists() and out.stat().st_size > 0
    print(f"attempt {i}: {' '.join(SETTINGS[i])}: {m[-1] if m else '?'} unrouted{'' if ok else ', no session file saved'}")
    return (int(m[-1]) if m else 999, i, out) if ok else None


if os.environ.get("SES_ONLY"):
    # re-import an existing session without re-running the router
    best = (0, Path(os.environ["SES_ONLY"]))
else:
    with ThreadPoolExecutor(JOBS) as pool:
        done = [r for r in pool.map(attempt_route, range(ATTEMPTS)) if r]
    if done:
        n, _, out = min(done)
        best = (n, out)
if os.environ.get("ROUTE_ONLY"):
    sys.exit(0 if best else 1)
if best is None:
    sys.exit("freerouting produced no usable .ses file")
print(f"using {best[1].name} with {best[0]} unrouted")
SES.write_bytes(best[1].read_bytes())

# --- minimal Specctra session reader --------------------------------------
_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+')


def parse(text):
    stack = [[]]
    for tok in _TOK.findall(text):
        if tok == "(":
            stack.append([])
        elif tok == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(tok.strip('"'))
    return stack[0]


def walk(node, key):
    if isinstance(node, list):
        if node and node[0] == key:
            yield node
        for c in node:
            yield from walk(c, key)


tree = parse(SES.read_text())
res_nodes = list(walk(tree, "resolution"))
unit, per = res_nodes[0][1], float(res_nodes[0][2])
scale = {"um": 1e-3, "mm": 1.0, "mil": 0.0254, "inch": 25.4}[unit] / per
layers = {l.GetName() if hasattr(l, "GetName") else None: None for l in []}
layer_ids = {board.GetLayerName(i): i for i in (pcbnew.F_Cu, pcbnew.B_Cu)}
nets = {board.GetNetInfo().GetNetItem(i).GetNetname(): board.GetNetInfo().GetNetItem(i)
        for i in range(board.GetNetInfo().GetNetCount())}

n_seg = n_via = 0
for netnode in walk(tree, "net"):
    if not isinstance(netnode, list) or len(netnode) < 2 or netnode[0] != "net":
        continue
    net = nets.get(netnode[1])
    if net is None:
        continue
    for wire in walk(netnode, "wire"):
        for path in walk(wire, "path"):
            layer = layer_ids.get(path[1])
            width = max(float(path[2]) * scale, 0.15)   # the boards' minimum; the router sometimes necks below it
            coords = [float(v) for v in path[3:] if re.match(r"^-?[\d.]+$", v)]
            pts = [(coords[i] * scale, -coords[i + 1] * scale) for i in range(0, len(coords) - 1, 2)]
            for a, b in zip(pts, pts[1:]):
                seg = pcbnew.PCB_TRACK(board)
                seg.SetStart(VECTOR2I_MM(*a))
                seg.SetEnd(VECTOR2I_MM(*b))
                seg.SetWidth(FromMM(width))
                seg.SetLayer(layer)
                seg.SetNet(net)
                board.Add(seg)
                n_seg += 1
    for vianode in walk(netnode, "via"):
        m = re.search(r"_(\d+):(\d+)_um", vianode[1])
        dia, drill = (int(m.group(1)) / 1000, int(m.group(2)) / 1000) if m else (0.5, 0.3)
        via = pcbnew.PCB_VIA(board)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetPosition(VECTOR2I_MM(float(vianode[2]) * scale, -float(vianode[3]) * scale))
        via.SetWidth(FromMM(dia))
        via.SetDrill(FromMM(drill))
        via.SetNet(net)
        board.Add(via)
        n_via += 1

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ground  # noqa: E402
import finish  # noqa: E402

if "main" in BOARD.name:
    # Close what the router left open, before the ground grid takes up room.
    POWER = {"VSYS", "PROT_D", "PROT_D2", "+3V3", "+3V3_SW", "VSYS_SW", "+5V_AMP"}
    job = finish.Finish(board, lambda net: (0.5, 0.3, 0.2) if net in POWER else (0.2,))
    print("still open after finishing:", job.run() or "none")
    job.write()
    print("ground grid:", ground.Finder(board).grid(), "vias")
else:
    # The control board has only through-hole parts: a few vias tie its two ground pours together.
    print("ground links:", ground.Finder(board, clear=0.32).grid(12.0), "vias")
filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())
if "main" in BOARD.name:
    for _ in range(8):
        f = ground.Finder(board)
        joined, groups = f.join_islands()
        print(f"ground patches joined with a via: {joined}, groups left: {groups}")
        if joined:
            filler.Fill(board.Zones())
            continue
        if groups == 1:
            break
        job = finish.Finish(board, lambda net: (0.5, 0.3, 0.2) if net in POWER else (0.2,))
        if not job.join_ground(f):
            print("a ground patch could not be joined")
        job.write()
        filler.Fill(board.Zones())
    print("unused grid vias removed:", ground.Finder(board).drop_unused())
pcbnew.SaveBoard(str(BOARD), board)
print(f"routed board saved: {n_seg} segments, {n_via} vias")
