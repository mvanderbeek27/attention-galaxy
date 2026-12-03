import glob
import os
import sys

import numpy as np
from PIL import Image

COLUMNS = 8
ROWS = 4
PERCENTILE = 99.9
GAMMA = 0.8
STEP = 4

frames_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.cache/galaxy-bake/collision/frames")
out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "../frontend/public/collision-atlas.png")

files = sorted(glob.glob(os.path.join(frames_dir, "*.png")))
assert len(files) == COLUMNS * ROWS, f"expected {COLUMNS * ROWS} frames, found {len(files)}"
frames = np.stack([np.asarray(Image.open(f).convert("RGB"), dtype=np.float32) for f in files])
frames /= 65535.0 if frames.max() > 255 else 255.0

scale = np.array([np.percentile(frames[..., c][frames[..., c] > 0.004], PERCENTILE) for c in range(3)])
normalised = np.clip(frames / scale, 0, 1) ** GAMMA
data = np.round(normalised * 255).astype(np.uint8)
packed = ((data // STEP) * STEP + np.where(data > 0, STEP // 2, 0)).clip(0, 255).astype(np.uint8)

cell = packed.shape[1]
atlas = np.zeros((ROWS * cell, COLUMNS * cell, 3), dtype=np.uint8)
for index, image in enumerate(packed):
    row, col = divmod(index, COLUMNS)
    atlas[row * cell : (row + 1) * cell, col * cell : (col + 1) * cell] = image
Image.fromarray(atlas).save(out_path, optimize=True)
print(out_path, atlas.shape, os.path.getsize(out_path) // 1024, "KB", "scale", np.round(scale, 3))
