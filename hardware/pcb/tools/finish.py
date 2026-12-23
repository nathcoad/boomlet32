"""Finish the links the autorouter left open on the main board.

For each net that is still in separate pieces, search for a path on a 0.1 mm grid on both layers. Tracks
drawn by hand (locked), pads, holes and edges are never touched. Autorouted tracks of other nets can be
crossed at a high cost: those tracks are then taken up and routed again. Ground comes last: once its grid
of vias is in and the areas are filled, join_ground() links any patch that is still separate. KiCad's rule
check has the last word.
"""
import heapq
import math
from collections import defaultdict

import pcbnew
from pcbnew import FromMM, VECTOR2I_MM

import ground

G = 0.1             # grid
CLEAR = 0.17        # copper to copper: the rule is 0.15, plus a little for the grid
HOLE = 0.27         # copper to an unplated hole, and hole to hole
VIA_D, VIA_DRILL = 0.6, 0.3
VIA_COST, RIP_COST = 12, 25


class Finish:
    def __init__(self, board, widths):
        f = ground.Finder(board)
        self.board, self.widths = board, widths    # widths: net -> list of track widths to try
        self.x0, self.y0, x2, y2 = f.edge
        self.nx, self.ny = int((x2 - self.x0) / G) + 1, int((y2 - self.y0) / G) + 1
        self.pads = [(a, b, c, d, n, drill, px, py, cu) for a, b, c, d, n, drill, px, py, _, cu in f.pads]
        self.keep = f.keep
        self.fixed, self.loose = [], []             # (x1, y1, x2, y2, w, net, layer) ; a via has layer 2
        self.kept_items = []
        for t in list(board.GetTracks()):
            m = ground.mm
            if t.GetClass() == "PCB_VIA":
                p = t.GetPosition()
                item = (m(p.x), m(p.y), m(p.x), m(p.y), m(t.GetWidth(pcbnew.F_Cu)), t.GetNetname(), 2, m(t.GetDrillValue()))
            else:
                s, e = t.GetStart(), t.GetEnd()
                item = (m(s.x), m(s.y), m(e.x), m(e.y), m(t.GetWidth()), t.GetNetname(), 0 if t.GetLayer() == pcbnew.F_Cu else 1, 0)
            (self.fixed if t.IsLocked() else self.loose).append(item)
            if not t.IsLocked():
                self.kept_items.append(t)

    def pieces(self, net):
        """Groups of the net's pads, tracks and vias that touch each other."""
        items = [("pad", p) for p in self.pads if p[4] == net and p[8]]
        items += [("seg", s) for s in self.fixed + self.loose if s[5] == net]
        up = list(range(len(items)))

        def root(i):
            while up[i] != i:
                i = up[i]
            return i

        def touch(a, b):
            (ka, a), (kb, b) = a, b
            if ka == "pad" and kb == "pad":
                return False
            if ka == "pad":
                a, b, ka, kb = b, a, kb, ka
            if kb == "pad":
                if not b[5] and a[6] == 1:
                    return False
                n = max(1, int(math.dist(a[:2], a[2:4]) / 0.05))
                e = a[4] / 2 - 0.02
                return any(b[0] - e <= a[0] + (a[2] - a[0]) * k / n <= b[2] + e and b[1] - e <= a[1] + (a[3] - a[1]) * k / n <= b[3] + e for k in range(n + 1))
            if a[6] != b[6] and 2 not in (a[6], b[6]):
                return False
            r = max(a[4], b[4]) / 2
            return any(ground._seg_dist(*p, *q[:4]) < r for p, q in ((a[:2], b), (a[2:4], b), (b[:2], a), (b[2:4], a)))

        for i in range(len(items)):
            for j in range(i):
                if root(i) != root(j) and touch(items[i], items[j]):
                    up[root(i)] = root(j)
        out = defaultdict(list)
        for i, it in enumerate(items):
            out[root(i)].append(it)
        return list(out.values())

    def cell(self, x, y):
        return round((x - self.x0) / G), round((y - self.y0) / G)

    def paint(self, grid, x1, y1, x2, y2, r, value):
        """Mark the grid cells within r of a line (or, if r is a tuple, of a rectangle)."""
        rect = isinstance(r, tuple)
        rr = r[0] if rect else r
        i1, j1 = self.cell(min(x1, x2) - rr, min(y1, y2) - rr)
        i2, j2 = self.cell(max(x1, x2) + rr, max(y1, y2) + rr)
        for j in range(max(0, j1), min(self.ny - 1, j2) + 1):
            y = self.y0 + j * G
            for i in range(max(0, i1), min(self.nx - 1, i2) + 1):
                x = self.x0 + i * G
                if rect:
                    d = math.hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2))
                else:
                    d = ground._seg_dist(x, y, x1, y1, x2, y2)
                if d < rr:
                    k = j * self.nx + i
                    if grid[k] != 1:
                        grid[k] = value

    def maps(self, net, w, numbers):
        """For each layer and for vias: 0 free, 1 blocked, n >= 2 in the way of loose net number n."""
        size = self.nx * self.ny
        m = [[0] * size for _ in range(3)]          # front, back, via
        half = (w / 2, w / 2, VIA_D / 2)
        for s in self.loose:                        # loose first, so that anything fixed overrides it
            if s[5] == net:
                continue
            for l in range(3):
                if l == 2 or s[6] in (l, 2):
                    self.paint(m[l], *s[:4], s[4] / 2 + CLEAR + half[l], numbers.get(s[5], 1))
        for s in self.fixed:
            for l in range(3):
                if s[5] != net and (l == 2 or s[6] in (l, 2)):
                    self.paint(m[l], *s[:4], s[4] / 2 + CLEAR + half[l], 1)
        for s in self.fixed + self.loose:
            if s[6] == 2 and s[5] == net:           # no second hole beside our own
                self.paint(m[2], *s[:4], s[7] / 2 + VIA_DRILL / 2 + HOLE, 1)
        for a, b, c, d, n, drill, px, py, cu in self.pads:
            for l in range(3):
                if n != net and cu and (l == 2 or l == 0 or drill):
                    self.paint(m[l], a, b, c, d, (CLEAR + half[l],), 1)
                if drill and not n:
                    self.paint(m[l], px, py, px, py, drill / 2 + HOLE + half[l], 1)
            if drill:
                self.paint(m[2], px, py, px, py, drill / 2 + VIA_DRILL / 2 + HOLE, 1)
            elif n == net:                          # no via in a pad
                self.paint(m[2], a, b, c, d, (VIA_D / 2 + 0.05,), 1)
        for a, b, c, d in self.keep:
            for l in range(3):
                self.paint(m[l], a, b, c, d, (half[l] + 0.1,), 1)
        for l in range(3):
            e = int((0.3 + half[l]) / G) + 1
            for j in range(self.ny):
                for i in list(range(e)) + list(range(self.nx - e, self.nx)):
                    m[l][j * self.nx + i] = 1
            for i in range(self.nx):
                for j in list(range(e)) + list(range(self.ny - e, self.ny)):
                    m[l][j * self.nx + i] = 1
        return m

    def cells_of(self, piece):
        out = set()
        for kind, p in piece:
            if kind == "pad":
                i, j = self.cell(p[6], p[7])
                out |= {(i, j, 0)} | ({(i, j, 1)} if p[5] else set())
            else:
                n = max(1, int(math.dist(p[:2], p[2:4]) / G))
                for k in range(n + 1):
                    i, j = self.cell(p[0] + (p[2] - p[0]) * k / n, p[1] + (p[3] - p[1]) * k / n)
                    out |= {(i, j, l) for l in ((0, 1) if p[6] == 2 else (p[6],))}
        return out

    def search(self, m, start, goal):
        nx = self.nx
        box = None
        if isinstance(goal, set):
            gi = [c[0] for c in goal]
            gj = [c[1] for c in goal]
            box = min(gi), max(gi), min(gj), max(gj)

        def h(i, j):
            return 0 if box is None else max(box[0] - i, 0, i - box[1], box[2] - j, j - box[3])

        cost = {c: 0 for c in start}
        came = {}
        heap = [(h(c[0], c[1]), 0, c) for c in start]
        heapq.heapify(heap)
        while heap:
            _, g, c = heapq.heappop(heap)
            if g > cost[c]:
                continue
            if c in goal:
                path = [c]
                while c in came:
                    c = came[c]
                    path.append(c)
                return path[::-1]
            i, j, l = c
            steps = [((i + di, j + dj, l), 1.0 if not di or not dj else 1.4142) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj]
            if m[2][j * nx + i] != 1:
                steps.append(((i, j, 1 - l), VIA_COST + (RIP_COST * 4 if m[2][j * nx + i] else 0)))
            for n, s in steps:
                if not (0 <= n[0] < nx and 0 <= n[1] < self.ny):
                    continue
                v = m[n[2]][n[1] * nx + n[0]]
                if v == 1 and (box is None or n not in goal):
                    continue
                q = g + s + (RIP_COST if v > 1 else 0)
                if q < cost.get(n, 1e18):
                    cost[n] = q
                    came[n] = c
                    heapq.heappush(heap, (q + h(n[0], n[1]), q, n))
        return None

    def lay(self, net, w, path):
        """Turn a path of cells into tracks and vias; returns them as items."""
        at = lambda c: (self.x0 + c[0] * G, self.y0 + c[1] * G)
        new, a = [], path[0]
        for k in range(1, len(path)):
            p, c = path[k - 1], path[k]
            if c[2] != p[2]:
                if a != p:
                    new.append((*at(a), *at(p), w, net, p[2], 0))
                new.append((*at(p), *at(p), VIA_D, net, 2, VIA_DRILL))
                a = c
            elif k + 1 == len(path) or path[k + 1][2] != c[2] or \
                    (path[k + 1][0] - c[0], path[k + 1][1] - c[1]) != (c[0] - p[0], c[1] - p[1]):
                if a != c:
                    new.append((*at(a), *at(c), w, net, c[2], 0))
                a = c
        return new

    def take(self, net, w, path, m, names, numbers):
        """Lay the path, taking up the loose tracks it crosses; returns the nets those belong to."""
        via_at = {(a[0], a[1]) for a, b in zip(path, path[1:]) if a[2] != b[2]}
        crossed = {m[c[2]][c[1] * self.nx + c[0]] for c in path} | {m[2][j * self.nx + i] for i, j in via_at}
        new, moved = self.lay(net, w, path), []
        for name in sorted(names[v] for v in crossed if v > 1):
            # take up only the tracks that are really in the way
            def hit(s):
                for t in new:
                    if s[6] == 2 or t[6] == 2 or s[6] == t[6]:
                        gap = s[4] / 2 + t[4] / 2 + CLEAR
                        n = max(1, int(math.dist(t[:2], t[2:4]) / 0.05))
                        if any(ground._seg_dist(t[0] + (t[2] - t[0]) * k / n, t[1] + (t[3] - t[1]) * k / n, *s[:4]) < gap for k in range(n + 1)):
                            return True
                return False
            self.loose = [s for s in self.loose if s[5] != name or not hit(s)]
            moved.append(name)
        self.loose += new
        print(f"  {net}: {w} mm, {len(path) * G:.0f} mm long" + (f", moved {[names[v] for v in sorted(crossed) if v > 1]}" if any(v > 1 for v in crossed) else ""))
        return moved

    def names(self):
        nets = sorted({p[4] for p in self.pads if p[4] and p[4] != "GND"})
        numbers = {n: i + 2 for i, n in enumerate(nets)}
        return nets, numbers, {v: k for k, v in numbers.items()}

    def join_ground(self, finder):
        """Link the smallest separate group of ground patches (from Finder.join_islands) to the others."""
        nets, numbers, names = self.names()
        own, fills = set(finder.groups[0]), finder.fills
        side = {0: pcbnew.F_Cu, 1: pcbnew.B_Cu}

        def patch(c, wanted):
            v = VECTOR2I_MM(self.x0 + c[0] * G, self.y0 + c[1] * G)
            f = fills[side[c[2]]]
            return any(f.Contains(v, i) for i in range(f.OutlineCount()) if ((side[c[2]], i) in own) == wanted)

        class Others:
            def __contains__(_, c):
                return patch(c, False)

        start = set()
        for l, i in own:
            outline = fills[l].Outline(i)     # kept in a variable: KiCad's Python loses it otherwise
            bb, layer = outline.BBox(), 0 if l == pcbnew.F_Cu else 1
            i1, j1 = self.cell(ground.mm(bb.GetLeft()), ground.mm(bb.GetTop()))
            i2, j2 = self.cell(ground.mm(bb.GetRight()), ground.mm(bb.GetBottom()))
            start |= {(a, b, layer) for a in range(i1, i2 + 1, 2) for b in range(j1, j2 + 1, 2) if patch((a, b, layer), True)}
        w = 0.25
        m = self.maps("GND", w, numbers)
        start = {c for c in start if m[c[2]][c[1] * self.nx + c[0]] == 0}
        path = self.search(m, start, Others()) if start else None
        if not path:
            return False
        moved = self.take("GND", w, path, m, names, numbers)
        return not moved or not self.run()

    def run(self, limit=60):
        nets, numbers, names = self.names()
        todo = [n for n in nets if len(self.pieces(n)) > 1]
        print("to finish:", todo)
        while todo and limit:
            limit -= 1
            net = todo.pop(0)
            parts = sorted(self.pieces(net), key=len)
            if len(parts) < 2:
                continue
            for w in self.widths(net):
                m = self.maps(net, w, numbers)
                goal = set().union(*(self.cells_of(p) for p in parts[1:]))
                path = self.search(m, self.cells_of(parts[0]), goal)
                if path:
                    break
            if not path:
                print("no path for", net)
                continue
            if len(path) < 2:
                print("already touching, left to KiCad's check:", net)
                continue
            todo += self.take(net, w, path, m, names, numbers)
            if len(parts) > 2:
                todo.insert(0, net)
        self.tidy()
        return [n for n in nets if len(self.pieces(n)) > 1]

    def tidy(self):
        """Take away stubs that lead nowhere, left behind where a track was moved."""
        again = True
        while again:
            again = False
            for s in list(self.loose):
                if s[5] == "GND":
                    continue
                before = len(self.pieces(s[5]))
                pads_before = sum(any(k == "pad" for k, _ in p) for p in self.pieces(s[5]))
                ends = [s[:2]] if s[6] == 2 else [s[:2], s[2:4]]
                free_end = False
                for e in ends:
                    near = sum(1 for o in self.loose + self.fixed if o is not s and o[5] == s[5] and (s[6] == 2 or o[6] in (2, s[6]))
                               and ground._seg_dist(*e, *o[:4]) < o[4] / 2 + (s[4] / 2 if s[6] == 2 else 0))
                    pad = any(p[4] == s[5] and p[0] <= e[0] <= p[2] and p[1] <= e[1] <= p[3] and (p[5] or s[6] != 1) for p in self.pads)
                    if not pad and near < (2 if s[6] == 2 else 1):
                        free_end = True
                if free_end:
                    self.loose.remove(s)
                    parts = self.pieces(s[5])
                    if len(parts) > before or sum(any(k == "pad" for k, _ in p) for p in parts) > pads_before:
                        self.loose.append(s)        # it was needed after all
                    else:
                        again = True

    def write(self):
        for t in self.kept_items:
            self.board.Remove(t)
        for x1, y1, x2, y2, w, net, layer, drill in self.loose:
            if layer == 2:
                v = pcbnew.PCB_VIA(self.board)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetPosition(VECTOR2I_MM(x1, y1))
                v.SetWidth(FromMM(w))
                v.SetDrill(FromMM(drill))
            else:
                v = pcbnew.PCB_TRACK(self.board)
                v.SetStart(VECTOR2I_MM(x1, y1))
                v.SetEnd(VECTOR2I_MM(x2, y2))
                v.SetWidth(FromMM(w))
                v.SetLayer((pcbnew.F_Cu, pcbnew.B_Cu)[layer])
            v.SetNet(self.board.FindNet(net))
            self.board.Add(v)
