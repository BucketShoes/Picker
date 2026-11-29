# Blender 4.0 (Cycles) scene for the picker box, lit by its own LEDs.
# Usage: blender -b -P scene.py -- board.glb outdir mode views layers samples   (env LED_MCD, ROOM_LUX for movie/blend)
#   layers: room, seat1..seat8.  Writes linear EXR per view/layer, unexposed (exposure applied when viewing).
import bpy, sys, math, os, json
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
GLB, OUT, MODE = args[0], args[1], args[2]      # MODE: site | back | movie | blend
VIEWS = args[3] if len(args) > 3 else "all"
LAYERS = args[4] if len(args) > 4 else "all"
SAMPLES = int(args[5]) if len(args) > 5 else 512
os.makedirs(OUT, exist_ok=True)

# --- physical numbers -------------------------------------------------------------------------------------------
LED_MCD = 46.0         # per LED at ~4.2 mA from the cell. KT-0603R rev A.0: Iv 145-300 mcd at 20 mA (sec. 5),
                       # relative Iv ~0.22 at 4 mA (sec. 7 curve) -> 32-66 mcd; 46 = mid bin. 2θ½ 120° = Lambertian.
ROOM_LUX = 300.0       # typical indoor room at table height
RED = (1.0, 0.03, 0.0)  # ~625 nm, linear Rec.709
LUM = 0.2126 * RED[0] + 0.7152 * RED[1] + 0.0722 * RED[2]
CEIL_H = 2.0           # ceiling light height above table (m)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene

# --- identify the board layers (export-order names) -------------------------------------------------------------
def base(m):
    b = m.node_tree.nodes.get("Principled BSDF")
    return tuple(b.inputs["Base Color"].default_value)[:3] if b else (0, 0, 0)

board_body = mask = None
silk, copper = [], []
for o in bpy.data.objects:
    if o.type != "MESH" or not o.name.startswith("=>"):
        continue
    c = base(o.data.materials[0])
    if abs(c[0] - 0.42) < 0.01 and abs(c[2] - 0.29) < 0.01:
        board_body = o
    elif abs(c[0] - 0.1) < 0.01 and abs(c[2] - 0.166) < 0.01:
        mask = mask or []
        mask.append(o)
    elif c == (1.0, 1.0, 1.0):
        silk.append(o)
    else:
        copper.append(o)

# Recentre: board centre at origin, bottom at z=0.
root = bpy.data.objects["Node_0"]
bpy.context.view_layer.update()
pts = [board_body.matrix_world @ Vector(v) for v in board_body.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
root.location -= Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
bpy.context.view_layer.update()

def bottom_mask_fix():
    """KiCad 10's GLB export loses the bottom mask when B.Mask has drawn polygons (the art's openings): 0.3 mm^2
    instead of the whole board. Export the board again without them, take that bottom mask, cut the openings in."""
    import re, subprocess, bmesh
    pcb = os.environ.get("PCB", os.path.join(os.path.dirname(os.path.abspath(GLB)), "..", "pcb", "picker-box.kicad_pcb"))
    t = open(pcb, encoding="utf-8").read()
    item = r"\n\t\((gr_\w+)\n.*?\n\t\)(?=\n)"
    holes, edge = [], []
    def strip(m):
        if m.group(1) == "gr_poly" and '(layer "B.Mask")' in m.group(0):
            holes.append([(float(a), float(b)) for a, b in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", m.group(0))])
            return ""
        if '(layer "Edge.Cuts")' in m.group(0):
            edge.extend((float(a), float(b)) for a, b in re.findall(r"\((?:start|end|mid|xy) ([-\d.]+) ([-\d.]+)\)", m.group(0)))
        return m.group(0)
    t = re.sub(item, strip, t, flags=re.S)
    if not holes:
        return
    # Drills of plated pads (the JISP header): the export leaves tented pads' mask whole over the hole, a real board doesn't.
    for fp in re.findall(r"\n\t\(footprint .*?\n\t\)(?=\n)", t, re.S):
        fa = [float(v) for v in re.search(r"\n\t\t\(at ([-\d. ]+)\)", fp).group(1).split()]
        r = math.radians(fa[2] if len(fa) > 2 else 0)
        for px, py, d in re.findall(r'\(pad "[^"]*" thru_hole .*?\(at ([-\d.]+) ([-\d.]+).*?\(drill ([\d.]+)', fp, re.S):
            px, py, d = float(px), float(py), float(d)
            x, y = fa[0] + px * math.cos(r) + py * math.sin(r), fa[1] - px * math.sin(r) + py * math.cos(r)
            holes.append([(x + d / 2 * math.cos(a * math.pi / 16), y + d / 2 * math.sin(a * math.pi / 16)) for a in range(32)])
    tmp_pcb, tmp_glb = os.path.join(OUT, "_nomaskart.kicad_pcb"), os.path.join(OUT, "_nomaskart.glb")
    open(tmp_pcb, "w", encoding="utf-8").write(t)
    subprocess.run([os.environ.get("KICAD_CLI", "kicad-cli"), "pcb", "export", "glb", "-f", "--include-soldermask", "-o", tmp_glb, tmp_pcb], check=True)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=tmp_glb)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None: o.location = root.location   # same export frame, same recentre
    bpy.context.view_layer.update()
    zc = lambda o: sum((o.matrix_world @ Vector(v)).z for v in o.bound_box) / 8
    src = [o for o in new if o.type == "MESH" and o.name.startswith("=>") and abs(base(o.data.materials[0])[0] - 0.1) < 0.01
           and abs(base(o.data.materials[0])[2] - 0.166) < 0.01 and zc(o) < 0.0008][0]
    dst = [o for o in mask if zc(o) < 0.0008][0]
    me = src.data.copy(); me.transform(dst.matrix_world.inverted() @ src.matrix_world)
    dst.data = me
    for o in new: bpy.data.objects.remove(o)
    # The openings as prisms through the mask (pcb mm, y down -> board centre at the origin, m, y up).
    cx, cy = (min(p[0] for p in edge) + max(p[0] for p in edge)) / 2, (min(p[1] for p in edge) + max(p[1] for p in edge)) / 2
    bm = bmesh.new()
    for poly in holes:
        lo = [bm.verts.new(((x - cx) / 1000, -(y - cy) / 1000, -0.0003)) for x, y in poly]
        hi = [bm.verts.new(((x - cx) / 1000, -(y - cy) / 1000, 0.0003)) for x, y in poly]
        bm.faces.new(lo); bm.faces.new(hi[::-1])
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cut = bpy.data.objects.new("mask_openings", bpy.data.meshes.new("mask_openings")); bm.to_mesh(cut.data); bm.free()
    sc.collection.objects.link(cut)
    # A solid (20 um) mask so the exact boolean has a closed mesh to cut.
    bpy.context.view_layer.objects.active = dst
    sol = dst.modifiers.new("solid", "SOLIDIFY"); sol.thickness = 0.00002
    bpy.ops.object.modifier_apply(modifier=sol.name)
    bm = bmesh.new(); bm.from_mesh(dst.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(dst.data); bm.free()
    b = dst.modifiers.new("open", "BOOLEAN"); b.operation = "DIFFERENCE"; b.solver = "EXACT"; b.object = cut
    b.use_self = b.use_hole_tolerant = True   # the openings overlap each other
    bpy.ops.object.modifier_apply(modifier=b.name)
    bpy.data.objects.remove(cut)
    print(f"bottom mask: {len(holes)} openings and drills cut")

if MODE == "back":
    bottom_mask_fix()

# --- materials ----------------------------------------------------------------------------------------------------
def principled(name, color, metal=0.0, rough=0.5, alpha=1.0, coat=0.0, sss=0.0, sss_r=(1, 1, 1), trans=0.0, ior=1.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = sss_r
    b.inputs["Subsurface Scale"].default_value = 0.001
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    return m

M_MASK = principled("mask", (0.13, 0.02, 0.22), rough=0.25, alpha=0.88, coat=0.3)
M_FR4 = principled("fr4", (0.42, 0.45, 0.29), rough=0.6, sss=0.3, sss_r=(1.0, 0.9, 0.4))
M_SILK = principled("silk", (0.8, 0.8, 0.78), rough=0.6)
M_HASL = principled("hasl", (0.75, 0.75, 0.74), metal=1.0, rough=0.3)
M_TABLE = principled("table", (0.16, 0.09, 0.05), rough=0.45)

board_body.data.materials[0] = M_FR4
for o in mask: o.data.materials[0] = M_MASK
for o in silk: o.data.materials[0] = M_SILK
for o in copper: o.data.materials[0] = M_HASL
for o in mask + silk:   # lift flat films clear of the copper surface to avoid z-fighting (bottom films: down)
    zc = sum((o.matrix_world @ Vector(v)).z for v in o.bound_box) / 8
    o.location.z += (0.00002 if o in mask else 0.00004) * (1 if zc > 0.0008 else -1)

# Component materials: keep colours, fix the importer's metallic=1/rough=1.
for m in list(bpy.data.materials):
    if not m.name.startswith("mat_"):
        continue
    b = m.node_tree.nodes.get("Principled BSDF")
    c = tuple(b.inputs["Base Color"].default_value)[:3]
    greyish = max(c) - min(c) < 0.06 and max(c) > 0.4
    b.inputs["Metallic"].default_value = 1.0 if greyish else 0.0
    b.inputs["Roughness"].default_value = 0.35 if greyish else 0.4

# The 1206 cap model is orange; a real X5R 1206 is beige-brown.
bpy.data.materials["mat_13"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.32, 0.2, 1)

# Imported custom normals on the holder are garbage (crumpled-foil look): drop them, shade flat.
for name in ("BAT1",):
    o = bpy.data.objects[name]
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    if o.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in o.data.polygons: p.use_smooth = False
    o.select_set(False)

# A CR2032 in the holder (stainless, 20 x 3.2 mm), centred on the holder's origin.
bpy.context.view_layer.update()
bat = bpy.data.objects["BAT1"]
bc = bat.matrix_world.translation
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.01, depth=0.0032, location=(bc.x, bc.y, 0.00735 - 0.0003 - 0.0016))
cell = bpy.context.object
for p in cell.data.polygons: p.use_smooth = abs(p.normal.z) < 0.5   # smooth side, flat faces
# JISP is holes only on the real board (header not fitted): drop its model.
bpy.data.objects.remove(bpy.data.objects["JISP"])
cell.data.materials.append(principled("cell", (0.78, 0.78, 0.8), metal=1.0, rough=0.22))

# Holder body is white plastic (lets some light through); its contacts (mat_3) stay metal.
M_HOLDER = principled("holder", (0.86, 0.86, 0.83), rough=0.45, sss=1.0, sss_r=(1.5, 1.3, 1.1))
bo = bpy.data.objects["BAT1"]
bo.data.materials[[i for i, mm in enumerate(bo.data.materials) if mm.name == "mat_1"][0]] = M_HOLDER
bo.data.materials[[i for i, mm in enumerate(bo.data.materials) if mm.name == "mat_4"][0]] = M_HOLDER  # EasyEDA logo decal

# LEDs: lens (mat_8) becomes clear epoxy that emits; one material per seat so each can be switched. LED9 and LED0
# (the digits beside AUX and MODE) get their own layers, led9 and led0.
lname = lambda s: f"seat{s}" if 1 <= s <= 8 else f"led{s}"
seat_mats = {}
lens_area = None
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.startswith("LED"):
        seat = int(o.name[3])
        if seat not in seat_mats:
            m = principled(f"lens_seat{seat}", (0.95, 0.95, 0.95), rough=0.08, trans=1.0)
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Emission Color"].default_value = (*RED, 1)
            seat_mats[seat] = m
        idx = [i for i, mm in enumerate(o.data.materials) if mm.name.startswith("mat_8")][0]
        o.data.materials[idx] = seat_mats[seat]
        o.data.materials[[i for i, mm in enumerate(o.data.materials) if mm.name.startswith("mat_9")][0]] = \
            principled("die", (0.5, 0.1, 0.05), rough=0.4)
        if lens_area is None:  # top-facing area of the lens, in m^2 (world scale)
            s = o.matrix_world.to_scale()
            lens_area = sum(p.area for p in o.data.polygons if p.material_index == idx and p.normal.z > 0.7) * s.x * s.y

# Lambertian lens: on-axis intensity I = S * LUM * A / pi  (Blender W/sr; 683 lm/W)
LED_STRENGTH = math.pi * (LED_MCD / 1000 / 683) / (LUM * lens_area)
print(f"lens top area {lens_area*1e6:.3f} mm^2, emission strength {LED_STRENGTH:.0f}")

# --- room -------------------------------------------------------------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, -0.00001))
table = bpy.context.object
table.data.materials.append(M_TABLE)

# Ceiling panel: small-source approx E = P/(pi d^2)  ->  P = E/683 * pi d^2. Offset so it isn't straight down.
bpy.ops.object.light_add(type="AREA", location=(0.4, -0.3, CEIL_H))
ceil = bpy.context.object

def place_light(az_deg):
    # 50 deg up, 70 deg round from the viewer: its mirror image in the cell is well away from the camera.
    az, el, d = math.radians(az_deg + 70), math.radians(50), CEIL_H / math.sin(math.radians(50))
    ceil.location = (d * math.cos(el) * math.cos(az), d * math.cos(el) * math.sin(az), CEIL_H)
    ceil.rotation_euler = (Vector((0, 0, 0)) - ceil.location).to_track_quat("-Z", "Y").to_euler()
    # E at the board = L*A*cos(incidence)/d^2 = P/(pi d^2) * cos  ->  P
    ceil.data.energy = (ROOM_LUX * 0.8 / 683) * math.pi * d * d / math.sin(el)
ceil.data.shape = "RECTANGLE"; ceil.data.size = 1.2; ceil.data.size_y = 0.6
ceil.data.color = (1.0, 0.93, 0.85)    # warm white
d2 = 0.4 ** 2 + 0.3 ** 2 + CEIL_H ** 2
ceil.data.energy = (ROOM_LUX * 0.8 / 683) * math.pi * d2 / (CEIL_H / math.sqrt(d2))
ceil.rotation_euler = (Vector((0, 0, 0)) - ceil.location).to_track_quat("-Z", "Y").to_euler()

world = bpy.data.worlds.new("room"); sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.9, 0.88, 0.85, 1)
WORLD_STRENGTH = ROOM_LUX * 0.2 / 683 / math.pi   # ambient fill = 20% of the room light

# --- cameras -----------------------------------------------------------------------------------------------------
from mathutils import Matrix
bpy.context.view_layer.update()
BOARD = [Vector((sx * 0.0265, sy * 0.041, 0.0016)) for sx in (-1, 1) for sy in (-1, 1)]
TALL = [bpy.data.objects[f"SW{i}"].matrix_world.translation + Vector((0, 0, 0.005)) for i in (1, 4, 5, 8)]

def aim(c, loc, up):
    c.location = loc
    f = (Vector((0, 0, 0.003)) - loc).normalized()
    r = f.cross(Vector(up)).normalized()
    u = r.cross(f)
    c.rotation_euler = Matrix((r, u, -f)).transposed().to_euler()

def cam(name, az_deg, el_deg, dist, up=(0, 1, 0), fill=(0.88, 0.80)):
    """up=(0,1,0): board +y up the screen (site); up=(0,0,1): level horizon. Fits the board to `fill`."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    loc = Vector((dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el)))
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    sc.collection.objects.link(c)
    aim(c, loc, up)
    c.data.sensor_fit = "AUTO"; c.data.sensor_width = 36; c.data.lens = 100
    c.data["az"] = az_deg
    sc.camera = c
    rx, ry = sc.render.resolution_x, sc.render.resolution_y
    for _ in range(6):
        bpy.context.view_layer.update()
        pts = [world_to_camera_view(sc, c, p) for p in BOARD + TALL]
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)
        k = max((x1 - x0) / fill[0], (y1 - y0) / fill[1])
        c.data.lens /= k
        c.data.shift_x += ((x0 + x1) / 2 - 0.5) * rx / max(rx, ry) * k
        c.data.shift_y += ((y0 + y1) / 2 - 0.5) * ry / max(rx, ry) * k
    return c

def meta(c):
    sc.camera = c; bpy.context.view_layer.update()
    pr = lambda p: [round(v, 4) for v in (world_to_camera_view(sc, c, p).x, 1 - world_to_camera_view(sc, c, p).y)]
    sw = {f"seat{i}": pr(bpy.data.objects[f"SW{i}"].matrix_world.translation + Vector((0, 0, 0.005))) for i in range(1, 9)}
    sw["mode"] = pr(bpy.data.objects["SWMODE"].matrix_world.translation + Vector((0, 0, 0.0019)))
    sw["aux"] = pr(bpy.data.objects["SWAUX"].matrix_world.translation + Vector((0, 0, 0.0019)))
    return {"board": [pr(p) for p in (BOARD[1], BOARD[3], BOARD[2], BOARD[0])], "switch": sw,
            "size": [sc.render.resolution_x, sc.render.resolution_y]}

# --- render settings --------------------------------------------------------------------------------------------
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices: d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.denoiser = "OPTIX"
sc.cycles.max_bounces = 12
sc.cycles.blur_glossy = 1.0
sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
sc.render.film_transparent = False
sc.view_settings.view_transform = "Standard"
sc.view_settings.exposure = 0

def set_layer(layer):
    room = layer == "room"
    ceil.hide_render = not room
    bg.inputs["Strength"].default_value = WORLD_STRENGTH if room else 0.0
    for s, m in seat_mats.items():
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = \
            LED_STRENGTH if layer == lname(s) else 0.0

def render_layers(views, vnames, lnames):
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.exr_codec = "DWAA"
    for v in vnames:
        sc.camera = views[v]
        place_light(views[v].data["az"])
        json.dump(meta(views[v]), open(os.path.join(OUT, f"{v}.json"), "w"))
        sc.camera = views[v]
        for l in lnames:
            set_layer(l)
            sc.render.filepath = os.path.join(OUT, f"{v}_{l}.exr")
            bpy.ops.render.render(write_still=True)
            print("WROTE", sc.render.filepath)

LAYER_NAMES = ["room"] + [f"seat{s}" for s in range(1, 9)] + ["led9", "led0"]
pick = lambda spec, allv: list(allv) if spec == "all" else spec.split(",")

if MODE == "site":
    # One view for the website: straight above the board but tilted 25 deg towards the seats 4/5 end, so the
    # switch sides show and it reads as 3D while the grid stays square (left/right symmetric).
    sc.render.resolution_x, sc.render.resolution_y = 1000, 2000
    views = {"site": cam("site", -90, 65, 0.6)}
    render_layers(views, pick(VIEWS, views), pick(LAYERS, LAYER_NAMES))

elif MODE == "back":
    # The back, for the website's flip (AUX): the same camera as the site view, then the board turned over about its
    # long (y) axis, as a hand would flip it, lying face down level with its tallest part (the cell holder). Room light only.
    sc.render.resolution_x, sc.render.resolution_y = 1000, 2000
    c = cam("back", -90, 65, 0.6)
    bpy.context.view_layer.update()
    top = max((o.matrix_world @ Vector(v)).z for o in bpy.data.objects if o.type == "MESH" and o is not table for v in o.bound_box)
    piv = bpy.data.objects.new("flip", None); sc.collection.objects.link(piv)
    for o in (root, cell): o.parent = piv
    piv.rotation_euler = (0, math.pi, 0); piv.location.z = top
    sc.camera = c; place_light(c.data["az"]); bpy.context.view_layer.update()
    pr = lambda p: [round(v, 4) for v in (world_to_camera_view(sc, c, p).x, 1 - world_to_camera_view(sc, c, p).y)]
    json.dump({"board": [pr(Vector((p.x, p.y, top))) for p in (BOARD[1], BOARD[3], BOARD[2], BOARD[0])],
               "size": [sc.render.resolution_x, sc.render.resolution_y]}, open(os.path.join(OUT, "back.json"), "w"))
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "16"; sc.render.image_settings.exr_codec = "DWAA"
    set_layer("room")
    sc.render.filepath = os.path.join(OUT, "back_room.exr")
    bpy.ops.render.render(write_still=True)
    print("WROTE", sc.render.filepath)

else:
    # Movie / interactive file. Scene custom properties drive the lights, so they can be changed in Blender:
    #   led_mcd (per LED, at 100% duty), room_lux, seat1_on .. seat8_on (keyed: a light spinning round at full).
    MCD, LUX = float(os.environ.get("LED_MCD", "77")), float(os.environ.get("ROOM_LUX", "500"))
    sc["led_mcd"] = MCD; sc["room_lux"] = LUX
    k_led = LED_STRENGTH / LED_MCD           # emission strength per mcd
    for s, m in seat_mats.items():
        sc[f"{lname(s)}_on"] = 0.0
        sock = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        fc = sock.driver_add("default_value"); dr = fc.driver; dr.type = "SCRIPTED"
        for nm, path in (("mcd", '["led_mcd"]'), ("on", f'["{lname(s)}_on"]')):
            v = dr.variables.new(); v.name = nm; v.targets[0].id_type = "SCENE"; v.targets[0].id = sc; v.targets[0].data_path = path
        dr.expression = f"mcd * on * {k_led:.6f}"
    place_light(-30)
    k_room = ceil.data.energy / ROOM_LUX
    for target, sockpath, kk in ((ceil.data, "energy", k_room), (bg.inputs["Strength"], "default_value", WORLD_STRENGTH / ROOM_LUX)):
        dr = target.driver_add(sockpath).driver; dr.type = "SCRIPTED"
        v = dr.variables.new(); v.name = "lux"; v.targets[0].id_type = "SCENE"; v.targets[0].id = sc; v.targets[0].data_path = '["room_lux"]'
        dr.expression = f"lux * {kk:.9f}"
    # Eyes adapted to the room: 18% grey at room_lux shows as 18%.
    sc.view_settings.exposure = math.log2(683 * math.pi / max(LUX, 15))

    # Camera orbits once per height: low (seated, 15 deg), mid (35), high (65); 8 s each at 30 fps.
    FPS, SEG = 30, 240
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    pivot = bpy.data.objects.new("orbit", None); sc.collection.objects.link(pivot)
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(c)
    c.parent = pivot; c.data.sensor_width = 36; c.data.lens = 120
    sc.camera = c
    heights = [15, 35, 65]
    for i, el in enumerate(heights):
        f0 = 1 + i * SEG
        loc = Vector((0.6 * math.cos(math.radians(el)), 0, 0.6 * math.sin(math.radians(el))))
        aim(c, loc, (0, 0, 1))
        for f in (f0, f0 + SEG - 1):
            c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f)
        pivot.rotation_euler = (0, 0, 0); pivot.keyframe_insert("rotation_euler", frame=f0)
        pivot.rotation_euler = (0, 0, math.radians(360 * (SEG - 1) / SEG)); pivot.keyframe_insert("rotation_euler", frame=f0 + SEG - 1)
    for ob in (c, pivot):
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR" if ob is pivot else "CONSTANT"
    # Spin: one seat at a time at full, clockwise, 4 frames each (a lap every ~1 s).
    STEP = 4
    for f in range(1, len(heights) * SEG + 1, STEP):
        on = ((f - 1) // STEP) % 8 + 1
        for s in range(1, 9):
            sc[f"seat{s}_on"] = 1.0 if s == on else 0.0
            sc.keyframe_insert(f'["seat{s}_on"]', frame=f)
    for fc in sc.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
    sc.frame_start, sc.frame_end = 1, len(heights) * SEG
    sc.render.use_persistent_data = True

    # Switch height (BZCN TSF002 family: 4.3, 4.5, 5.0, 5.5 mm; only the plunger length differs, see design.md).
    # A shape key moves the plunger (everything above the dome tops, 3.8 mm over the board) up by 1 mm at value 1;
    # a driver sets it to (height - 5.0) from the scene property.
    sc["switch_height_mm"] = 5.0
    done = set()
    for i in range(1, 9):
        o = bpy.data.objects[f"SW{i}"]; me = o.data
        if me.name in done: continue
        done.add(me.name)
        if not me.shape_keys: o.shape_key_add(name="Basis")
        k = o.shape_key_add(name="plunger_up_1mm", from_mix=False)
        for v, kv in zip(me.vertices, k.data):
            if v.co.z > 0.0038: kv.co.z = v.co.z + 0.001
        k.slider_min, k.slider_max = -1.0, 1.0
        dr = k.driver_add("value").driver; dr.type = "SCRIPTED"
        v = dr.variables.new(); v.name = "h"; v.targets[0].id_type = "SCENE"; v.targets[0].id = sc; v.targets[0].data_path = '["switch_height_mm"]'
        dr.expression = "h - 5.0"
    sc.id_properties_ui("switch_height_mm").update(min=4.3, max=5.5, step=10, precision=1,
        description="Switch height, mm: 4.3, 4.5, 5.0 (on the board), 5.5. Plunger above the rim = height - 3.2")
    sc.id_properties_ui("led_mcd").update(min=0, max=300, description=(
        "Per LED at 100% (typical bin), one seat lit. 47 ohm per LED + 10 ohm shared: 77 fresh cell, 66 half-used, 52 at 2/3 used, "
        "62 from 3.3 V through the 47 ohm programmer resistor, 150-185 from 5 V. Old 270 ohm: 34 fresh, 32 half"))
    sc.id_properties_ui("room_lux").update(min=0, max=100000, description="Room light at the table: 2 dark, 50 dim bar, 150 home, 500 office, 10000 overcast outdoors")

    if MODE == "blend":
        sc.cycles.preview_samples = 64
        sc.cycles.use_preview_denoising = True
        for scr in bpy.data.screens:
            for area in scr.areas:
                if area.type == "VIEW_3D":
                    for sp in area.spaces:
                        if sp.type == "VIEW_3D":
                            sp.shading.type = "RENDERED"; sp.clip_start = 0.001
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "picker-lit.blend"), compress=True)
        print("SAVED blend")
    else:   # movie
        sc.cycles.samples = SAMPLES
        sc.render.image_settings.file_format = "FFMPEG"
        sc.render.ffmpeg.format = "MPEG4"; sc.render.ffmpeg.codec = "H264"
        sc.render.ffmpeg.constant_rate_factor = "HIGH"; sc.render.ffmpeg.ffmpeg_preset = "GOOD"
        sc.render.filepath = os.path.join(OUT, f"flyaround-{int(LUX)}lux-{int(MCD)}mcd.mp4")
        bpy.ops.render.render(animation=True)
        print("WROTE", sc.render.filepath)

print("EXPOSURE_SCALE", 0.18 / (0.18 * ROOM_LUX / 683 / math.pi))
