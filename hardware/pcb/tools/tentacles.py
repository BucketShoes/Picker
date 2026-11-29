"""Tentacles from the club art (hardware/art/exiles-logo-hires.jpg) in the four corners of the back, as vector shapes.

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/tentacles.py [out.kicad_pcb]
    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/tentacles.py --export-maps

Hand-editable class maps: --export-maps writes hardware/art/tentacles/<corner>.png (one flat colour per class, legend
on the right, the art's orientation = the back seen from behind) and <corner>-art.png (the art at the same size, to
compare or overlay). Recolour pieces there (bucket fill / pencil, save as PNG); when a map exists the board run uses it
instead of the automatic classification. Exporting again keeps existing maps unless given --force.

Tracing: the art's colour is turned into a smooth "how dark-purple is this" value (projected between the background
purple and the tentacle purple, lightly blurred against JPEG noise, upsampled 4x bicubic), and each element's edge is
contoured where that value crosses half-way, with sub-pixel interpolation (marching squares), then simplified. So edges
move by fractions of a pixel instead of snapping to the pixel grid.

Elements of each tentacle (the art's frame cuts them; those ends go to the board edge):
  body     the dark purple, minus the sucker pads
  pads     the dark dot inside each sucker ring
  rings    the light sucker rings (light shapes fully enclosed by dark)
  stripes  the fine light dashes along the bare arms: small enclosed light shapes with no pad, well away from any
           padded sucker, extended along their fainter part and widened to ~0.3 mm (the pour's minimum is 0.25)
  ridge    light lines inside the silhouette: the ridge between the top and the underside (one shape each)
  edge     light lines that are really where an arm passes in front of itself (OUTLINE_PIECES): part of the outline
  outline_silk, ridge_silk   SILK-wide silk options: a band inside the silhouette plus the edge pieces' centre lines;
           the ridge pieces' centre lines

On the board (the chosen style): the GND pour is kept out of each tentacle's silhouette (a rule area), and the art
inside is drawn directly as no-net polygons, not pour, so fine detail survives (down to what's cosmetically possible):
  rings     B.Cu + B.Mask opening: bare HASL rings
  stripes   B.Cu under mask (widened to ~0.11 mm, JLC's finest copper)
  ridge     B.Cu under mask
  pads      B.Mask opening, no copper: bare FR4 discs
  outline   B.Silkscreen, SILK wide
  body      nothing: bare board under the mask (the dark of the art)
Spares, on layers that aren't made: User.1 body, Eco1.User ridge as a silk centre line.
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
SILK = 0.16                        # mm: silk line width for the outline and ridge options (JLC minimum ~0.15)
STRIPE = 0.02                      # mm each side the stripes are widened by (art ~0.07 wide -> ~0.11, over JLC's ~0.1 copper)
STRIPE_AWAY = 3.0                  # mm: a stripe is at least this far from any sucker with a pad (small suckers aren't)
STRIPE_AREA = 0.12                 # mm2: an enclosed light shape smaller than this, with no pad, is a stripe
MARK = 0.7                         # sharp darkness below this, well inside the dark = a light mark (stripe)
CLOSE = 5                          # art px: lines narrower than ~2x this are closed up for the silhouette
SIMPLIFY = 0.35                    # work px (~6 um): contour simplification tolerance
MIN_LOOP = 0.02                    # mm2: drop loops (islands, holes) smaller than this: JPEG specks (automatic
                                    # classification only; a hand-painted map is traced as painted)
POUR_CLEAR = 0.25                  # mm: the GND pour's clearance (only checked against the zone, as a reminder)
ART_INSET = 0.01                   # mm: the art's copper stops this far inside the silhouette (rounds up to one work px)
DARK, LIGHT = np.array([96, 0, 96]), np.array([144, 32, 144])   # tentacle and background purple in the art
mm = pcbnew.FromMM

# corner (as seen from behind) -> art crop (u0, u1, v0, v1): each holds one tentacle
PIECES = {"top-left": (FL, 420, FT, 420), "top-right": (690, FR, FT, 420),
          "bottom-left": (FL, 420, 690, FB), "bottom-right": (690, FR, 760, FB)}
# light lines inside the silhouette that are really where the arm passes in front of itself, not ridge: they join the
# outline. Given as board-mm points (from the board origin) lying on the piece.
OUTLINE_PIECES = {"bottom-left": [(38.89, 72.57), (37.49, 78.08)]}


def to_board(corner, u, v):
    """art pixel -> board mm (KiCad coords). Seen from behind, the back is mirrored: its left is the board's +x side."""
    y = OY + (v - FT) * SCALE if corner.startswith("top") else OY + H - (FB - v) * SCALE
    x = OX + W - (u - FL) * SCALE if corner.endswith("left") else OX + (FR - u) * SCALE
    return x, y


# ---- raster stage: a smooth darkness field and the element masks, at UP x the art's resolution --------------------
def darkness(u0, u1, v0, v1, blur=0.8):
    a = np.asarray(Image.open(ART).convert("RGB").crop((u0, v0, u1, v1))).astype(float)
    d = LIGHT - DARK
    t = ((a - DARK) @ d) / (d @ d)                          # 0 = tentacle purple, 1 = background purple
    perp = np.linalg.norm(a - DARK - t[..., None] * d, axis=2)
    # black frame/outline (and its anti-aliased edge, which lies beyond the tentacle purple) and white: not tentacle
    t = np.where((perp > 60) | (t < -0.25), 1.0, np.clip(t, 0, 1))
    im = Image.fromarray(((1 - t) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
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


def components(m):
    """Connected pieces of a mask (4-connected), each as its own mask."""
    a = np.where(m, 255, 0).astype(np.uint8); out = []
    ys, xs = np.nonzero(a == 255)
    while ys.size:
        # (a copy: flood fill silently does nothing on an image made straight from a numpy array)
        p = Image.fromarray(a).copy(); ImageDraw.floodfill(p, (int(xs[0]), int(ys[0])), 128); b = np.asarray(p)
        out.append(b == 128); a = np.where(b == 128, 0, b).astype(np.uint8); ys, xs = np.nonzero(a == 255)
    return out


def skeleton(m):
    """Zhang-Suen thinning: the one-pixel centre line of a mask."""
    a = np.pad(m.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            P = [np.roll(np.roll(a, -dy, 0), -dx, 1) for dy, dx in
                 ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]   # P2..P9
            B = sum(P); A = sum(((P[i] == 0) & (P[(i + 1) % 8] == 1)) for i in range(8))
            c = (P[0] * P[2] * P[4] == 0) & (P[2] * P[4] * P[6] == 0) if step == 0 else                 (P[0] * P[2] * P[6] == 0) & (P[0] * P[4] * P[6] == 0)
            rm = (a == 1) & (B >= 2) & (B <= 6) & (A == 1) & c
            if rm.any():
                a[rm] = 0; changed = True
        if not changed:
            return a[1:-1, 1:-1].astype(bool)


def reach(seed, allowed):
    """The parts of `allowed` connected (4-way) to `seed`."""
    r = seed & allowed
    while True:
        g = r.copy()
        for _ in range(16):
            g[1:] |= g[:-1]; g[:-1] |= g[1:]; g[:, 1:] |= g[:, :-1]; g[:, :-1] |= g[:, 1:]
            g &= allowed
        if (g == r).all():
            return r
        r = g


def thin(m, width_px):
    """A mask redrawn as its centre line at a fixed width."""
    return grow(skeleton(m), max(1, round(width_px / 2))) & grow(m, max(1, round(width_px / 2))) if m.any() else m


def auto_classes(corner):
    """The art's own classification of each work pixel: body, pads, rings, stripes, ridge, edge (masks)."""
    u0, u1, v0, v1 = PIECES[corner]
    dk = darkness(u0, u1, v0, v1)
    on = board_mask(corner, u0, v0, dk.shape, 0.5)
    dark0 = (dk > 0.5) & on
    dark0 = grow(grow(dark0, -UP), UP) & dark0               # slivers under 2 art px (skull-edge anti-aliasing) out
    # stripes: the art's fine light dashes. The smooth field only sees their centres, as small light ovals enclosed by
    # dark (like a sucker ring, but with no dark pad inside). Each is extended along the fainter part of the dash (an
    # unblurred field) and widened to a width the pour can fill.
    sharp = darkness(u0, u1, v0, v1, blur=0)
    rings0 = ~dark0 & ~outside(~dark0) & on
    info = []
    for piece in components(rings0):
        ys, xs = np.nonzero(piece)
        y0_, y1_, x0_, x1_ = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        has_pad = (fill_holes(piece[y0_:y1_, x0_:x1_]) & dark0[y0_:y1_, x0_:x1_]).any()
        info.append((piece, xs.mean(), ys.mean(), len(ys) * (SCALE / UP) ** 2, has_pad))
    padded = [(x, y) for _, x, y, _, pad in info if pad]
    core = np.zeros_like(rings0)
    for piece, x, y, area_mm, pad in info:                   # dashes sit on the bare arm, away from the sucker rows
        far = min((np.hypot(x - px, y - py) for px, py in padded), default=1e9) * SCALE / UP > STRIPE_AWAY
        if not pad and area_mm < STRIPE_AREA and far:
            core |= piece
    faint = (sharp < MARK) & dark0 & grow(core, 2 * UP)
    stripes = grow(core | faint, round(STRIPE / SCALE * UP)) & (dark0 | core) if core.any() else core
    dark = dark0 & ~stripes
    rings = ~dark & ~outside(~dark) & on & ~stripes          # light, fully enclosed by dark
    ringfill = fill_holes(rings)
    pads = dark & ringfill
    body = dark & ~pads
    sil = grow(grow(dark0 | ringfill, CLOSE * UP), -CLOSE * UP) & on   # lines closed up; open curls stay open
    sil = grow(grow(sil, -UP), UP) & on                      # specks (anti-aliasing left at the skull's edge) out
    lines = sil & ~dark0 & ~ringfill & ~stripes
    ridge, edge = np.zeros_like(lines), np.zeros_like(lines)
    jj, ii = np.mgrid[0:lines.shape[0], 0:lines.shape[1]]
    bx, by = to_board(corner, u0 + (ii + 0.5) / UP, v0 + (jj + 0.5) / UP)
    for piece in components(lines):
        pts = OUTLINE_PIECES.get(corner, [])
        near = any(np.min(np.hypot(bx[piece] - OX - x, by[piece] - OY - y)) < 0.3 for x, y in pts)
        if near:
            edge |= piece
        else:
            ridge |= piece
    return {"body": body, "pads": pads, "rings": rings, "stripes": stripes, "ridge": ridge, "edge": edge}


# ---- hand-editable class maps (hardware/art/tentacles/<corner>.png) ---------------------------------------------------
# One flat colour per class, at the work resolution (UP x the art), the art's orientation (= the back seen from
# behind). If a map exists, it replaces the automatic classification for that corner. A legend strip of LEGEND px on
# the right is ignored when reading; every pixel snaps to the nearest class colour.
MAPS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "art", "tentacles")
CLASSES = [("background", (255, 255, 255)), ("body", (70, 30, 100)), ("ridge", (0, 190, 80)),
           ("edge", (230, 30, 30)), ("stripes", (255, 0, 200)), ("rings", (0, 190, 255)), ("pads", (255, 200, 0))]
LEGEND = 260


def map_path(corner):
    return os.path.join(MAPS, f"{corner}.png")


def read_map(corner, shape):
    a = np.asarray(Image.open(map_path(corner)).convert("RGB")).astype(int)[:shape[0], :shape[1]]
    pal = np.array([c for _, c in CLASSES])
    idx = np.argmin(((a[:, :, None, :] - pal[None, None]) ** 2).sum(-1), axis=2)
    return {name: idx == i for i, (name, _) in enumerate(CLASSES) if name != "background"}


def export_maps():
    from PIL import ImageFont
    os.makedirs(MAPS, exist_ok=True)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except Exception:
        font = None
    for corner, (u0, u1, v0, v1) in PIECES.items():
        if os.path.exists(map_path(corner)) and "--force" not in sys.argv:
            print("kept (exists; --force to overwrite)", map_path(corner)); continue
        cls = auto_classes(corner)
        h, w = next(iter(cls.values())).shape
        img = Image.new("RGB", (w + LEGEND, h), (255, 255, 255))
        for name, col in CLASSES[1:]:                        # later classes paint over earlier ones
            m = np.asarray(Image.fromarray(np.where(cls[name], 255, 0).astype(np.uint8))
                           .filter(ImageFilter.GaussianBlur(1.0))) > 127     # the same smoothing the tracer uses
            img.paste(Image.new("RGB", (w, h), col), (0, 0), Image.fromarray(np.where(m, 255, 0).astype(np.uint8)))
        d = ImageDraw.Draw(img)
        d.rectangle((w, 0, w + LEGEND, h), fill=(235, 235, 235))
        for i, (name, col) in enumerate(CLASSES):
            y = 20 + i * 70
            d.rectangle((w + 20, y, w + 80, y + 50), fill=col, outline=(0, 0, 0))
            d.text((w + 95, y + 12), name, fill=(0, 0, 0), font=font)
        img.save(map_path(corner))
        art = Image.open(ART).convert("RGB").crop((u0, v0, u1, v1)).resize((w, h), Image.LANCZOS)
        art.save(os.path.join(MAPS, f"{corner}-art.png"))
        print("wrote", map_path(corner), img.size)


def elements(corner):
    u0, u1, v0, v1 = PIECES[corner]
    shape = ((v1 - v0) * UP, (u1 - u0) * UP)
    on = board_mask(corner, u0, v0, shape, 0.5)
    cls = read_map(corner, shape) if os.path.exists(map_path(corner)) else auto_classes(corner)
    cls = {k: m & on for k, m in cls.items()}
    body, pads, rings, stripes, ridge, edge = (cls[k] for k in ("body", "pads", "rings", "stripes", "ridge", "edge"))
    sil = body | pads | rings | stripes | ridge | edge
    sw = SILK / SCALE * UP
    # (not along the board edge, where the art's frame cuts the arms: it stops just short of it)
    outline = ((sil & ~grow(sil, -round(sw))) & board_mask(corner, u0, v0, sil.shape, 0.5 + SILK + 0.1)) | thin(edge, sw)
    inner = grow(sil, -int(np.ceil(ART_INSET / SCALE * UP)))
    rings, stripes, ridge = rings & inner, stripes & inner, ridge & inner
    # the outline is also copper on GND, so the pour (GND) runs right up to it; art copper touching it joins GND too
    gnd = reach(outline, rings | stripes | ridge | outline)
    # traced as one shape (so its pieces can't come apart in the smoothing), reaching 2 px past the silhouette into
    # the pour so it always overlaps it
    gnd_cu = gnd | (grow(outline, 2) & ~sil)
    return {"body": body, "pads": pads, "edge": edge, "gnd_cu": gnd_cu,
            "rings": rings & ~gnd, "stripes": stripes & ~gnd, "ridge": ridge & ~gnd,
            "ridge_silk": thin(ridge, sw), "outline_silk": outline, "dark": body | pads,
            # mask openings stop where the outline silk starts, so the outline runs on unbroken past edge suckers
            "pads_mask": pads & ~outline, "rings_mask": rings & ~outline, "silhouette": sil}, (u0, v0)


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


def polygons(m, min_loop=MIN_LOOP):
    """Mask -> [(outer, [holes])] in work px."""
    small = min_loop / (SCALE / UP) ** 2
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


def vectors(corner):
    """{element: [(outer, holes)]} in board mm (KiCad coordinates)."""
    els, (u0, v0) = elements(corner)
    conv = lambda l: [to_board(corner, u0 + x / UP, v0 + y / UP) for x, y in l]
    ml = 0 if os.path.exists(map_path(corner)) else MIN_LOOP
    return {name: [(conv(o), [conv(h) for h in hs]) for o, hs in polygons(m, ml)] for name, m in els.items()}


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


def shapes(b, polys, layer, net=None):
    out = []
    for p in polys:
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetLayer(layer); s.SetPolyShape(poly_set([p])); s.SetFilled(True); s.SetWidth(0)
        if net:
            s.SetNet(net)
        out.append(s)
    return out


def other_copper(b, net):
    """Every non-`net` copper item on B.Cu, grown by POUR_CLEAR: what the GND art must stay clear of."""
    s = pcbnew.SHAPE_POLY_SET()
    items = [t for t in b.GetTracks()] + [p for f in b.GetFootprints() for p in f.Pads()]
    for it in items:
        if it.IsOnLayer(pcbnew.B_Cu) and it.GetNetCode() != net.GetNetCode():
            it.TransformShapeToPolygon(s, pcbnew.B_Cu, mm(POUR_CLEAR), mm(0.005), pcbnew.ERROR_OUTSIDE)
    s.Simplify()
    return s


def gnd_shapes(b, polys, net, others):
    """GND copper with the other nets' copper (grown by the clearance) cut out, so it never shorts them."""
    ps = poly_set(polys)
    ps.Simplify()
    ps.BooleanSubtract(others)
    out = []
    for i in range(ps.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET()
        one.AddOutline(ps.Outline(i))
        for j in range(ps.HoleCount(i)):
            one.AddHole(ps.Hole(i, j))
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetLayer(pcbnew.B_Cu); s.SetPolyShape(one); s.SetFilled(True); s.SetWidth(0); s.SetNet(net)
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
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname().endswith("GND") and z.GetLocalClearance() is not None                 and abs(pcbnew.ToMM(z.GetLocalClearance()) - POUR_CLEAR) > 1e-6:
            print(f"warning: GND zone clearance {pcbnew.ToMM(z.GetLocalClearance())} mm, POUR_CLEAR {POUR_CLEAR} mm")
    for it in list(b.GetDrawings()) + list(b.Zones()):       # previous run (group.GetItems() fails on zones)
        g = it.GetParentGroup()
        if g and g.GetName().startswith("Tentacle"):
            b.RemoveNative(it)
    for g in list(b.Groups()):
        if g.GetName().startswith("Tentacle"):
            b.RemoveNative(g)
    gnd = b.FindNet("/GND")
    others = other_copper(b, gnd)
    for corner in PIECES:
        v = vectors(corner); n = 0
        n += group(b, f"Tentacle {corner} silhouette cut from the pour B.Cu", keepout(b, v["silhouette"]))
        for el, lay in (("rings", pcbnew.B_Cu), ("rings_mask", pcbnew.B_Mask), ("stripes", pcbnew.B_Cu), ("ridge", pcbnew.B_Cu),
                        ("pads_mask", pcbnew.B_Mask), ("outline_silk", pcbnew.B_SilkS)):
            n += group(b, f"Tentacle {corner} {el} {pcbnew.LayerName(lay)}", shapes(b, v[el], lay))
        n += group(b, f"Tentacle {corner} gnd_cu B.Cu (GND: outline and art touching it)",
                   gnd_shapes(b, v["gnd_cu"], gnd, others))
        for el, lay in (("body", pcbnew.User_1), ("ridge_silk", pcbnew.Eco1_User)):
            n += group(b, f"Tentacle {corner} {el} {pcbnew.LayerName(lay)} (spare)", shapes(b, v[el], lay))
        print(f"{corner}: {n} items; " + ", ".join(f"{k} {len(p)}" for k, p in v.items()))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else PCB, b)

if __name__ == "__main__":
    if "--export-maps" in sys.argv:
        export_maps()
    else:
        main()
