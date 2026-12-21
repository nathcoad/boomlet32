"""List filled GND pour fragments on the outer layers that contain no via or through-hole pad."""
import sys
import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
gnd = board.GetNetInfo().GetNetItem("GND")
code = gnd.GetNetCode()
vias = [(v.GetPosition().x, v.GetPosition().y) for v in board.GetTracks() if isinstance(v, pcbnew.PCB_VIA) and v.GetNetCode() == code]
tht = []
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetCode() == code and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            tht.append((pad.GetPosition().x, pad.GetPosition().y))
anchors = vias + tht
for z in board.Zones():
    if z.GetNetCode() != code:
        continue
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(layer):
            continue
        polys = z.GetFilledPolysList(layer)
        for i in range(polys.OutlineCount()):
            ol = polys.Outline(i)
            bb = ol.BBox()
            hit = any(bb.Contains(pcbnew.VECTOR2I(x, y)) and polys.Contains(pcbnew.VECTOR2I(x, y), i) for x, y in anchors)
            if not hit:
                print(f"{z.GetZoneName()} {board.GetLayerName(layer)} fragment without via/THT: "
                      f"x {bb.GetX()/1e6:.1f}..{(bb.GetX()+bb.GetWidth())/1e6:.1f} y {bb.GetY()/1e6:.1f}..{(bb.GetY()+bb.GetHeight())/1e6:.1f}")
