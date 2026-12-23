"""Ground vias for the main board: one beside every ground pad, and a grid of them to join the pours.

Used by generate_main_board.py (before routing) and autoroute.py (after routing). A via is only
added where it keeps the clearance to every pad, track, via, hole and board edge.
"""
import math

import pcbnew
from pcbnew import FromMM, VECTOR2I_MM

VIA_D, VIA_DRILL = 0.6, 0.3
CLEAR = 0.17        # copper to copper
HOLE_CLEAR = 0.27   # copper to an unplated hole, and hole to hole
EDGE = 0.35


def mm(v):
    return v / 1e6


def _seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


class Finder:
    def __init__(self, board, net="GND", clear=CLEAR):
        self.board, self.net, self.clear = board, net, clear
        self.pads, self.segs, self.vias, self.keep = [], [], [], []
        for fp in board.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                self.pads.append((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()), p.GetNetname(),
                                  mm(p.GetDrillSize().x), mm(p.GetPosition().x), mm(p.GetPosition().y), p.GetNumber(),
                                  p.IsOnCopperLayer()))
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                self.vias.append((mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)), t.GetNetname()))
            else:
                s, e = t.GetStart(), t.GetEnd()
                self.segs.append((mm(s.x), mm(s.y), mm(e.x), mm(e.y), mm(t.GetWidth()), t.GetNetname(), t.GetLayer()))
        for z in list(board.Zones()) + [z for fp in board.GetFootprints() for z in fp.Zones()]:
            if z.GetIsRuleArea():
                bb = z.GetBoundingBox()
                self.keep.append((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())))
        bb = board.GetBoardEdgesBoundingBox()
        self.edge = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))

    def free(self, x, y, in_pad_ok=False):
        r = VIA_D / 2
        x1, y1, x2, y2 = self.edge
        if not (x1 + EDGE + r < x < x2 - EDGE - r and y1 + EDGE + r < y < y2 - EDGE - r):
            return False
        for a, b, c, d in self.keep:
            if a - r - 0.1 < x < c + r + 0.1 and b - r - 0.1 < y < d + r + 0.1:
                return False
        for a, b, c, d, n, drill, px, py, num, cu in self.pads:
            gap = math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d)) - r
            if drill and math.hypot(px - x, py - y) < drill / 2 + VIA_DRILL / 2 + HOLE_CLEAR + 0.05:
                return False
            if drill and not n and math.hypot(px - x, py - y) < drill / 2 + r + HOLE_CLEAR:
                return False
            if not cu:
                continue
            if n == self.net:
                if not in_pad_ok and gap < 0.05:   # beside a pad, not in it: solder would run down the hole
                    return False
            elif gap < (HOLE_CLEAR if drill and not n else self.clear):
                return False
        for a, b, c, d, w, n, _ in self.segs:
            if n != self.net and _seg_dist(x, y, a, b, c, d) < w / 2 + r + self.clear:
                return False
        for a, b, w, n in self.vias:
            if math.hypot(a - x, b - y) < (w / 2 + r + self.clear if n != self.net else VIA_DRILL + 0.4):
                return False
        return True

    def stub_free(self, x1, y1, x2, y2, w):
        for k in range(11):
            x, y = x1 + (x2 - x1) * k / 10, y1 + (y2 - y1) * k / 10
            for a, b, c, d, n, drill, *_ in self.pads:
                if n != self.net and math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d)) < w / 2 + self.clear:
                    return False
            for a, b, c, d, sw, n, layer in self.segs:
                if n != self.net and layer == pcbnew.F_Cu and _seg_dist(x, y, a, b, c, d) < sw / 2 + w / 2 + self.clear:
                    return False
            for a, b, vw, n in self.vias:
                if n != self.net and math.hypot(a - x, b - y) < vw / 2 + w / 2 + self.clear:
                    return False
        return True

    def add_via(self, x, y, locked=True):
        v = pcbnew.PCB_VIA(self.board)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetPosition(VECTOR2I_MM(x, y))
        v.SetWidth(FromMM(VIA_D))
        v.SetDrill(FromMM(VIA_DRILL))
        v.SetNet(self.board.FindNet(self.net))
        v.SetLocked(locked)
        self.board.Add(v)
        self.vias.append((x, y, VIA_D, self.net))

    def add_stub(self, x1, y1, x2, y2, w):
        t = pcbnew.PCB_TRACK(self.board)
        t.SetStart(VECTOR2I_MM(x1, y1))
        t.SetEnd(VECTOR2I_MM(x2, y2))
        t.SetWidth(FromMM(w))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(self.board.FindNet(self.net))
        t.SetLocked(True)
        self.board.Add(t)
        self.segs.append((x1, y1, x2, y2, w, self.net, pcbnew.F_Cu))

    def pad_vias(self):
        """A via beside every surface-mount ground pad. Returns the pads that had no room."""
        missed = []
        for fp in self.board.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() != self.net or p.GetDrillSize().x > 0 or not p.IsOnCopperLayer():
                    continue
                px, py = mm(p.GetPosition().x), mm(p.GetPosition().y)
                bb = p.GetBoundingBox()
                hw, hh = mm(bb.GetWidth()) / 2, mm(bb.GetHeight()) / 2
                if any(n == self.net and abs(a - px) < hw + 0.4 and abs(b - py) < hh + 0.4 for a, b, _, n in self.vias):
                    continue   # already has one drawn by hand
                w = min(0.5, 2 * min(hw, hh))
                best = None
                for ring in (0.38, 0.5, 0.65, 0.85, 1.1, 1.4):
                    for i in range(24):
                        a = i * math.pi / 12
                        dx, dy = math.cos(a), math.sin(a)
                        k = min((hw + ring) / abs(dx) if abs(dx) > 1e-6 else 99, (hh + ring) / abs(dy) if abs(dy) > 1e-6 else 99)
                        x, y = px + dx * k, py + dy * k
                        if self.free(x, y) and self.stub_free(px, py, x, y, w):
                            d = math.hypot(x - px, y - py)
                            if best is None or d < best[0]:
                                best = (d, x, y)
                    if best:
                        break
                if best:
                    self.add_via(best[1], best[2])
                    self.add_stub(px, py, best[1], best[2], w)
                else:
                    missed.append(f"{fp.GetReference()}.{p.GetNumber()}")
        return missed

    def grid(self, pitch=3.0):
        """Vias on a grid wherever both pours can reach them."""
        n = 0
        x1, y1, x2, y2 = self.edge
        y = y1 + 1.0
        while y < y2:
            x = x1 + 1.0
            while x < x2:
                for ox, oy in ((0, 0), (0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6)):
                    if self.free(x + ox, y + oy) and all(math.hypot(a - x - ox, b - y - oy) > 1.6 for a, b, _, nn in self.vias if nn == self.net):
                        self.add_via(x + ox, y + oy, locked=False)
                        n += 1
                        break
                x += pitch
            y += pitch
        return n

    def join_islands(self):
        """After filling: join patches of ground pour that are still separate, with a via where a patch
        lies over ground of another group on the other side. Call again after refilling."""
        zones = {z.GetLayer(): z for z in self.board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == self.net}
        fills = {l: z.GetFilledPolysList(l) for l, z in zones.items()}
        patches = [(l, i) for l, f in fills.items() for i in range(f.OutlineCount())]
        up = {p: p for p in patches}

        def root(p):
            while up[p] != p:
                p = up[p]
            return p

        def under(layer, x, y, slack=0.0):
            v = VECTOR2I_MM(x, y)
            return [p for p in patches if p[0] == layer and fills[layer].Contains(v, p[1], FromMM(slack))]

        joints = [(a, b, 0.05) for a, b, _, n in self.vias if n == self.net]
        joints += [(p[6], p[7], min(p[2] - p[0], p[3] - p[1]) / 2 + 0.3) for p in self.pads if p[4] == self.net and p[5]]
        for x, y, slack in joints:
            touch = under(pcbnew.F_Cu, x, y, slack) + under(pcbnew.B_Cu, x, y, slack)
            for p in touch[1:]:
                up[root(p)] = root(touch[0])
        size = {}
        for l, i in patches:
            size[root((l, i))] = size.get(root((l, i)), 0) + abs(fills[l].Outline(i).Area())
        n = 0
        for l, i in sorted(patches, key=lambda p: size[root(p)]):
            other = pcbnew.B_Cu if l == pcbnew.F_Cu else pcbnew.F_Cu
            bb = fills[l].Outline(i).BBox()
            if mm(bb.GetWidth()) * mm(bb.GetHeight()) > 1500:
                continue   # the main areas; the small ones are joined to them, not the reverse
            done = False
            y = mm(bb.GetTop())
            while y < mm(bb.GetBottom()) and not done:
                x = mm(bb.GetLeft())
                while x < mm(bb.GetRight()) and not done:
                    if fills[l].Contains(VECTOR2I_MM(x, y), i):
                        for q in under(other, x, y):
                            if root(q) != root((l, i)) and self.free(x, y):
                                self.add_via(x, y, locked=False)
                                up[root((l, i))] = root(q)
                                n += 1
                                done = True
                                break
                    x += 0.2
                y += 0.2
        groups = {}
        for q in patches:
            groups.setdefault(root(q), []).append(q)
        self.fills, self.groups = fills, sorted(groups.values(), key=lambda g: sum(abs(fills[l].Outline(i).Area()) for l, i in g))
        return n, len(groups)

    def drop_unused(self):
        """After filling: take away grid vias that do not reach ground copper on both sides."""
        fills = [z.GetFilledPolysList(z.GetLayer()) for z in self.board.Zones()
                 if not z.GetIsRuleArea() and z.GetNetname() == self.net]
        gone = [t for t in self.board.GetTracks() if t.GetClass() == "PCB_VIA" and not t.IsLocked() and t.GetNetname() == self.net
                and not all(f.Contains(t.GetPosition(), -1, FromMM(0.05)) for f in fills)]
        for t in gone:
            self.board.Remove(t)
        return len(gone)
