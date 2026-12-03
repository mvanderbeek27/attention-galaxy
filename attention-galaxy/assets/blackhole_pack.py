import sys
from pathlib import Path

import numpy as np
import OpenImageIO as oiio
from PIL import Image

INNER = 0.25
ORTHO_HALF = 1.04
WIDTH = 1024
HEIGHT = 128
CONTRAST_CAP = 2.0


def bilinear(img, px, py):
    h, w = img.shape[:2]
    x0 = np.clip(np.floor(px).astype(int), 0, w - 2)
    y0 = np.clip(np.floor(py).astype(int), 0, h - 2)
    fx = np.clip(px - x0, 0, 1)[..., None]
    fy = np.clip(py - y0, 0, 1)[..., None]
    top = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    bottom = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bottom * fy


def unwrap(render):
    size = render.shape[0]
    phi = (np.arange(WIDTH) + 0.5) / WIDTH * 2 * np.pi
    radius = INNER + (1 - INNER) * (np.arange(HEIGHT) + 0.5) / HEIGHT
    rr, pp = np.meshgrid(radius, phi, indexing="ij")
    x = rr * np.cos(pp)
    y = rr * np.sin(pp)
    px = (x / ORTHO_HALF * 0.5 + 0.5) * size - 0.5
    py = (0.5 - y / ORTHO_HALF * 0.5) * size - 0.5
    return bilinear(render, px, py)


def main(src, dst):
    render = oiio.ImageBuf(str(src)).get_pixels(oiio.FLOAT)
    polar = unwrap(render)
    emission = polar[..., :3].mean(axis=2)
    alpha = polar[..., 3]
    row_mean = emission.mean(axis=1, keepdims=True) + 1e-6
    structure = np.clip(emission / row_mean / CONTRAST_CAP, 0, 1)
    opacity = np.clip(alpha / max(alpha.max(), 1e-6), 0, 1)
    profile = row_mean / row_mean.max()
    profile = np.broadcast_to(profile, emission.shape)
    rgb = np.stack([structure, opacity, profile], axis=-1)
    Image.fromarray((rgb * 255 + 0.5).astype(np.uint8)).save(dst, optimize=True)
    print(dst, Path(dst).stat().st_size, "bytes; profile inner/outer", float(profile[0, 0]), float(profile[-1, 0]))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
