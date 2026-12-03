import math
import os
import bpy

W, H = 256, 64
CELLS = 2
HEAD_X = 0.88
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "public", "comet-atlas.png")


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def comet(px, py):
    x = px / W
    y = py - H / 2
    head = HEAD_X * W
    d = head - px
    r_head = math.hypot(px - head, y)
    core = math.exp(-(r_head / 3.2) ** 2)
    halo = 0.55 * math.exp(-(r_head / 8.5) ** 2)
    brightness = halo + core
    if d > 0:
        along = d / head
        ion_w = 1.1 + 1.6 * along
        ion = 0.8 * math.exp(-(y / ion_w) ** 2) * math.exp(-along * 3.2) * smooth(0, 0.03, along)
        bend = 20.0 * along ** 2
        dust_w = 3.0 + 12.0 * along
        dust = 0.42 * math.exp(-((y - bend) / dust_w) ** 2) * math.exp(-along * 2.4) * smooth(0, 0.08, along)
        brightness += ion + dust
    edge = smooth(0.0, 0.04, x) * smooth(0.0, 0.12, 1.0 - abs(y) / (H / 2))
    return min(1.0, brightness * edge), min(1.0, core * 1.2)


def meteor(px, py):
    x = px / W
    y = py - H / 2
    head = HEAD_X * W
    d = head - px
    along = d / head
    if d < 0:
        r = math.hypot(px - head, y)
        return 0.9 * math.exp(-(r / 3.0) ** 2), math.exp(-(r / 2.2) ** 2)
    width = 1.6 + 1.4 * along
    line = math.exp(-(y / width) ** 2) * (1 - along) ** 1.7
    head_glow = math.exp(-(math.hypot(d, y) / 4.0) ** 2)
    edge = smooth(0.0, 0.04, x)
    return min(1.0, (line * 0.85 + head_glow) * edge), min(1.0, head_glow)


def main():
    img = bpy.data.images.new("comet_atlas", W * CELLS, H, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    pixels = [0.0] * (W * CELLS * H * 4)
    for cell, fn in enumerate((comet, meteor)):
        for py in range(H):
            for px in range(W):
                r, g = fn(px, py + 0.5)
                i = ((py * W * CELLS) + cell * W + px) * 4
                pixels[i] = r
                pixels[i + 1] = g
                pixels[i + 2] = 0.0
                pixels[i + 3] = 1.0
    img.pixels[:] = pixels
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.display_settings.display_device = "sRGB"
    scene.render.dither_intensity = 0.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    img.filepath_raw = os.path.normpath(OUT)
    img.file_format = "PNG"
    img.save_render(img.filepath_raw, scene=scene)
    print("wrote", img.filepath_raw)


main()
