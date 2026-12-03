# Assets

## `nebula.blend` → `frontend/public/nebula.webp`

The faint nebula behind the stars (`src/galaxy/Backdrop.tsx`). It's a world shader only, with
no geometry: layered noise on the view direction (so it's seamless on the sphere), domain-warped,
gathered into a wavy band, and cut by dust lanes. It's rendered through an equirectangular
panoramic camera with Cycles on the CPU (2048×1024, 16 samples, ~20 s).

Re-render it after changing the node tree:

```bash
blender --background attention-galaxy/assets/nebula.blend --python-expr "import bpy; bpy.ops.render.render(write_still=True)"
```

The output path is set in the file (`//../frontend/public/nebula.webp`, WebP quality 80, ~60 KB).
The node labels name each knob: `band width`, `band mask`, `density ramp`, `filament lanes`,
`cloud lanes`, `hue ramp`, `hue`, `cores`.

**Brightness is split between Blender and the app.** The image is stored bright on purpose
(Background strength 3.5, peak ≈ 0.95 after the Standard view transform), so its 8-bit steps
stay fine. The shader then scales it down (`GAIN` in `Backdrop.tsx`) and adds the clear colour
`#05060a`. To make the haze fainter or stronger, change `GAIN` and leave the render alone. Keep
most pixels near `#05060a`: the topics are the hero.

The app loads the image as `LinearSRGBColorSpace` (no decode) because the Canvas runs
`linear flat` and every shader writes display values directly.

## `sprites.blend` → `frontend/public/star-sprites.png`, `galaxy-sprites.png`

Point sprites for the scene, each drawn by an OSL script (text blocks `star_sprite.osl` and
`galaxy_sprite.osl`) on flat emission planes, seen through an orthographic camera. Cycles on the
CPU takes a second or two. Two scenes:

- **Stars** (128×64): two 64 px cells. On the left is the Bluesky post, a soft round star with
  faint diffraction spikes. On the right is the Wikipedia edit, a diamond like the legend's, with a
  diagonal glint.
- **Galaxies** (512×512): 2×2 cells of 256 px, top-left first: spiral, elliptical, barred spiral,
  edge-on with a dust lane. Each topic slot gets one of these, a colour and an angle
  (`src/galaxy/topicStyle.ts`).

These are **data textures**, saved as lossless PNG: R is the body, which the app tints, and G is the hot core, which it
pushes toward white. Each scene renders with the `Raw` view transform and no dither, and the app
loads them with no sRGB decode. Content stays inside each cell's inscribed circle, so the app can
rotate a galaxy freely and mipmaps don't bleed between cells.

Re-render both after editing a script:

```bash
blender --background attention-galaxy/assets/sprites.blend --python-expr "import bpy; [bpy.ops.render.render(write_still=True, scene=s.name) for s in bpy.data.scenes]"
```

The compiled OSL bytecode is stored in the file, so rendering needs no compiler. After editing a
script in Blender's text editor, press the script node's update button to recompile it. In the
Claude connector's background Blender that button can't run, because the connector's Python
environment can't load `oslquery`; compile with `cycles.osl.update_internal_script` and set the
node's `bytecode` and `bytecode_hash` by hand.

## Sky motion: nebula flow map and near layers

_Agent A fills this section._

## Galaxy spin and source gate bodies

**Galaxy atlas, third channel.** `galaxy_sprite.osl` (source of the `galaxy_sprite.osl` text block in
`sprites.blend`) now writes B = dust lanes next to R = body and G = core; R and G are byte-identical
to before. Spirals and barred spirals have lanes on the inner edge of the arms (bar edges too);
the elliptical and edge-on cells have none (the edge-on lane is already baked into R). Re-bake with:

```bash
~/.cache/galaxy-bake/bake.sh attention-galaxy/assets/sprites.blend --python attention-galaxy/assets/galaxy_dust.py
```

The script follows the OSL workaround above: it compiles the file with `update_internal_script` and
sets `bytecode` and `bytecode_hash` on the four galaxy materials by hand (the "Python script error in
CYCLES.update_script_node" line it prints is the failed oslquery update and is harmless).

**Spin** (`ClusterGlows.tsx`, `topicStyle.ts`, `GLOW_*` in `shaders.ts`). Each slot integrates its own
angle on the CPU (`theta += 2*pi*speed*dt`, wrapped to one turn), so speed changes never jump the picture.
Speed eases (4 s) toward a goal set from the snapshot: one turn per 210 s at rest up to one per 40 s for
the busiest topic, scaled by the topic's `rate` relative to the busiest and by how busy that one is
(`BUSY_RATE`). `SHAPE_SPIN` scales it per shape: spiral and barred 1, elliptical 0.15, edge-on 0. The
shader adds `theta` to the fixed per-slot angle (`aSpin` attribute). The core layer (G) turns by
`theta + 0.45*sin(theta)`, so it leads and lags the arms but can never wind up. B darkens R by up to 60%
and G by 40%. Reduced motion writes 0 to `aSpin`, so the fixed angle stays.

**Source gate bodies** (`GateBodies.tsx`, `GATE_*` shaders, `public/gate-bodies.png`). A 1024x512 flipbook:
16 frames (4x4 cells of 128 px, row-major from top-left) of a pulsar in the left four columns and an
accretion disk in the right four. R = steady body, G = driven emission (jets and beam / disk swirl), B =
glare (the disk's has a diamond hint). Frame N flows into N+1 and frame 15 into 0. The shader tints it
(Bluesky `#4aa3ff`, Wikipedia `#f5b041`), cross-fades neighbouring frames (pulsar loop 5 s, disk 9 s),
and scales G, B and overall alpha with an eased drive (0.1 stalled to 1 busy) taken from the status
message's `sources.*.rate` (items/s; full drive at 20/s Bluesky, 4/s Wikipedia). No status for 6 s or
`connected: false` reads as stalled. Quad size is 17 world units so it sits inside the 26-unit rings.
Reduced motion holds frame 0.

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python attention-galaxy/assets/gate_bodies.py
python3 attention-galaxy/assets/gate_pack.py attention-galaxy/frontend/public/gate-bodies.png
```

`gate_bodies.py` builds `gate-bodies.blend` from `gate_body.osl` (the shader derives the cell, frame
and kind from the position on one plane) and renders it Raw. `gate_pack.py` drops the PNG to 6 bits per
channel (about 190 KB down to 123 KB); skip it if size doesn't matter. Knobs: `CORE_LEAD`, `SHAPE_SPIN`,
the speed constants at the top of `ClusterGlows.tsx`, `BODY_WORLD_SIZE` and the full-drive rates in
`GateBodies.tsx`.

## Gas clouds and galactic disk

_Agent C fills this section._

## Asteroid belt

_Agent D fills this section._

## Comets and meteors

_Agent E fills this section._

## Low-priority baking on the laptop

_Filled in at merge time._

