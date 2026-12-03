import bpy
import numpy as np
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(bpy.data.filepath)))
PUBLIC = os.path.join(ROOT, "frontend", "public")
CACHE = os.path.expanduser("~/.cache/galaxy-sky")
W, H = 1024, 512
FLOW_W, FLOW_H = 512, 256
DRIFT = 0.35
CURL_WEIGHT = 1.0
BLUR_FLOW = 7.0
BLUR_WISP = 5.0
WISP_GAIN = 5.0
WISP_CUTOFF = 0.01
WISP_CEILING = 0.95

scene = bpy.context.scene
scene.render.resolution_x = W
scene.render.resolution_y = H
scene.render.resolution_percentage = 100
scene.cycles.samples = 12
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.dither_intensity = 0.0
scene.render.filepath = os.path.join(CACHE, "nebula_lowres.png")
bpy.ops.render.render(write_still=True)

img = bpy.data.images.load(scene.render.filepath)
px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[:, :, :3]
lum = px @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
lum = np.flipud(lum)


def blur(a, sigma):
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.fftfreq(a.shape[1])[None, :]
    kernel = np.exp(-2.0 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * kernel)).astype(np.float32)


def shrink(a, fw, fh):
    f = a.shape[1] // fw
    return a.reshape(fh, f, fw, f).mean(axis=(1, 3))


small = shrink(lum, FLOW_W, FLOW_H)
density = blur(np.sqrt(np.clip(small, 0.0, None)), BLUR_FLOW)
dy, dx = np.gradient(density)
dx = (np.roll(density, -1, axis=1) - np.roll(density, 1, axis=1)) * 0.5
fx = dy
fy = dx
scale = np.percentile(np.hypot(fx, fy), 95) + 1e-6
fx = fx / scale * CURL_WEIGHT + DRIFT
fy = fy / scale * CURL_WEIGHT
lat = (np.arange(FLOW_H) + 0.5) / FLOW_H * np.pi - np.pi / 2
pole = np.clip(np.cos(lat), 0.0, 1.0)[:, None] ** 0.5
fx *= pole
fy *= pole
peak = max(np.abs(fx).max(), np.abs(fy).max())
fx = np.clip(fx / peak, -1, 1)
fy = np.clip(fy / peak, -1, 1)
print("flow peak scale", peak)


def write_image(name, rgba, w, h, fmt, quality=80):
    out = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    out.colorspace_settings.name = "Non-Color"
    out.pixels = np.flipud(rgba).ravel().tolist()
    s = bpy.context.scene
    s.render.image_settings.file_format = fmt
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.quality = quality
    s.render.image_settings.compression = 100
    s.view_settings.view_transform = "Raw"
    s.display_settings.display_device = "sRGB"
    out.save_render(os.path.join(PUBLIC, name), scene=s)


flow = np.zeros((FLOW_H, FLOW_W, 4), dtype=np.float32)
flow[:, :, 0] = fx * 0.5 + 0.5
flow[:, :, 1] = fy * 0.5 + 0.5
flow[:, :, 2] = 0.5
flow[:, :, 3] = 1.0
write_image("nebula-flow.png", flow, FLOW_W, FLOW_H, "PNG")

fine = np.sqrt(np.clip(lum, 0.0, None))
detail = fine - blur(fine, BLUR_WISP)
wisp = np.clip((detail - WISP_CUTOFF) * WISP_GAIN, 0.0, 1.0) ** 1.2 * WISP_CEILING
latf = (np.arange(H) + 0.5) / H * np.pi - np.pi / 2
wisp *= np.clip(np.cos(latf), 0, 1)[:, None] ** 0.5
wisp = blur(wisp, 0.8)
out = np.zeros((H, W, 4), dtype=np.float32)
out[:, :, 0] = out[:, :, 1] = out[:, :, 2] = wisp
out[:, :, 3] = 1.0
write_image("wisps.webp", out, W, H, "WEBP", 85)
print("wisp mean", wisp.mean(), "max", wisp.max())
