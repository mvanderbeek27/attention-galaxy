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

_Agent B fills this section._

## Gas clouds and galactic disk

_Agent C fills this section._

## Asteroid belt

`rocks.py` builds `rocks.blend` and `frontend/public/rocks.glb` (about 48 KB): seven rock variants,
each a squashed, randomly displaced icosphere (80 flat-shaded triangles), one named mesh per
variant, positions and normals only, no Draco. Re-bake:

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python attention-galaxy/assets/rocks.py
```

`src/galaxy/AsteroidBelt.tsx` loads it with `GLTFLoader` and draws about 2,000 rocks as one
instanced draw per variant (about 160k triangles). Each instance carries its orbit angle, radius,
height, size and tumble axis/speed as attributes, and the vertex shader does all motion from
`uTime`: Kepler orbit (angular speed proportional to r^-1.5, `OUTER_PERIOD_SECONDS` = 420 for the
ring radius) plus a tumble. `uReduced` freezes it at t = 0. Rocks shrink to nothing between 22
and 60 units from the camera, so none fills the screen when the camera orbits through the ring.

Knobs at the top of the file: `ROCK_COUNT`, `RING_RADIUS`, `RING_SPREAD`, `RING_HEIGHT`, the tilt
constants, `OUTER_PERIOD_SECONDS`, the fade range, `rockSize`, and the two albedo colours and
light weights in `FRAG`. Rocks stay dark (display values under about 0.2) so they never bloom.

Gotcha: `GLTFLoader` can hand back interleaved attributes, so the geometry is repacked by hand
rather than cloned.

## Comets and meteors

_Agent E fills this section._

## Low-priority baking on the laptop

_Filled in at merge time._

