"""Tentacles from the club art (hardware/art/exiles-logo-hires.jpg) in the back's bottom corners, as test styles to compare
in KiCad's 3D viewer. Run with KiCad 10's Python, with the board closed in KiCad (or reload it after):

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/tentacles.py [mm_per_art_px]

Each tentacle is split into elements: body (the dark purple), suckers (the rings inside it) and outline (a 0.18 mm band
round body + suckers). As seen from behind, the art's bottom-left tentacle goes in the bottom-left corner and its
bottom-right one in the bottom-right, cut ends on the board edges as they leave the art's frame. Placed as groups named
"Tentacle <corner> <element> <layer>", so a style can be swapped by changing a group's layer (or deleting it):

  left  (as seen from behind): body = GND pour cut away (darker under the mask) + outline in B.Silkscreen
  right (as seen from behind): body = GND pour cut away + suckers as B.Mask openings (bare, plated copper)
  both: every element also on a User layer (User.1 body, User.2 outline, User.3 suckers), not fabricated: spares to move
        onto B.Silkscreen / B.Mask if another combination looks better.

Re-running removes the previous tentacle groups first.
"""
import os
import sys
import pcbnew
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), "picker-box.kicad_pcb")
ART = os.path.join(os.path.dirname(os.path.dirname(HERE)), "art", "exiles-logo-hires.jpg")
SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.068   # mm per art pixel (the big tentacle comes out ~20 mm)
FL, FR, FB = 35, 1046, 1046        # the art's frame, inner edges (px)
OX = OY = 100.0                    # board origin in KiCad (mm)
W, H = 53.0, 82.0
LINE = 0.18                        # outline band (mm)
MIN_AREA = 0.06                    # mm2: drop sucker / outline bits smaller than this (too small to make)
mm = pcbnew.FromMM

# the two tentacles: art crop (u0, u1, v0, v1) and which board corner (as seen from behind)
PIECES = {"left": (FL, 420, 690, FB), "right": (690, FR, 760, FB)}


def masks():
    a = np.asarray(Image.open(ART).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    body = Image.fromarray((((g < 40) & (r > 60) & (r < 125) & (b > 60) & (b < 130)) * 255).astype(np.uint8))
    return body.filter(ImageFilter.MedianFilter(5))


def to_board(side, u, v):
    """art pixel -> board mm (KiCad coords), mirrored because the back is seen from behind."""
    y = OY + H - (FB - v) * SCALE
    if side == "left":                       # seen from behind, left = the board's +x side
        return OX + W - (u - FL) * SCALE, y
    return OX + (FR - u) * SCALE, y


UP = 4                             # work at 4x the art's resolution (smoother edges, finer outline band)
RADIUS = 3.0                       # board corner radius (mm)


def poly_from_mask(a, side, u0, v0):
    """Boolean array (UP x art px, from art pixel u0, v0) -> polygons. Pixels are grown by 2% so ones touching only at a
    corner overlap; otherwise the merged outline touches itself there, which KiCad's polygon code can crash on."""
    sps = pcbnew.SHAPE_POLY_SET(); e = 0.02
    for y in range(a.shape[0]):
        row = a[y]; x = 0; n = len(row)
        while x < n:
            if row[x]:
                s = x
                while x < n and row[x]:
                    x += 1
                o = sps.NewOutline()
                for px, py in ((s - e, y - e), (x + e, y - e), (x + e, y + 1 + e), (s - e, y + 1 + e)):
                    bx, by = to_board(side, u0 + px / UP, v0 + py / UP)
                    sps.Append(mm(bx), mm(by), o)
            x += 1
    sps.Simplify()
    return sps


def on_board(side, u0, v0, shape, inset):
    """Boolean array: which work pixels are at least `inset` mm inside the board outline (3 mm corners)."""
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    pts = [to_board(side, u0 + (ii + 0.5) / UP, v0 + (jj + 0.5) / UP)]
    x, y = pts[0][0] - OX, pts[0][1] - OY
    ok = (x >= inset) & (x <= W - inset) & (y >= inset) & (y <= H - inset)
    cx = np.clip(x, RADIUS, W - RADIUS); cy = np.clip(y, RADIUS, H - RADIUS)
    return ok & (np.hypot(x - cx, y - cy) <= RADIUS - inset)


def drop_small(sps):
    out = pcbnew.SHAPE_POLY_SET()
    for i in range(sps.OutlineCount()):
        if sps.Outline(i).Area() / 1e12 >= MIN_AREA:
            out.AddOutline(sps.Outline(i))
            for j in range(sps.HoleCount(i)):
                out.AddHole(sps.Hole(i, j))
    return out


def shapes(b, sps, layer):
    out = []
    for i in range(sps.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(sps.Outline(i))
        for j in range(sps.HoleCount(i)):
            one.AddHole(sps.Hole(i, j))
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetLayer(layer); s.SetPolyShape(one); s.SetFilled(True); s.SetWidth(0)
        out.append(s)
    return out


def knockout(b, sps):
    """GND pour kept out of the body on B.Cu (tracks and vias may still cross)."""
    out = []
    for i in range(sps.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(sps.Outline(i))
        for j in range(sps.HoleCount(i)):
            one.AddHole(sps.Hole(i, j))
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetLayer(pcbnew.B_Cu)
        z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        # copy into the zone's own outline: SetOutline() takes ownership of a set Python later frees (crashes KiCad)
        ol = z.Outline(); ol.AddOutline(one.Outline(0))
        for j in range(one.HoleCount(0)):
            ol.AddHole(one.Hole(0, j))
        out.append(z)
    return out


def group(b, name, items):
    g = pcbnew.PCB_GROUP(b); g.SetName(name)
    b.Add(g)
    for it in items:
        b.Add(it); g.AddItem(it)
    return len(items)


def main():
    b = pcbnew.LoadBoard(PCB)
    for g in list(b.Groups()):
        if g.GetName().startswith("Tentacle"):
            for it in list(g.GetItems()):
                b.Remove(it)
            b.Remove(g)
    body_img = masks()
    band = 2 * round(LINE / (SCALE / UP)) + 1          # MinFilter size for the outline band
    for side, (u0, u1, v0, v1) in PIECES.items():
        bm = body_img.crop((u0, v0, u1, v1))
        p = Image.new("L", (bm.width + 2, bm.height + 2), 0); p.paste(bm, (1, 1))
        ImageDraw.floodfill(p, (0, 0), 128)
        fm = Image.fromarray(np.where(np.asarray(p)[1:-1, 1:-1] == 128, 0, 255).astype(np.uint8))
        size = (bm.width * UP, bm.height * UP)
        bm, fm = (m.resize(size, Image.BICUBIC).point(lambda v: 255 if v > 127 else 0) for m in (bm, fm))
        body_a, filled_a = np.asarray(bm) > 0, np.asarray(fm) > 0
        # the band just inside the body's edges: its outer edge and round the sucker holes, like the art's line work
        line_a = body_a & ~(np.asarray(bm.filter(ImageFilter.MinFilter(band))) > 0)
        cu, silk = on_board(side, u0, v0, body_a.shape, 0.5), on_board(side, u0, v0, body_a.shape, 0.3)
        body = poly_from_mask(body_a & cu, side, u0, v0)
        suckers = drop_small(poly_from_mask(filled_a & ~body_a & cu, side, u0, v0))
        outline = drop_small(poly_from_mask(line_a & silk, side, u0, v0))
        n = 0
        n += group(b, f"Tentacle {side} body B.Cu pour cut", knockout(b, body))
        if side == "left":
            n += group(b, f"Tentacle {side} outline B.Silkscreen", shapes(b, outline, pcbnew.B_SilkS))
        else:
            n += group(b, f"Tentacle {side} suckers B.Mask", shapes(b, suckers, pcbnew.B_Mask))
        n += group(b, f"Tentacle {side} body User.1 (spare)", shapes(b, body, pcbnew.User_1))
        n += group(b, f"Tentacle {side} outline User.2 (spare)", shapes(b, outline, pcbnew.User_2))
        n += group(b, f"Tentacle {side} suckers User.3 (spare)", shapes(b, suckers, pcbnew.User_3))
        bb = body.BBox()
        print(f"{side}: {n} items; body {pcbnew.ToMM(bb.GetWidth()):.1f} x {pcbnew.ToMM(bb.GetHeight()):.1f} mm at x "
              f"{pcbnew.ToMM(bb.GetX()) - OX:.1f}..{pcbnew.ToMM(bb.GetRight()) - OX:.1f}, y {pcbnew.ToMM(bb.GetY()) - OY:.1f}.."
              f"{pcbnew.ToMM(bb.GetBottom()) - OY:.1f}; body {body.Area() / 1e12:.1f} mm2, suckers {suckers.Area() / 1e12:.1f} mm2")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(sys.argv[2] if len(sys.argv) > 2 else PCB, b)


if __name__ == "__main__":
    main()
