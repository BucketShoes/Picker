# EXR layers -> WebP for the site (docs/board), HDR-safe and invertible:
#   x = linear * exposure;  y = (x / (1 + x)) ** (1/2.2)     decode: r = y ** 2.2;  x = r / (1 - r)
# blender -b -P export_web.py -- indir outdir exposure quality
import bpy, sys, os, glob, shutil, numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
IN, OUT, EXP, Q = a[0], a[1], float(a[2]), int(a[3])
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
s = sc.render.image_settings
s.file_format = "WEBP"; s.quality = Q; s.color_mode = "RGB"
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
sc.view_settings.exposure = 0; sc.view_settings.gamma = 1
for f in sorted(glob.glob(os.path.join(IN, "*.exr"))):
    img = bpy.data.images.load(f)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px)
    x = np.clip(px.reshape(h, w, 4)[..., :3] * EXP, 0, None)
    y = np.power(x / (1 + x), 1 / 2.2)
    out = bpy.data.images.new("o", w, h, alpha=False)
    out.colorspace_settings.name = "sRGB"
    out.pixels.foreach_set(np.concatenate([y, np.ones((h, w, 1), np.float32)], 2).ravel())
    name = os.path.splitext(os.path.basename(f))[0]
    out.save_render(os.path.join(OUT, name + ".webp"), scene=sc)
    bpy.data.images.remove(out); bpy.data.images.remove(img)
    print("WEBP", name)
for j in glob.glob(os.path.join(IN, "*.json")):
    shutil.copy(j, OUT)
