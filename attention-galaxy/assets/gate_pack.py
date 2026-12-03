import sys
import numpy as np
from PIL import Image

path = sys.argv[1] if len(sys.argv) > 1 else "../frontend/public/gate-bodies.png"
data = np.array(Image.open(path).convert("RGB"))
step = 4
packed = ((data // step) * step + np.where(data > 0, step // 2, 0)).clip(0, 255).astype("uint8")
Image.fromarray(packed).save(path, optimize=True)
print(path, "packed")
