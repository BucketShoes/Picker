"""Make the skull touch button's HAND-MADE footprint (library only): copper drawn from the skull's silkscreen on the board.

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/skull_touch.py

It only reads the board, so KiCad may be open. Afterwards, in the board editor: right-click TSKULL, Update Footprint. The
origin is wherever TSKULL sits on the board, so move the skull's silk and TSKULL together (and save) before running it.

- Pad 1 (TOUCH_PAD): the skull's outline without its holes, shrunk by INSET, under the mask and silk.
- Pad 2 (GUARD_RING): a ring RING wide, GAP outside the pad, open on the left where the pad's track goes in.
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
INSET, GAP, RING = 0.3, 0.4, 0.4      # mm
OPENING, OPENING_Y = 0.85, -2.2       # gap in the ring for the pad's track: height, and its centre from the origin
PAD_AT = (0.0, -3.0)                  # where tracks snap to the pad, from the origin
RING_AT_Y = -3.8                      # and to the ring's left side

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
    pad = grown(grown(pad, 2.5), -2.5 - INSET)                   # close the eye sockets and nicks, then inset
    pad = grown(grown(pad, -0.7), 0.7)                           # drop thin tails, round the corners
    ring = grown(pad, GAP + RING)
    ring.BooleanSubtract(grown(pad, GAP))
    cut = pcbnew.SHAPE_POLY_SET()
    cut.NewOutline()
    for x, y in ((-9, -1), (0, -1), (0, 1), (-9, 1)):
        cut.Append(F(x), F(OPENING_Y + y * OPENING / 2))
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
    x = ToMM(ring.BBox().GetLeft())
    while not ring.Collide(VECTOR2I(F(x), F(RING_AT_Y)), 0):
        x += 0.01
    for num, shape, at, size in (("1", pad, PAD_AT, 1.0), ("2", ring, (x + RING / 2, RING_AT_Y), RING * 0.8)):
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
