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

On the laptop (about 1 GB of RAM free on a busy day, swap often full), every bake, build and
headless-browser check went through one wrapper so it never competed with other work:

```bash
flock ~/.cache/galaxy-bake/heavy.lock \
  systemd-run --user --scope --quiet --collect --expand-environment=no \
    -p CPUWeight=idle -p IOWeight=1 -p MemoryHigh=1100M -p MemoryMax=1400M -p MemorySwapMax=0 \
  choom -n 1000 -- chrt --idle 0 ionice -c3 nice -n 19 blender --background -t 4 <file.blend> --python <script.py>
```

- `flock` runs one heavy job at a time, so parallel work queues instead of piling up in RAM.
- `chrt --idle` (SCHED_IDLE) only uses CPU nothing else wants; `ionice -c3` does the same for disk.
- The scope caps memory with no swap, and `choom -n 1000` makes the kernel's OOM killer pick the
  bake first if the whole machine runs short.
- `--expand-environment=no` matters: without it systemd-run expands `$` in the command line, so a
  shell snippet like `$$` arrives as `$`.

Every bake command in the sections above can be prefixed this way.


## 3D nebulae (octahedral impostors)

Three path-traced volumes (a bipolar hourglass with a bright ring waist, a filamentary
supernova-remnant shell, a group of dark pillars with glowing rims) baked as octahedral
impostors: 64 orthographic views each, so `DeepNebulae.tsx` can blend the views nearest the
camera's direction and the nebula really turns as you orbit, for one quad each.

Rebake:

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python assets/nebula3d_scene.py
render-on-pc render assets/nebula3d.blend -a -o ~/.cache/galaxy-bake/nebula3d/frames
~/.cache/galaxy-bake/bake.sh --background --factory-startup --python assets/nebula3d_pack.py
```

The first builds and saves `nebula3d.blend` without rendering; frame `n * 64 + k + 1` is view `k`
of nebula `n` (keyframed camera and `hide_render`, constant interpolation). The render takes about
3 minutes on the RX 6700 XT. The pack step writes `frontend/public/nebula3d-{0,1,2}.webp`
(2048 x 2048, about 0.7 MB in all).

- View layout: an 8 x 8 grid of 256 px cells; cell `(i, j)` looks from `octDecode((i + 0.5) / 8, (j + 0.5) / 8)`
  at the centre. Decode: `e = 2uv - 1`, `z = 1 - |ex| - |ey|`, fold when `z < 0`, direction `(ex, z, ey)`
  with +Y up. Cell `(i, j)` sits at uv `[i/8, (i+1)/8] x [j/8, (j+1)/8]`, row 0 at the bottom.
- Up-vector rule: view up is +Y projected perpendicular to the view direction (-Z when within
  0.999 of the Y axis), right is `up x direction`. The shader uses the same rule, and projects the
  camera-facing quad onto each blended view's own basis, so camera roll needs no extra handling.
- Channels: R = emission, G = dust opacity (1 - transmittance), B = emission times warm/cool mix
  (the shader divides B by R). Emission and dust come from one Cycles pass (RGBA, film transparent,
  emission colour `(1, warmth, 0)`); the pack step premultiplies and normalises R to the
  99.7th percentile.
- Knobs: `SAMPLES`, `GRID`, `CELL`, `ORTHO_SCALE` and the shape functions in `nebula3d_scene.py`;
  `EMISSION_GAIN`, `DUST_STRENGTH`, `NEBULAE` (direction, distance, size, tilt, tints) and
  `SPIN_SECONDS` in `DeepNebulae.tsx`. The blend is the three-view triangle of standard octahedral
  impostors (3 texture fetches per pixel); the camera's direction to the nebula centre picks the
  views, so moving, not just turning, changes the shape.

<!-- section break -->

## Black hole

`frontend/src/galaxy/BlackHole.tsx` is a Schwarzschild black hole far out in the upper right of the
home view (centre `(420, 245, -690)`, Schwarzschild radius 10 world units). It is not a sprite: one
camera-facing quad runs a ray march per pixel (up to 72 steps) that bends each view ray with the
photon-orbit acceleration `-1.5 h² r / |r|⁵` (units of the Schwarzschild radius). Where a ray crosses
the disk plane between 3 and 12 radii it picks up disk light; rays that fall inside radius 1 are the
shadow; rays that escape look up the nebula backdrop (`nebula.webp`, same mapping and gain as
`Backdrop.tsx`) and a hashed star field in their bent direction. So the far side of the disk arches
over the shadow, a thin second image sits under it, and the photon ring shows up on its own.

The disk light is Doppler-beamed and gravitationally redshifted (`shift³`: the approaching side is
brighter and whiter, the receding side dull and red), turns at the Kepler rate (`r^-1.5`, two
cross-faded phases like the nebula flow, `CYCLE` 7 s), and is driven by the **dust rate**: Bluesky plus
Wikipedia items per second times `unassigned_share`, the posts that joined no topic. More noise, a
brighter and faster disk (`FULL_DRIVE_DUST_RATE`, eased over 3 s). Colours stay pale gold-white and
rust, away from the Wikipedia amber.

Blending is premultiplied: the shadow and the lensed sky replace what is behind out to an impact
parameter of about 4.5 radii and fade to the real scene by 11, so the wisps and clouds around it are
not cut off. It writes no depth; the stars draw first (`renderOrder` -0.45) so the shadow covers the
ones behind it. Reduced motion stops the disk.

### `blackhole.blend` → `frontend/public/accretion-disk.png`

`blackhole_disk.py` builds the disk as a Principled Volume in a cylinder: 4D noise on (cos φ', sin φ',
z) with `W = ln r`, where φ' winds with `ln r` (`SPIRAL`), so the clumps stretch into a spiral of streaks and
are seamless all the way round. It flares with radius and has a point light at the centre for
self-shadowing. Rendered top-down, orthographic, film transparent, 1024² at 384 samples with
Cycles on the gaming PC (about 2 minutes):

```bash
~/.cache/galaxy-bake/bake.sh --factory-startup --python attention-galaxy/assets/blackhole_disk.py
render-on-pc render attention-galaxy/assets/blackhole.blend -f 1 -o ~/.cache/galaxy-bake/blackhole/frames
python3 attention-galaxy/assets/blackhole_pack.py ~/.cache/galaxy-bake/blackhole/frames/frame_0001.png attention-galaxy/frontend/public/accretion-disk.png
```

The pack step reads the 16-bit render with OpenImageIO (PIL drops RGBA to 8 bits) and unwraps it to
polar coordinates, 1024 (angle) × 128 (radius 3 to 12). Channels: R = emission divided by its ring's
mean (structure only; the shader applies the radial heat profile itself, so the outer disk doesn't band),
G = opacity from the render's alpha, B = the ring means (unused, kept for tuning). It has no mipmaps:
it is sampled inside the ray loop, where texture derivatives are meaningless.

<!-- section break -->

## Galaxy collisions

A one-shot animation played at the survivor's position when two topics merge: two galaxies swing past each other, throw out tidal tails and coalesce over about 5 s (`Collisions.tsx`, event-driven from `runtime.mergeInto`). It is a 32-frame flipbook baked from a restricted N-body simulation.

```
python3 collision_sim.py
~/.cache/galaxy-bake/bake.sh --factory-startup --python collision_scene.py
render-on-pc render collision.blend -a -o ~/.cache/galaxy-bake/collision/frames
python3 collision_pack.py
```

- `collision_sim.py` (numpy): two softened point-mass cores on a bound elliptical encounter, a disk of test particles around each (disk B tilted), leapfrog. Saves frames, labels and core positions to `~/.cache/galaxy-bake/collision/collision.npz`. Knobs: `PERICENTER`, `START_DISTANCE`, `ECCENTRICITY`, `TILT_B_DEGREES`, `DISK_OUTER`, `TIME_SPAN`, `PARTICLES_PER_DISK`.
- `collision_scene.py` builds `collision.blend` (about 50 MB, git-ignored; rebuild it): one tiny-triangle mesh per frame with `hide_render` keyframed, emission through a Mix with Transparent so overlaps add, orthographic camera at a fixed tilt, Raw view transform, 256 px cells. No render happens in it, and no OSL, so it renders on the PC's GPU (about 15 s for all frames).
- Channels: R = light from galaxy A, G = light from galaxy B, B = knots (local particle density in the view plane, plus the two cores). The shader tints R with the absorbed topic's colour, G with the survivor's, and pushes B toward white.
- `collision_pack.py` tiles the frames into `frontend/public/collision-atlas.png` (8x4 cells of 256 px), normalises each channel over the whole sequence and quantises to 6 bits. Knobs: `PERCENTILE`, `GAMMA`. Brightness and size knobs live at the top of `Collisions.tsx`; knot threshold and speck opacity at the top of `collision_scene.py`.
