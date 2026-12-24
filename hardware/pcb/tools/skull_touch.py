"""Make the skull touch button's HAND-MADE footprint (library only): copper drawn from the skull's silkscreen on the board.

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/skull_touch.py

It only reads the board, so KiCad may be open. Afterwards, in the board editor: right-click TSKULL, Update Footprint. The
origin is wherever TSKULL sits on the board, so move the skull's silk and TSKULL together (and save) before running it.

- Pad 2 (GUARD_RING): a ring RING wide just inside the skull's (smoothed) outline: EDGE in from it, so the gap to the pour
  outlines the silk. Open at the upper right, where the pad's track comes in on a 45 degree diagonal.
- Pad 1 (TOUCH_PAD): everything inside the ring, GAP in from it, eye sockets filled, under the mask and silk.
Clearance to other tracks isn't handled here: DRC shows it.
"""
import os
import pcbnew
from pcbnew import FromMM as F, ToMM, VECTOR2I

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.dirname(HERE)
PCB = os.path.join(DIR, "picker-box.kicad_pcb")
LIB = os.path.join(DIR, "lib", "PickerBox.pretty")
NAME = "HANDMADE_SKULL_TOUCH"
EDGE, RING, GAP = 0.0, 0.3, 0.3       # mm; EDGE 0: the ring starts at the silk edge, so the pour's gap outlines the skull
ENTRY, OPENING = -0.55, 0.75          # the pad's track runs along x + y = ENTRY (from the origin); width of its slot in the ring
GUARD = 0.25                          # the guard's track runs along x + y = GUARD, and meets the ring just below the slot
PAD_AT = (0.0, -3.0)                  # where tracks snap to the pad, from the origin

ARC = F(0.005)
ROUND = pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS


def grown(p, d):
    q = pcbnew.SHAPE_POLY_SET(p)
    q.Inflate(F(d), ROUND, ARC)
    return q


def shapes(board, origin):
    """The pad and the ring, relative to the origin."""
    skull = max((d for d in board.GetDrawings() if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_SilkS
                 and d.GetShape() == pcbnew.SHAPE_T_POLY), key=lambda d: d.GetPolyShape().Outline(0).Area())
    pad = pcbnew.SHAPE_POLY_SET()
    pad.AddOutline(skull.GetPolyShape().Outline(0))
    pad.Move(VECTOR2I(-origin.x, -origin.y))
    out = grown(grown(pad, 2.5), -2.5 - EDGE)                    # close the eye sockets and nicks, then inset
    out = grown(grown(out, -0.9), 0.9)                           # drop thin tails, round the corners
    pad = grown(out, -RING - GAP)
    ring = pcbnew.SHAPE_POLY_SET(out)
    ring.BooleanSubtract(grown(out, -RING))
    cut = pcbnew.SHAPE_POLY_SET()
    cut.NewOutline()
    h = OPENING / 2 ** 0.5                                       # the slot's width measured along x (or y)
    for x, d in ((1, -h), (9, -h), (9, h), (1, h)):
        cut.Append(F(x), F(ENTRY - x + d))
    ring.BooleanSubtract(cut)
    for p in (pad, ring):
        p.Simplify()
        assert p.OutlineCount() == 1 and p.HoleCount(0) == 0
    return pad, ring


def footprint(pad, ring):
    f = pcbnew.FOOTPRINT(None)
    f.SetFPID(pcbnew.LIB_ID("PickerBox", NAME))
    f.SetLibDescription("HAND-MADE: touch pad and guard ring under the top skull, made by tools/skull_touch.py")
    f.SetReference("TSKULL"); f.SetValue("Skull touch pad")
    f.Reference().SetVisible(False); f.Value().SetVisible(False)
    f.Value().SetLayer(pcbnew.F_Fab)
    f.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    x = 9.0                                                       # walk in along the guard's track to the ring
    while not ring.Collide(VECTOR2I(F(x), F(GUARD - x)), 0):
        x -= 0.005
    x -= RING / 2 ** 1.5
    for num, shape, at, size in (("1", pad, PAD_AT, 1.0), ("2", ring, (x, GUARD - x), RING * 0.8)):
        p = pcbnew.PAD(f)
        p.SetNumber(num); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); p.SetLayerSet(ls)     # no mask opening, no paste
        p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CUSTOM)
        p.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.F_Cu, VECTOR2I(F(size), F(size)))
        at = VECTOR2I(F(at[0]), F(at[1]))
        p.SetPosition(at)
        q = pcbnew.SHAPE_POLY_SET(shape)
        q.Move(VECTOR2I(-at.x, -at.y))
        p.AddPrimitivePoly(pcbnew.F_Cu, q, 0, True)
        f.Add(p)
    return f


if __name__ == "__main__":
    b = pcbnew.LoadBoard(PCB)
    pad, ring = shapes(b, b.FindFootprintByReference("TSKULL").GetPosition())
    pcbnew.FootprintSave(LIB, footprint(pad, ring))
    w, h = ToMM(pad.BBox().GetWidth()), ToMM(pad.BBox().GetHeight())
    print(f"pad {w:.1f} x {h:.1f} mm, {pad.Area() / 1e12:.0f} mm2")
