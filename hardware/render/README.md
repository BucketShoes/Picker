# Lit renders

Path-traced renders of the board with its own LEDs as the light (Blender 4.0, Cycles, OptiX). Each seat's LEDs are
rendered alone in the dark, plus one render with only the room light. Light adds, so any mix of seats, brightness and
room light is exact: `mix.py` does it offline; the site (`docs/index.html`, playable picker) does it live in WebGL.
For looking at the board, use the interactive Blender file (below): Cycles renders the LEDs in real time there.

```
kicad-cli pcb export glb -f --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask -o board.glb ../pcb/picker-box.kicad_pcb
blender -b -P scene.py -- board.glb out_site site all all 2048     # the website's view: 11 layers + site.json
blender -b -P export_web.py -- out_site ../../docs/board 7.15 88   # EXR -> WebP (x/(1+x) encoded)
blender -b -P scene.py -- board.glb out_back back all room 2048  # the back (AUX flips the site to it): back_room + back.json; env KICAD_CLI
blender -b -P export_web.py -- out_back ../../docs/board 7.15 88
blender -b -P scene.py -- board.glb out blend                      # out/picker-lit.blend: interactive (see below)
blender -b -P scene.py -- board.glb out movie all all 256          # fly-around MP4; env ROOM_LUX, LED_MCD
blender -b -P mix.py -- out_site/site_ still.png 7.15 "room=1,seat3=1"
```

**Interactive file** (`out/picker-lit.blend`, not committed): open it, hover the 3D view and press Z then Rendered (it opens in
Rendered already), orbit with the middle mouse, Space plays the spinning light and camera orbit; Numpad 0 looks through the
movie camera. Scene properties (Properties > Scene > Custom Properties): `led_mcd` per LED at 100%, `room_lux`, `seat1_on`..
`seat8_on` (keyed for the spin; delete their keys to set them by hand), `switch_height_mm` (4.3, 4.5, 5.0, 5.5; moves
only the plunger). Hover a property for the brightness values per resistor and cell state.

- Use absolute paths for the folders. Blender sometimes crashes on exit (or at the start of a run) after writing; re-run that view.
  On 25 Dec 2026, rendering all 11 site layers in one run left 8 of them grainy (about twice the file size), as if not denoised;
  rendered one at a time (the layer's name in place of the second `all`) they came out clean.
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
- The site's image set (docs/board, about 0.5 MB) is committed only after it has been checked.
- The back view turns the board over about its long side, face down level with the cell holder, room light only. KiCad 10's
  GLB export loses the bottom mask when B.Mask has drawn polygons (the tentacle art's openings: 0.3 mm^2 of mask instead of
  the board), so back mode exports the board again without them (needs kicad-cli; set KICAD_CLI to its path), takes that
  mask and cuts the openings and the JISP drills into it. The Gerbers are plotted separately and are not affected by this.
