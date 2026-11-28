"""Courtyards. EasyEDA's body outline (imported onto F.CrtYd) goes to F.Fab. The new F.CrtYd is the union of the pad
boxes and the body box, grown by a margin, so it covers pads, legs and body without the empty corners of one big box.
Margins are set so two courtyards touch at JLC's minimum part spacing (help article "minimum-spacing-for-smd-components"):
  chip, LED, SOT, switches, holder 0.2 mm (chip-chip 0.15-0.35, SOT-SOT 0.4 -> 0.4)
  TQFP 0.3 mm (QFP-chip 0.5; QFP-SOT needs 1.0, which this does NOT flag - there is no SOT near U1)
  header 0.5 mm (a pin strip is pushed in to program)
Usage: courtyard.py board.kicad_pcb [--rebuild]  |  courtyard.py --lib Lib.pretty"""
import pcbnew, sys, os
mm = pcbnew.FromMM

def margin(name):
    if name.startswith('TQFP'): return 0.3
    if name.startswith('HDR'): return 0.5
    return 0.2


def chain(segs, tol=mm(0.12)):
    """Segments forming one closed loop -> its points, else None."""
    if len(segs) < 3: return None
    rest = [((s.GetStart().x, s.GetStart().y), (s.GetEnd().x, s.GetEnd().y)) for s in segs]
    pts = [rest[0][0], rest[0][1]]; rest = rest[1:]
    near = lambda a, b: abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol
    while rest:
        for i, (a, b) in enumerate(rest):
            if near(a, pts[-1]): pts.append(b); break
            if near(b, pts[-1]): pts.append(a); break
        else:
            return None
        rest.pop(i)
    return pts[:-1] if near(pts[0], pts[-1]) else None

def rect(ps, l, t, r, btm):
    ps.NewOutline()
    for x, y in ((l, t), (r, t), (r, btm), (l, btm)):
        ps.Append(int(x), int(y))

def fix(fp, rebuild):
    name = str(fp.GetFPID().GetLibItemName())
    if name.startswith('MountingHole'): return None
    assert not fp.IsFlipped(), fp.GetReference()
    pos, rot = fp.GetPosition(), fp.GetOrientationDegrees()
    fp.SetOrientationDegrees(0); fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    for it in list(fp.GraphicalItems()):
        if isinstance(it, pcbnew.PCB_SHAPE) and it.GetLayer() == pcbnew.F_CrtYd:
            if rebuild: fp.Remove(it)
            else: it.SetLayer(pcbnew.F_Fab)
    ps = pcbnew.SHAPE_POLY_SET()
    body = None
    for it in fp.GraphicalItems():
        if isinstance(it, pcbnew.PCB_SHAPE) and it.GetLayer() == pcbnew.F_Fab:
            x = it.GetBoundingBox()
            if body is None: body = pcbnew.BOX2I(x.GetOrigin(), x.GetSize())
            else: body.Merge(x)
    loop = chain([it for it in fp.GraphicalItems() if isinstance(it, pcbnew.PCB_SHAPE)
                  and it.GetLayer() == pcbnew.F_Fab and it.GetShape() == pcbnew.SHAPE_T_SEGMENT])
    if loop:                        # closed body outline (e.g. the holder's cross shape)
        ps.NewOutline()
        for x, y in loop: ps.Append(int(x), int(y))
    elif body is not None:
        rect(ps, body.GetLeft(), body.GetTop(), body.GetRight(), body.GetBottom())
    for p in fp.Pads():
        bb = p.GetBoundingBox(); rect(ps, bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())
    ps.Simplify()
    ps.Inflate(mm(margin(name)), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, mm(0.005), True)
    n = 0
    for i in range(ps.OutlineCount()):
        s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_POLY)
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ps.Outline(i))
        s.SetPolyShape(one); s.SetLayer(pcbnew.F_CrtYd); s.SetWidth(mm(0.05)); s.SetFilled(False)
        fp.Add(s); n += 1
    fp.SetOrientationDegrees(rot); fp.SetPosition(pos)
    return (name, n, ps.Outline(0).PointCount())

if sys.argv[1] == '--lib':
    lib = sys.argv[2]
    for f in sorted(os.listdir(lib)):
        if not f.endswith('.kicad_mod'): continue
        fp = pcbnew.FootprintLoad(lib, f[:-10])
        r = fix(fp, False)
        if r: pcbnew.FootprintSave(lib, fp); print('lib', r)
else:
    b = pcbnew.LoadBoard(sys.argv[1]); seen = set()
    for fp in b.GetFootprints():
        r = fix(fp, '--rebuild' in sys.argv)
        if r and r[0] not in seen: seen.add(r[0]); print('board', r)
    pcbnew.SaveBoard(sys.argv[1], b)
