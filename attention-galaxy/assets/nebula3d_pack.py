import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.normpath(os.path.join(HERE, "..", "frontend", "public"))
FRAMES = os.path.expanduser("~/.cache/galaxy-bake/nebula3d/frames")

GRID = 8
CELL = 256
NEBULA_COUNT = 3
VIEWS = GRID * GRID
EMISSION_PEAK = 0.95
PEAK_PERCENTILE = 99.7
WEBP_QUALITY = 90


def load_frame(number):
    image = bpy.data.images.load(os.path.join(FRAMES, f"frame_{number:04d}.png"))
    image.colorspace_settings.name = "Non-Color"
    image.alpha_mode = "CHANNEL_PACKED"
    pixels = np.empty(CELL * CELL * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(CELL, CELL, 4)


def pack_nebula(nebula):
    light = np.zeros((GRID * CELL, GRID * CELL, 2), dtype=np.float32)
    alpha = np.zeros((GRID * CELL, GRID * CELL), dtype=np.float32)
    for view in range(VIEWS):
        i, j = view % GRID, view // GRID
        frame = load_frame(nebula * VIEWS + view + 1)
        rows = slice(j * CELL, (j + 1) * CELL)
        cols = slice(i * CELL, (i + 1) * CELL)
        coverage = np.clip(frame[..., 3], 0.0, 1.0)
        light[rows, cols, 0] = frame[..., 0] * coverage
        light[rows, cols, 1] = frame[..., 1] * coverage
        alpha[rows, cols] = coverage
    scale = EMISSION_PEAK / max(float(np.percentile(light[..., 0], PEAK_PERCENTILE)), 1e-4)
    atlas = np.ones((GRID * CELL, GRID * CELL, 4), dtype=np.float32)
    atlas[..., 0] = np.clip(light[..., 0] * scale, 0.0, 1.0)
    atlas[..., 1] = alpha
    atlas[..., 2] = np.clip(light[..., 1] * scale, 0.0, 1.0)
    return atlas


def save_atlas(nebula, atlas):
    size = GRID * CELL
    image = bpy.data.images.new(f"nebula3d-{nebula}", size, size, alpha=False, float_buffer=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(atlas.reshape(-1))
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = WEBP_QUALITY
    scene.render.image_settings.color_mode = "RGB"
    image.save_render(os.path.join(PUBLIC, f"nebula3d-{nebula}.webp"), scene=scene)
    bpy.data.images.remove(image)


def main():
    for nebula in range(NEBULA_COUNT):
        save_atlas(nebula, pack_nebula(nebula))


main()
