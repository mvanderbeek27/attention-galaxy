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

The nebula drifts and two depth layers sit in front of it.

**Bake** (`assets/bake_sky.py`, run against `nebula.blend`; it renders the nebula at 1024×512, 12 samples, then
derives both outputs with numpy):

```bash
~/.cache/galaxy-bake/bake.sh attention-galaxy/assets/nebula.blend --python attention-galaxy/assets/bake_sky.py
```

- `frontend/public/nebula-flow.png` (512×256, ~70 KB, lossless data texture): RG is flow in -1..1 mapped to 0..1,
  equirectangular like the nebula. It is the curl of the blurred density (divergence-free, follows the contours)
  plus a constant drift along +u, faded toward the poles. Knobs at the top of the script: `DRIFT`,
  `CURL_WEIGHT`, `BLUR_FLOW`.
- `frontend/public/wisps.webp` (1024×512, ~36 KB): thin filaments, the high-pass of the same render. Knobs:
  `BLUR_WISP`, `WISP_GAIN`, `WISP_CUTOFF`, `WISP_CEILING`. Stored bright; the app scales it by `WISP_GAIN` in `NearSky.tsx`.

**Flow in the shader** (`BACKDROP_FRAG`): classic two-phase advection, two lookups offset by `flow * (phase - 0.5)`,
phases half a cycle apart, crossfaded by a triangle weight. `CYCLE_SECONDS` (40) sets the loop and `FLOW_REACH`
the displacement (about 5° of sky at full flow). The distortion fades out above latitude ~37° to the poles.
With `uReduced` set there is no advection. Re-baking changes the look of the drift only; keep the flow texture
horizontally periodic (the FFT blur makes it so).

**`NearSky.tsx`** (gated by `?scenery=0`): wisps on a world-fixed sphere (radius 1250, additive, no depth), drifting
one turn per 15 minutes, which gives parallax against the camera-locked haze; and 400 dust specks in a 180-600 shell with a
sine drift (loops), size attenuation, and a fade under ~110 units from the camera. `?bg=0` turns off only the
backdrop (and its flow). A missing texture logs one warning and that layer is skipped.

## Galaxy spin and source gate bodies

_Agent B fills this section._

## Gas clouds and galactic disk

_Agent C fills this section._

## Asteroid belt

_Agent D fills this section._

## Comets and meteors

`comet_atlas.py` → `frontend/public/comet-atlas.png` (512×64, two 256×64 cells, ~5 KB). Left cell: a
comet (bright head, straight narrow ion tail, broader curved fainter dust tail). Right cell: a
meteor (thin streak with a hot head). Both put the head at 88% of the cell width, tail to the
left. Data texture like the sprites: R = brightness, G = head core (pushed toward white), saved
Raw with no dither and loaded with no sRGB decode. The script computes the pixels itself and
needs no render, so it runs in a second:

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python attention-galaxy/assets/comet_atlas.py
```

The shapes are the functions `comet` and `meteor` in the script (tail widths, decay, the dust
tail's `bend`). Keep the dust tail inside the cell's rows so mipmaps don't bleed.

`src/galaxy/Comets.tsx` owns a pool of 8 camera-facing quads in one draw call (3 comets, 5
meteors); the shader walks each along a quadratic path from `uTime`, so the CPU only writes a pool
slot when an event happens. Events are never random:

- A comet launches when `runtime.slotBirth[slot]` changes (about 450 units out on the camera's
  side, 55 to 80 degrees off the view axis, curved path, 2.2 s ease-out, topic colour, fades out
  on arrival so the birth ring takes over). At most 3 in flight; extra births are skipped.
- While `runtime.spiking >= 0`, one faint white-ish meteor skims past that topic every 2 to 4 s.
- Reduced motion: nothing launches. `?scenery=0` / `?bg=0` turn it off.

Knobs are the constants at the top of `Comets.tsx` (`COMET_RADIUS`, `COMET_SECONDS`,
`COMET_LENGTH`, `METEOR_LENGTH`, the two intensities).

## Low-priority baking on the laptop

_Filled in at merge time._

