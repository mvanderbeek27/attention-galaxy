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
