"""Tentacles from the club art (hardware/art/exiles-logo-hires.jpg) in the four corners of the back, as test styles to
compare in KiCad's 3D viewer. Run with KiCad 10's Python, with the board closed in KiCad (or reload it after):

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/tentacles.py [mm_per_art_px] [out.kicad_pcb]

Each of the art's four tentacles goes in the same corner as seen from behind (the back is mirrored), its cut ends on the
board edges where they leave the art's frame. Elements: body (the dark purple), suckers (the light rings inside it) and
outline (a 0.18 mm band just inside the body's edges, outer edge and round each sucker).

Styles, one per corner (as seen from behind), all copper/mask except one:
  bottom-right  subtle:        GND pour cut away under the body (darker under the mask); suckers stay copper
  top-right     bold:          as bottom-right, suckers also bare (B.Mask openings: HASL silver)
  bottom-left   with silk:     as bottom-right, plus the outline in B.Silkscreen
  top-left      line art:      only the outline cut out of the pour (body stays copper); suckers bare. Its cut stops
                               1.8 mm short of the board edge (EDGE_KEEP), or it severs the GND linking the board's top.
The suckers are their own GND zone ("Tentacle ... sucker copper") that keeps small islands and thin parts, since they
sit inside the cut-away body and the main pour drops them. Every element is also on a User layer (User.1 body,
User.2 outline, User.3 suckers; not fabricated) as a spare to move onto another layer. Everything is in groups named
"Tentacle <corner> <element> <layer>"; re-running removes the previous tentacle groups first.
"""
import os
import sys
import pcbnew
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), "picker-box.kicad_pcb")
ART = os.path.join(os.path.dirname(os.path.dirname(HERE)), "art", "exiles-logo-hires.jpg")
SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.068   # mm per art pixel (the big tentacle comes out ~17 mm)
FL, FR, FT, FB = 35, 1046, 35, 1046   # the art's frame, inner edges (px)
OX = OY = 100.0                    # board origin in KiCad (mm)
W, H = 53.0, 82.0
RADIUS = 3.0                       # board corner radius (mm)
LINE = 0.18                        # outline band (mm)
MIN_AREA = 0.06                    # mm2: drop sucker / outline bits smaller than this (too small to make)
UP = 4                             # work at 4x the art's resolution (smoother edges, finer outline band)
mm = pcbnew.FromMM

# corner (as seen from behind) -> art crop (u0, u1, v0, v1): each holds one tentacle
PIECES = {"top-left": (FL, 420, FT, 420), "top-right": (690, FR, FT, 420),
          "bottom-left": (FL, 420, 690, FB), "bottom-right": (690, FR, 760, FB)}
#                 body cut  outline cut  suckers bare  silk outline
STYLE = {"top-left":     (False, True,  True,  False),
         "top-right":    (True,  False, True,  False),
         "bottom-left":  (True,  False, False, True),
         "bottom-right": (True,  False, False, False)}
# copper kept this far (mm) from the board edge in a corner: the back GND pour running along the edge there is what links
# the top of the board's ground to the rest, so the tentacle's cut must stop short of the edge and let it pass
EDGE_KEEP = {"top-left": 1.8, "top-right": 1.8}
# (GND vias inside a tentacle also keep a copper path to the edge: see via_paths)


def masks():
    a = np.asarray(Image.open(ART).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    body = Image.fromarray((((g < 40) & (r > 60) & (r < 125) & (b > 60) & (b < 130)) * 255).astype(np.uint8))
    return body.filter(ImageFilter.MedianFilter(5))


def to_board(corner, u, v):
    """art pixel -> board mm (KiCad coords). Seen from behind, the back is mirrored: its left is the board's +x side."""
    y = OY + (v - FT) * SCALE if corner.startswith("top") else OY + H - (FB - v) * SCALE
    x = OX + W - (u - FL) * SCALE if corner.endswith("left") else OX + (FR - u) * SCALE
    return x, y


def poly_from_mask(a, corner, u0, v0):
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
                    bx, by = to_board(corner, u0 + px / UP, v0 + py / UP)
                    sps.Append(mm(bx), mm(by), o)
            x += 1
    sps.Simplify()
    return sps


def on_board(corner, u0, v0, shape, inset):
    """Boolean array: which work pixels are at least `inset` mm inside the board outline (3 mm corners)."""
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    x, y = to_board(corner, u0 + (ii + 0.5) / UP, v0 + (jj + 0.5) / UP)
    x, y = x - OX, y - OY
    ok = (x >= inset) & (x <= W - inset) & (y >= inset) & (y <= H - inset)
    cx = np.clip(x, RADIUS, W - RADIUS); cy = np.clip(y, RADIUS, H - RADIUS)
    return ok & (np.hypot(x - cx, y - cy) <= RADIUS - inset)


def via_paths(corner, u0, v0, shape, vias, half=0.5):
    """Boolean array: a 1 mm wide path from each GND via to the nearest board edge, plus a disc round the via, kept as
    copper through any cut: a via inside a tentacle may be what links one part of the board's ground to the rest."""
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    x, y = to_board(corner, u0 + (ii + 0.5) / UP, v0 + (jj + 0.5) / UP)
    x, y = x - OX, y - OY
    keep = np.zeros(shape, bool)
    for vx, vy in vias:
        if not (x.min() - 1 <= vx <= x.max() + 1 and y.min() - 1 <= vy <= y.max() + 1):
            continue
        keep |= np.hypot(x - vx, y - vy) <= 0.8
        d = {"x0": vx, "x1": W - vx, "y0": vy, "y1": H - vy}; e = min(d, key=d.get)
        if e[0] == "x":
            xs = (x <= vx) if e == "x0" else (x >= vx)
            keep |= xs & (np.abs(y - vy) <= half)
        else:
            ys = (y <= vy) if e == "y0" else (y >= vy)
            keep |= ys & (np.abs(x - vx) <= half)
    return keep


def drop_small(sps):
    out = pcbnew.SHAPE_POLY_SET()
    for i in range(sps.OutlineCount()):
        if sps.Outline(i).Area() / 1e12 >= MIN_AREA:
            out.AddOutline(sps.Outline(i))
            for j in range(sps.HoleCount(i)):
                out.AddHole(sps.Hole(i, j))
    return out


def copy_into(dst, sps, i):
    dst.AddOutline(sps.Outline(i))
    for j in range(sps.HoleCount(i)):
        dst.AddHole(sps.Hole(i, j))


def shapes(b, sps, layer):
    out = []
    for i in range(sps.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET(); copy_into(one, sps, i)
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetLayer(layer); s.SetPolyShape(one); s.SetFilled(True); s.SetWidth(0)
        out.append(s)
    return out


def knockout(b, sps):
    """GND pour kept out of these shapes on B.Cu (tracks and vias may still cross). Outlines are copied into the zone's
    own set: SetOutline() takes ownership of a set Python later frees, which crashes KiCad."""
    out = []
    for i in range(sps.OutlineCount()):
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetLayer(pcbnew.B_Cu)
        z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        copy_into(z.Outline(), sps, i)
        out.append(z)
    return out


def sucker_zones(b, sps, name):
    """GND copper exactly in these shapes (suckers, or a line-art body): small islands kept, thin parts allowed, above
    the main pour."""
    out = []
    gnd = b.FindNet("/GND")
    for i in range(sps.OutlineCount()):
        z = pcbnew.ZONE(b)
        z.SetLayer(pcbnew.B_Cu); z.SetNet(gnd); z.SetZoneName(name)
        z.SetAssignedPriority(5); z.SetMinThickness(mm(0.1)); z.SetLocalClearance(mm(0.2))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        copy_into(z.Outline(), sps, i)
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
    # previous run's items (found by their group: group.GetItems() fails on zones in KiCad 10's Python)
    for it in list(b.GetDrawings()) + list(b.Zones()):
        g = it.GetParentGroup()
        if g and g.GetName().startswith("Tentacle"):
            b.RemoveNative(it)
    for g in list(b.Groups()):
        if g.GetName().startswith("Tentacle"):
            b.RemoveNative(g)
    body_img = masks()
    vias = [(pcbnew.ToMM(t.GetPosition().x) - OX, pcbnew.ToMM(t.GetPosition().y) - OY) for t in b.GetTracks()
            if t.GetClass() == "PCB_VIA" and t.GetNetname() == "/GND"]
    band = 2 * round(LINE / (SCALE / UP)) + 1          # MinFilter size for the outline band
    for corner, (u0, u1, v0, v1) in PIECES.items():
        bm = body_img.crop((u0, v0, u1, v1))
        p = Image.new("L", (bm.width + 2, bm.height + 2), 0); p.paste(bm, (1, 1))
        ImageDraw.floodfill(p, (0, 0), 128)
        fm = Image.fromarray(np.where(np.asarray(p)[1:-1, 1:-1] == 128, 0, 255).astype(np.uint8))
        size = (bm.width * UP, bm.height * UP)
        bm, fm = (m.resize(size, Image.BICUBIC).point(lambda v: 255 if v > 127 else 0) for m in (bm, fm))
        body_a, filled_a = np.asarray(bm) > 0, np.asarray(fm) > 0
        line_a = body_a & ~(np.asarray(bm.filter(ImageFilter.MinFilter(band))) > 0)
        cu, silk = on_board(corner, u0, v0, body_a.shape, EDGE_KEEP.get(corner, 0.5)), on_board(corner, u0, v0, body_a.shape, 0.3)
        cut_ok = cu & ~via_paths(corner, u0, v0, body_a.shape, vias)
        body_cut_poly = poly_from_mask(body_a & cut_ok, corner, u0, v0)
        body = poly_from_mask(body_a & cu, corner, u0, v0)
        suckers = drop_small(poly_from_mask(filled_a & ~body_a & cu, corner, u0, v0))
        outline_cu = drop_small(poly_from_mask(line_a & cut_ok, corner, u0, v0))
        outline = drop_small(poly_from_mask(line_a & silk, corner, u0, v0))
        body_cut, line_cut, bare, silk_line = STYLE[corner]
        n = 0
        if body_cut:
            n += group(b, f"Tentacle {corner} body B.Cu pour cut", knockout(b, body_cut_poly))
        if line_cut:
            n += group(b, f"Tentacle {corner} outline B.Cu pour cut", knockout(b, outline_cu))
            # the body inside the cut lines is islands as far as the main pour is concerned: its own keep-islands zone
            inner = drop_small(poly_from_mask(body_a & ~line_a & cut_ok, corner, u0, v0))   # via paths stay main pour
            n += group(b, f"Tentacle {corner} body copper B.Cu", sucker_zones(b, inner, f"Tentacle {corner} body"))
        n += group(b, f"Tentacle {corner} sucker copper B.Cu", sucker_zones(b, suckers, f"Tentacle {corner} suckers"))
        if bare:
            n += group(b, f"Tentacle {corner} suckers B.Mask", shapes(b, suckers, pcbnew.B_Mask))
        if silk_line:
            n += group(b, f"Tentacle {corner} outline B.Silkscreen", shapes(b, outline, pcbnew.B_SilkS))
        n += group(b, f"Tentacle {corner} body User.1 (spare)", shapes(b, body, pcbnew.User_1))
        n += group(b, f"Tentacle {corner} outline User.2 (spare)", shapes(b, outline, pcbnew.User_2))
        n += group(b, f"Tentacle {corner} suckers User.3 (spare)", shapes(b, suckers, pcbnew.User_3))
        bb = body.BBox()
        print(f"{corner}: {n} items; body {pcbnew.ToMM(bb.GetWidth()):.1f} x {pcbnew.ToMM(bb.GetHeight()):.1f} mm at x "
              f"{pcbnew.ToMM(bb.GetX()) - OX:.1f}..{pcbnew.ToMM(bb.GetRight()) - OX:.1f}, y {pcbnew.ToMM(bb.GetY()) - OY:.1f}.."
              f"{pcbnew.ToMM(bb.GetBottom()) - OY:.1f}; suckers {suckers.Area() / 1e12:.1f} mm2")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(sys.argv[2] if len(sys.argv) > 2 else PCB, b)


if __name__ == "__main__":
    main()
