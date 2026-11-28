"""Tentacles from the club art (hardware/art/exiles-logo-hires.jpg) in the four corners of the back, as vector shapes.

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/tentacles.py [out.kicad_pcb]

Tracing: the art's colour is turned into a smooth "how dark-purple is this" value (projected between the background
purple and the tentacle purple, lightly blurred against JPEG noise, upsampled 4x bicubic), and each element's edge is
contoured where that value crosses half-way, with sub-pixel interpolation (marching squares), then simplified. So edges
move by fractions of a pixel instead of snapping to the pixel grid.

Elements of each tentacle (the art's frame cuts them; those ends go to the board edge):
  body     the dark purple, minus the sucker pads
  pads     the dark dot inside each sucker ring
  rings    the light sucker rings (light shapes fully enclosed by dark)
  lines    the light lines inside the tentacle's silhouette that reach its edge: the ridge between the top and the
           underside, and stripes (each a single shape, so as a silk line it stays one line)
  outline  a band just inside the silhouette (the tentacle with its lines closed up and holes filled)

On the board (default): body and pads as plain copper polygons on B.Cu (no net, drawn as they are, no pour rules),
under full mask; rings and lines are the gaps between them. The copper keeps CLEAR from every via, back track and
through-hole pad (traces cross the art through small gaps) and EDGE from the board edge. The GND pour is kept out of the silhouette grown by HALO
(a rule area), so the copper art sits in a thin dark border. Every element is also on a spare layer that isn't made
(User.1 body, User.2 rings, User.3 pads, User.4 lines, B.Fab outline), to move onto B.Silkscreen / B.Mask / B.Cu.
All in groups named "Tentacle <corner> <element> <layer>"; re-running replaces them.
"""
import os
import sys
import pcbnew
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), "picker-box.kicad_pcb")
ART = os.path.join(os.path.dirname(os.path.dirname(HERE)), "art", "exiles-logo-hires.jpg")
SCALE = 0.068                      # mm per art pixel (the big tentacle comes out ~17 mm)
FL, FR, FT, FB = 35, 1046, 35, 1046   # the art's frame, inner edges (px)
OX = OY = 100.0                    # board origin in KiCad (mm)
W, H = 53.0, 82.0
RADIUS = 3.0                       # board corner radius (mm)
UP = 4                             # work at 4x the art's resolution
HALO = 0.4                         # mm of bare board (no pour) round the silhouette
CLEAR = 0.25                       # mm the art's copper keeps from vias, back tracks and through-hole pads
EDGE = 0.6                         # mm the art's copper keeps from the board edge
LINE = 0.18                        # outline band (mm)
CLOSE = 3                          # art px: lines narrower than ~2x this are closed up for the silhouette
SIMPLIFY = 0.35                    # work px (~6 um): contour simplification tolerance
MIN_LOOP = 0.02                    # mm2: drop loops (islands, holes) smaller than this: JPEG specks
DARK, LIGHT = np.array([96, 0, 96]), np.array([144, 32, 144])   # tentacle and background purple in the art
mm = pcbnew.FromMM

# corner (as seen from behind) -> art crop (u0, u1, v0, v1): each holds one tentacle
PIECES = {"top-left": (FL, 420, FT, 420), "top-right": (690, FR, FT, 420),
          "bottom-left": (FL, 420, 690, FB), "bottom-right": (690, FR, 760, FB)}


def to_board(corner, u, v):
    """art pixel -> board mm (KiCad coords). Seen from behind, the back is mirrored: its left is the board's +x side."""
    y = OY + (v - FT) * SCALE if corner.startswith("top") else OY + H - (FB - v) * SCALE
    x = OX + W - (u - FL) * SCALE if corner.endswith("left") else OX + (FR - u) * SCALE
    return x, y


# ---- raster stage: a smooth darkness field and the element masks, at UP x the art's resolution --------------------
def darkness(u0, u1, v0, v1):
    a = np.asarray(Image.open(ART).convert("RGB").crop((u0, v0, u1, v1))).astype(float)
    d = LIGHT - DARK
    t = ((a - DARK) @ d) / (d @ d)                          # 0 = tentacle purple, 1 = background purple
    perp = np.linalg.norm(a - DARK - t[..., None] * d, axis=2)
    # black frame/outline (and its anti-aliased edge, which lies beyond the tentacle purple) and white: not tentacle
    t = np.where((perp > 60) | (t < -0.25), 1.0, np.clip(t, 0, 1))
    im = Image.fromarray(((1 - t) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    im = im.resize((im.width * UP, im.height * UP), Image.BICUBIC)
    return np.asarray(im).astype(float) / 255.0             # 1 = dark (tentacle)


def board_mask(corner, u0, v0, shape, inset):
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    x, y = to_board(corner, u0 + (ii + 0.5) / UP, v0 + (jj + 0.5) / UP)
    x, y = x - OX, y - OY
    ok = (x >= inset) & (x <= W - inset) & (y >= inset) & (y <= H - inset)
    cx = np.clip(x, RADIUS, W - RADIUS); cy = np.clip(y, RADIUS, H - RADIUS)
    return ok & (np.hypot(x - cx, y - cy) <= RADIUS - inset)


def outside(free):
    """free pixels connected to the border (flood fill from a padded frame)."""
    p = Image.new("L", (free.shape[1] + 2, free.shape[0] + 2), 255)
    p.paste(Image.fromarray(np.where(free, 255, 0).astype(np.uint8)), (1, 1))
    ImageDraw.floodfill(p, (0, 0), 128)
    return np.asarray(p)[1:-1, 1:-1] == 128


def fill_holes(m):
    return m | ~outside(~m)


def grow(m, n):
    """Grow (n > 0) or shrink (n < 0) a mask by about n px with round corners: a Gaussian blur thresholded where a
    straight edge's blur falls to 2% (or rises to 98%), which is about 2.05 sigma from the edge."""
    if n == 0:
        return m
    im = Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(abs(n) / 2.05))
    a = np.asarray(im)
    return a > 5 if n > 0 else a > 250


def obstacles(b):
    """Copper the art must stay clear of on B.Cu: every via, B.Cu track and through-hole pad, as (x0, y0, x1, y1, r) in
    board mm from the board origin (a via or pad is a zero-length segment)."""
    T = pcbnew.ToMM; out = []
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition(); out.append((T(p.x) - OX, T(p.y) - OY) * 2 + (T(t.GetWidth(pcbnew.F_Cu)) / 2,))
        elif t.GetLayer() == pcbnew.B_Cu:
            s, e = t.GetStart(), t.GetEnd()
            out.append((T(s.x) - OX, T(s.y) - OY, T(e.x) - OX, T(e.y) - OY, T(t.GetWidth()) / 2))
    for pad in b.GetPads():
        if pad.IsOnLayer(pcbnew.B_Cu):
            p, sz = pad.GetPosition(), pad.GetSize(pcbnew.B_Cu)
            out.append((T(p.x) - OX, T(p.y) - OY) * 2 + (max(T(sz.x), T(sz.y)) / 2,))
    return out


def clear_of(corner, u0, v0, shape, obs):
    """Boolean array: True where the art's copper may go (CLEAR mm or more from every obstacle)."""
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    x, y = to_board(corner, u0 + (ii + 0.5) / UP, v0 + (jj + 0.5) / UP)
    x, y = x - OX, y - OY
    ok = np.ones(shape, bool)
    for x0, y0, x1, y1, r in obs:
        R = r + CLEAR
        if max(x0, x1) + R < x.min() or min(x0, x1) - R > x.max() or max(y0, y1) + R < y.min() or min(y0, y1) - R > y.max():
            continue
        dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy
        tt = np.clip(((x - x0) * dx + (y - y0) * dy) / L2, 0, 1) if L2 else 0
        ok &= np.hypot(x - (x0 + tt * dx), y - (y0 + tt * dy)) > R
    return ok


def elements(corner, obs=()):
    u0, u1, v0, v1 = PIECES[corner]
    dk = darkness(u0, u1, v0, v1)
    on = board_mask(corner, u0, v0, dk.shape, 0.5)
    dark = (dk > 0.5) & on
    rings = ~dark & ~outside(~dark) & on                     # light, fully enclosed by dark
    ringfill = fill_holes(rings)
    pads = dark & ringfill
    body = dark & ~pads
    cu_ok = board_mask(corner, u0, v0, dk.shape, EDGE) & clear_of(corner, u0, v0, dk.shape, obs)
    body_cu, pads_cu = body & cu_ok, pads & cu_ok
    sil = grow(grow(dark | ringfill, CLOSE * UP), -CLOSE * UP) & on   # lines closed up; open curls stay open
    lines = sil & ~dark & ~ringfill
    band = sil & ~grow(sil, -round(LINE / SCALE * UP))
    sil = grow(grow(sil, -UP), UP) & on                      # specks (anti-aliasing left at the skull's edge) out
    halo = grow(sil, round(HALO / SCALE * UP)) & board_mask(corner, u0, v0, dk.shape, 0.3)
    return {"body": body, "pads": pads, "body_cu": body_cu, "pads_cu": pads_cu, "rings": rings, "lines": lines, "outline": band, "silhouette": sil,
            "halo": halo}, (u0, v0)


# ---- vector stage: marching squares on a lightly smoothed mask, loops, nesting --------------------------------------
def contours(m):
    """Closed loops (lists of (x, y) work px) round the True areas of mask m, edges interpolated to sub-pixel."""
    v = np.asarray(Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))) / 255.0
    v = np.pad(v, 1)                                         # loops close at the crop edge
    Hh, Ww = v.shape
    a, b, c, d = v[:-1, :-1], v[:-1, 1:], v[1:, 1:], v[1:, :-1]
    idx = (a > .5) * 8 + (b > .5) * 4 + (c > .5) * 2 + (d > .5) * 1
    centre = (a + b + c + d) / 4 > .5
    ys, xs = np.nonzero((idx > 0) & (idx < 15))
    table = {1: [("L", "B")], 2: [("B", "R")], 3: [("L", "R")], 4: [("T", "R")], 6: [("T", "B")], 7: [("T", "L")],
             8: [("T", "L")], 9: [("T", "B")], 11: [("T", "R")], 12: [("L", "R")], 13: [("B", "R")], 14: [("L", "B")]}
    adj = {}
    def key(e, y, x):
        # horizontal edge (y, x)-(y, x+1): even ids; vertical edge (y, x)-(y+1, x): odd ids
        return {"T": (y * Ww + x) * 2, "B": ((y + 1) * Ww + x) * 2, "L": (y * Ww + x) * 2 + 1, "R": (y * Ww + x + 1) * 2 + 1}[e]
    for y, x in zip(ys.tolist(), xs.tolist()):
        k = idx[y, x]
        if k in (5, 10):
            inside_c = centre[y, x]
            segs = ([("T", "L"), ("B", "R")] if inside_c else [("T", "R"), ("L", "B")]) if k == 5 else \
                   ([("T", "R"), ("L", "B")] if inside_c else [("T", "L"), ("B", "R")])
        else:
            segs = table[k]
        for e1, e2 in segs:
            p, q = key(e1, y, x), key(e2, y, x)
            adj.setdefault(p, []).append(q); adj.setdefault(q, []).append(p)
    def point(k):
        e, k2 = k % 2, k // 2; y, x = divmod(k2, Ww)
        if e == 0:
            t = (.5 - v[y, x]) / (v[y, x + 1] - v[y, x]); return (x + t - 1, y - 1)
        t = (.5 - v[y, x]) / (v[y + 1, x] - v[y, x]); return (x - 1, y + t - 1)
    loops, seen = [], set()
    for s in adj:
        if s in seen:
            continue
        loop, prev, cur = [], None, s
        while True:
            seen.add(cur); loop.append(point(cur))
            nxt = [n for n in adj[cur] if n != prev and n not in seen] or [n for n in adj[cur] if n == s and prev is not None]
            if not nxt or nxt[0] == s:
                break
            prev, cur = cur, nxt[0]
        if len(loop) >= 6:
            loops.append(simplify(loop))
    return loops


def simplify(pts, tol=SIMPLIFY):
    """Douglas-Peucker on a closed loop (split at the point farthest from the first)."""
    P = np.array(pts)
    far = int(np.argmax(np.hypot(*(P - P[0]).T)))
    out = []
    for seq in (P[:far + 1], np.vstack([P[far:], P[:1]])):
        keep = np.zeros(len(seq), bool); keep[0] = keep[-1] = True
        stack = [(0, len(seq) - 1)]
        while stack:
            i, j = stack.pop()
            if j <= i + 1:
                continue
            seg = seq[j] - seq[i]; n = np.hypot(*seg) or 1e-9
            dd = np.abs(seg[0] * (seq[i + 1:j, 1] - seq[i, 1]) - seg[1] * (seq[i + 1:j, 0] - seq[i, 0])) / n
            k = int(np.argmax(dd))
            if dd[k] > tol:
                keep[i + 1 + k] = True; stack += [(i, i + 1 + k), (i + 1 + k, j)]
        out += [tuple(p) for p in seq[keep][:-1]]
    return out


def area(l):
    p = np.array(l); return 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])


def inside(pt, l):
    p = np.array(l); x, y = pt; x0, y0 = p[:, 0], p[:, 1]; x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    c = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-12) + x0)
    return bool(np.count_nonzero(c) % 2)


def polygons(m):
    """Mask -> [(outer, [holes])] in work px."""
    small = MIN_LOOP / (SCALE / UP) ** 2
    loops = [l for l in contours(m) if len(l) >= 3 and abs(area(l)) > small]
    bbox = [(min(p[0] for p in l), max(p[0] for p in l), min(p[1] for p in l), max(p[1] for p in l)) for l in loops]
    parents = []
    for i, l in enumerate(loops):
        pt = l[0]
        parents.append([j for j, o in enumerate(loops) if j != i and bbox[j][0] <= pt[0] <= bbox[j][1]
                        and bbox[j][2] <= pt[1] <= bbox[j][3] and inside(pt, o)])
    out = {i: (loops[i], []) for i, enc in enumerate(parents) if len(enc) % 2 == 0}
    for i, enc in enumerate(parents):
        if len(enc) % 2 == 1:
            par = min((j for j in enc if j in out), key=lambda j: abs(area(loops[j])), default=None)
            if par is not None:
                out[par][1].append(loops[i])
    return list(out.values())


def vectors(corner, obs=()):
    """{element: [(outer, holes)]} in board mm (KiCad coordinates)."""
    els, (u0, v0) = elements(corner, obs)
    conv = lambda l: [to_board(corner, u0 + x / UP, v0 + y / UP) for x, y in l]
    return {name: [(conv(o), [conv(h) for h in hs]) for o, hs in polygons(m)] for name, m in els.items()}


# ---- board stage -------------------------------------------------------------------------------------------------
def poly_set(polys):
    s = pcbnew.SHAPE_POLY_SET()
    for o, hs in polys:
        i = s.NewOutline()
        for x, y in o:
            s.Append(mm(float(x)), mm(float(y)), i)
        for h in hs:
            j = s.NewHole(i)
            for x, y in h:
                s.Append(mm(float(x)), mm(float(y)), i, j)
    return s


def shapes(b, polys, layer):
    out = []
    for p in polys:
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetLayer(layer); s.SetPolyShape(poly_set([p])); s.SetFilled(True); s.SetWidth(0)
        out.append(s)
    return out


def keepout(b, polys):
    """GND pour kept out (tracks and vias still allowed: DRC then shows where they clash with the art's copper)."""
    out = []
    for p in polys:
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetLayer(pcbnew.B_Cu)
        z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        src = poly_set([p])            # copied in: SetOutline() takes ownership of a set Python frees (crash)
        ol = z.Outline(); ol.AddOutline(src.Outline(0))
        for j in range(src.HoleCount(0)):
            ol.AddHole(src.Hole(0, j))
        out.append(z)
    return out


def group(b, name, items):
    g = pcbnew.PCB_GROUP(b); g.SetName(name); b.Add(g)
    for it in items:
        b.Add(it); g.AddItem(it)
    return len(items)


def main():
    b = pcbnew.LoadBoard(PCB)
    for it in list(b.GetDrawings()) + list(b.Zones()):       # previous run (group.GetItems() fails on zones)
        g = it.GetParentGroup()
        if g and g.GetName().startswith("Tentacle"):
            b.RemoveNative(it)
    for g in list(b.Groups()):
        if g.GetName().startswith("Tentacle"):
            b.RemoveNative(g)
    obs = obstacles(b)
    for corner in PIECES:
        v = vectors(corner, obs); n = 0
        n += group(b, f"Tentacle {corner} pour cutout B.Cu", keepout(b, v["halo"]))
        n += group(b, f"Tentacle {corner} body B.Cu", shapes(b, v["body_cu"], pcbnew.B_Cu))
        n += group(b, f"Tentacle {corner} pads B.Cu", shapes(b, v["pads_cu"], pcbnew.B_Cu))
        for el, lay in (("body", pcbnew.User_1), ("rings", pcbnew.User_2), ("pads", pcbnew.User_3),
                        ("lines", pcbnew.User_4), ("outline", pcbnew.B_Fab)):
            n += group(b, f"Tentacle {corner} {el} {pcbnew.LayerName(lay)} (spare)", shapes(b, v[el], lay))
        print(f"{corner}: {n} items; " + ", ".join(f"{k} {len(p)}" for k, p in v.items()))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(sys.argv[1] if len(sys.argv) > 1 else PCB, b)


if __name__ == "__main__":
    main()
