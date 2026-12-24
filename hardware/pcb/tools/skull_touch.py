"""Skull touch button: the HAND-MADE footprint (copper drawn from the skull's own silkscreen) and its two resistors, plus the
game legend beside the seats. Run with KiCad 10's Python, KiCad closed:

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/pcb/tools/skull_touch.py

Nets and symbols come from the schematic (TSKULL, RTCH, RGRD). It replaces what an earlier run placed, stubs included, so
settings below can be changed and the script run again. Tracks from the resistors to U1 are routed by hand.

- Pad 1 (TOUCH_PAD): the skull's outline without its holes, shrunk by INSET, under the mask and silk, kept off other tracks.
- Pad 2 (GUARD_RING): a ring RING wide, GAP outside the pad, open on the left where the pad's track goes in.
"""
import os
import re
import pcbnew
from pcbnew import FromMM as F, ToMM, VECTOR2I

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.dirname(HERE)
PCB = os.path.join(DIR, "picker-box.kicad_pcb")
SCH = os.path.join(DIR, "picker-box.kicad_sch")
LIB = os.path.join(DIR, "lib", "PickerBox.pretty")
NAME = "HANDMADE_SKULL_TOUCH"
INSET, GAP, RING, CLEAR = 0.3, 0.4, 0.4, 0.25      # mm
CX, CY = 126.5, 168.5                              # footprint origin, in the skull
R_X, R_GUARD_Y, R_PAD_Y = 119.7, 164.7, 166.3      # the two resistors, left of the skull; pin 1 (U1 side) on the left
OPENING = 0.85                                     # gap in the ring for the pad's track
TRACK = 0.25
# Game names, one per seat, down the outer edges beside the buttons; read from that side like the seat numbers.
LEGEND = {1: "SIMON", 2: "DICE", 3: "TURNS", 4: "BUZZER", 5: "REACT", 6: "POTATO", 7: "MOLES"}
SEAT_Y = {1: 105.5, 2: 128.5, 3: 153.5, 4: 176.5, 5: 176.5, 6: 153.5, 7: 128.5, 8: 105.5}
LEGEND_X = 1.45                                    # mm from the board's edge to the text's centre
LEGEND_SIZE, LEGEND_PEN = 1.0, 0.15                # JLC's smallest legible silk text; same as the MODE label

ARC = F(0.005)
ROUND = pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS


def grown(p, d):
    q = pcbnew.SHAPE_POLY_SET(p)
    q.Inflate(F(d), ROUND, ARC)
    return q


def rect(x0, y0, x1, y1):
    p = pcbnew.SHAPE_POLY_SET()
    p.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        p.Append(F(x), F(y))
    return p


def symbol_uuid(text, ref):
    i = text.rindex(f'"Reference" "{ref}"')          # last: the first may be the embedded library symbol
    a = text.rfind("\n\t(symbol\n", 0, i)
    return re.search(r'\n\t\t\(uuid "([^"]+)"', text[a:i])[1]


def shapes(board):
    """The pad and the ring, in board coordinates."""
    skull = max((d for d in board.GetDrawings() if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_SilkS
                 and d.GetShape() == pcbnew.SHAPE_T_POLY), key=lambda d: d.GetPolyShape().Outline(0).Area())
    pad = pcbnew.SHAPE_POLY_SET()
    pad.AddOutline(skull.GetPolyShape().Outline(0))
    pad = grown(grown(pad, 2.5), -2.5 - INSET)                   # close the eye sockets and nicks, then inset
    keep = GAP + RING + CLEAR
    for t in board.GetTracks():
        n = t.GetNetname()
        if t.IsOnLayer(pcbnew.F_Cu) and n not in ("/GND", "/TOUCH_PAD", "/GUARD_RING"):
            p = pcbnew.SHAPE_POLY_SET()
            t.TransformShapeToPolygon(p, pcbnew.F_Cu, F(keep), ARC, pcbnew.ERROR_OUTSIDE)
            pad.BooleanSubtract(p)
    pad = grown(grown(pad, -0.7), 0.7)                           # drop thin tails, round the corners
    ring = grown(pad, GAP + RING)
    ring.BooleanSubtract(grown(pad, GAP))
    ring.BooleanSubtract(rect(118, R_PAD_Y - OPENING / 2, CX, R_PAD_Y + OPENING / 2))
    assert pad.OutlineCount() == 1 and ring.OutlineCount() == 1 and ring.HoleCount(0) == 0
    for p in (pad, ring):
        p.Simplify()
    return pad, ring


def footprint(pad, ring):
    f = pcbnew.FOOTPRINT(None)
    f.SetFPID(pcbnew.LIB_ID("PickerBox", NAME))
    f.SetLibDescription("HAND-MADE: touch pad and guard ring under the top skull, made by tools/skull_touch.py")
    f.SetReference("TSKULL"); f.SetValue("Skull touch pad")
    f.Reference().SetVisible(False); f.Value().SetVisible(False)
    f.Value().SetLayer(pcbnew.F_Fab)
    f.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    for num, shape, anchor, size in (("1", pad, (CX, CY - 3.0), 1.0),
                                     ("2", ring, None, RING * 0.8)):
        if anchor is None:                                        # on the ring, at the guard resistor's height
            xs = [ToMM(ring.Outline(0).CPoint(i).x) for i in range(ring.Outline(0).PointCount())
                  if abs(ToMM(ring.Outline(0).CPoint(i).y) - R_GUARD_Y) < 0.4 and ring.Outline(0).CPoint(i).x < F(CX)]
            anchor = ((min(xs) + max(xs)) / 2, R_GUARD_Y)
            x = min(xs)
            while not (ring.Collide(VECTOR2I(F(x), F(R_GUARD_Y)), 0)):
                x += 0.01
            anchor = (x + RING / 2, R_GUARD_Y)
        p = pcbnew.PAD(f)
        p.SetNumber(num); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); p.SetLayerSet(ls)     # no mask opening, no paste
        p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CUSTOM)
        p.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.F_Cu, VECTOR2I(F(size), F(size)))
        at = VECTOR2I(F(anchor[0]), F(anchor[1]))
        p.SetPosition(at - VECTOR2I(F(CX), F(CY)))
        q = pcbnew.SHAPE_POLY_SET(shape)
        q.Move(VECTOR2I(-at.x, -at.y))
        p.AddPrimitivePoly(pcbnew.F_Cu, q, 0, True)
        f.Add(p)
    return f


def main():
    b = pcbnew.LoadBoard(PCB)
    sch = open(SCH, encoding="utf-8").read()
    names = set(LEGEND.values())
    old = [f for f in b.GetFootprints() if f.GetReference() in ("TSKULL", "RTCH", "RGRD")]
    old += [t for t in b.GetTracks() if t.GetNetname() in ("/TOUCH_PAD", "/GUARD_RING")]
    old += [d for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetText() in names]
    for x in old:                                                 # listed first: removing while looking up breaks pcbnew
        b.Remove(x)

    def net(n):
        x = b.FindNet(n)
        if not x:
            x = pcbnew.NETINFO_ITEM(b, n)
            b.Add(x)
        return x
    nets = {n: net(n) for n in ("/TOUCH", "/GUARD", "/TOUCH_PAD", "/GUARD_RING")}
    for p in b.FindFootprintByReference("U1").Pads():
        if p.GetNumber() in ("19", "22"):
            p.SetNet(nets["/TOUCH" if p.GetNumber() == "19" else "/GUARD"])

    pad, ring = shapes(b)
    f = footprint(pad, ring)
    pcbnew.FootprintSave(LIB, f)
    f = pcbnew.FootprintLoad(LIB, NAME)
    f.SetFPID(pcbnew.LIB_ID("PickerBox", NAME))
    f.SetReference("TSKULL"); f.SetPosition(VECTOR2I(F(CX), F(CY)))
    f.SetPath(pcbnew.KIID_PATH("/" + symbol_uuid(sch, "TSKULL")))
    for p in f.Pads():
        p.SetNet(nets["/TOUCH_PAD" if p.GetNumber() == "1" else "/GUARD_RING"])
    b.Add(f)

    src = b.FindFootprintByReference("RSCK")                      # same part: 1k 0603, C21190
    for ref, y, a, c in (("RTCH", R_PAD_Y, "/TOUCH", "/TOUCH_PAD"), ("RGRD", R_GUARD_Y, "/GUARD", "/GUARD_RING")):
        r = src.Duplicate(False).Cast() if hasattr(src.Duplicate(False), "Cast") else src.Duplicate(False)
        r.SetReference(ref)
        r.SetPath(pcbnew.KIID_PATH("/" + symbol_uuid(sch, ref)))
        r.SetOrientationDegrees(0); r.SetPosition(VECTOR2I(F(R_X), F(y)))
        if r.FindPadByNumber("1").GetPosition().x > r.FindPadByNumber("2").GetPosition().x:
            r.SetOrientationDegrees(180)
        r.FindPadByNumber("1").SetNet(nets[a]); r.FindPadByNumber("2").SetNet(nets[c])
        b.Add(r)
        s = pcbnew.PCB_TRACK(b)                                   # the stub from the resistor into the pad or ring
        s.SetLayer(pcbnew.F_Cu); s.SetWidth(F(TRACK)); s.SetNet(nets[c])
        s.SetStart(r.FindPadByNumber("2").GetPosition())
        end = next(p for p in f.Pads() if p.GetNetname() == c)
        s.SetEnd(VECTOR2I(end.GetPosition().x if c == "/GUARD_RING" else F(123.2), F(y)))
        b.Add(s)

    for seat, word in LEGEND.items():
        t = pcbnew.PCB_TEXT(b)
        right = seat <= 4
        t.SetText(word); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(VECTOR2I(F(LEGEND_SIZE), F(LEGEND_SIZE))); t.SetTextThickness(F(LEGEND_PEN))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetTextAngleDegrees(90 if right else 270)
        t.SetPosition(VECTOR2I(F(153 - LEGEND_X if right else 100 + LEGEND_X), F(SEAT_Y[seat])))
        b.Add(t)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(PCB)
    bb = pad.BBox()
    print(f"pad {ToMM(bb.GetWidth()):.1f} x {ToMM(bb.GetHeight()):.1f} mm, {pad.Area() / 1e12:.0f} mm2, right edge x {ToMM(bb.GetRight()):.2f}")


if __name__ == "__main__":
    main()
