# Lit renders

Path-traced renders of the board with its own LEDs as the light (Blender 4.0, Cycles, OptiX). Each seat's LEDs are
rendered alone in the dark, plus one render with only the room light. Light adds, so any mix of seats, brightness and
room light is exact: `mix.py` does it offline; the site (`docs/index.html`) does it live in WebGL, as a playable
picker. `viewer.html` is the first landscape previewer (its images aren't kept).

```
kicad-cli pcb export glb -f --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask -o board.glb ../pcb/picker-box.kicad_pcb
blender -b -P scene.py -- board.glb out all all 2048            # 5 views x (room, seat1..8) -> linear EXR + <view>.json
blender -b -P export_web.py -- out ../../docs/board 7.15 88     # EXR -> WebP for the site, x/(1+x) encoded
blender -b -P mix.py -- out/over_ still.png 7.15 "room=1,seat3=1"
```

- Use absolute paths for the folders. Blender sometimes crashes on exit (or at the start of a run) after writing; re-run that view.
- 7.15 is the exposure that shows 18% grey at 300 lux as 0.18 (scene.py prints it).
- Physical numbers are at the top of `scene.py`: 46 mcd per LED (KT-0603R rev A.0: 145-300 mcd at 20 mA, sec. 5; relative
  intensity about 0.22 at 4 mA, sec. 7 curve; 2θ½ 120°, Lambertian), 300 lux room. The site rescales both (bins 145/210/300,
  rooms 2 to 100,000 lux). Materials are estimates.
- Views are portrait with the board's +y up the screen; each writes `<view>.json` with the projected board corners and
  switch centres (0-1, y down), which the site uses to place the touch grid and MODE.
- The room light sits 70° round from each view's camera so the cell's mirror top doesn't reflect it into the lens.
- Model fixes made in the script: the holder's imported normals are dropped and its body is white translucent plastic
  (contacts metal, EasyEDA logo decal covered); the 1206 cap is recoloured; a CR2032 is added, held up by the holder with
  its top 0.3 mm below the holder's; the JISP header is removed (holes only on the real board).
- The WebP set for 5 views is a few MB; check its size before committing it.
