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

Two faint, slow pieces of scenery, both drawn with additive or premultiplied blends below the bloom
threshold and skipped by `?scenery=0` / `?bg=0`.

### `clouds.blend` → `frontend/public/gas-clouds.webp` (`src/galaxy/GasClouds.tsx`)

Six cloud shapes in a 3×2 atlas of 256 px cells, top-left first: pillar, bubble shell, wispy wing,
dark globule, filaments, hazy blob with a dust lane. `clouds.py` builds each as a volume (noise-shaped
density in a sphere, seen through an orthographic camera) and renders three Cycles passes on the
CPU: emission, a warm-weighted emission, and transmittance through an absorbing volume on a white
world. It combines them into an RGB data WebP (quality 92): R = emission (each cell normalised to 0.95), G =
dust opacity (1 - transmittance), B = emission times a warm/cool mix (the shader divides B by R to
get the mix). Content stays inside each cell's inscribed circle, so the app rotates it freely.

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python attention-galaxy/assets/clouds.py
```

It takes about 4 minutes on the laptop. Knobs are `SAMPLES`, `EMIT_SCALE`, `ABSORB_SCALE` and the
per-shape functions in `clouds.py`. In the app, `CLOUDS` in `GasClouds.tsx` lists the eight
billboards (direction, distance 500 to 820, size, cell, two tints, gain, dust, spin direction),
`EMISSION_GAIN` and `DUST_STRENGTH` set the overall strength. One instanced draw uses premultiplied
blending (`ONE, ONE_MINUS_SRC_ALPHA`): the colour adds light and the alpha darkens what was drawn
before it. The clouds draw at `renderOrder -0.5`, after the nebula and before stars and data, so dust
darkens the nebula but stars (renderOrder 0) still draw over it. Each cloud turns once per 600 s
(sign alternates) and fades out as the camera comes within about 0.3 to 0.85 of its size.

### `disk.blend` → `frontend/public/galactic-disk.webp` (`src/galaxy/GalacticDisk.tsx`)

A top-down two-arm spiral on plain nodes (log-spiral cosine phase, noise clumps, dust lanes offset
from the arms), 1024², emission plane through an orthographic camera, `Raw` view transform. R is
the disk light with the dust lanes cut out, G is the bulge. A horizontal plane of radius 260 shows
it additively with no depth write, spinning once per 600 s; the shader fades the centre to 40% and
fades to nothing as the view goes edge-on. Re-bake in a few seconds:

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python attention-galaxy/assets/disk.py
```

Knobs: `ARMS` and `WIND` in `disk.py`; `ARM_GAIN`, `BULGE_GAIN` and the two tints in the component.

Gotcha: `--factory-startup` brings the default cube and light into the scene, so `disk.py` deletes
every object first.

## Asteroid belt

_Agent D fills this section._

## Comets and meteors

_Agent E fills this section._

## Low-priority baking on the laptop

_Filled in at merge time._

