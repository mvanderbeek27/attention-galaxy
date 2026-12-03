import os
import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "frontend", "public", "gas-clouds.webp"))
BLEND = os.path.join(HERE, "clouds.blend")
SCRATCH = os.path.expanduser("~/.cache/galaxy-bake/clouds")

CELL = 256
COLS, ROWS = 3, 2
SAMPLES = 16
EMISSION_PEAK = 0.95


class Graph:
    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes
        self.l = tree.links

    def node(self, kind, **props):
        node = self.n.new(kind)
        for key, value in props.items():
            setattr(node, key, value)
        return node

    def link(self, src, dst):
        self.l.new(src, dst)

    def feed(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            self.link(value, socket)

    def math(self, op, a, b=None, c=None, clamp=False):
        node = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.feed(node.inputs[0], a)
        if b is not None:
            self.feed(node.inputs[1], b)
        if c is not None:
            self.feed(node.inputs[2], c)
        return node.outputs[0]

    def remap(self, x, lo, hi, out_lo=0.0, out_hi=1.0, kind="LINEAR"):
        node = self.node("ShaderNodeMapRange", interpolation_type=kind, clamp=True)
        self.feed(node.inputs["Value"], x)
        self.feed(node.inputs["From Min"], lo)
        self.feed(node.inputs["From Max"], hi)
        self.feed(node.inputs["To Min"], out_lo)
        self.feed(node.inputs["To Max"], out_hi)
        return node.outputs["Result"]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def absval(self, a):
        return self.math("ABSOLUTE", a)

    def vec(self, x, y, z):
        node = self.node("ShaderNodeCombineXYZ")
        self.feed(node.inputs[0], x)
        self.feed(node.inputs[1], y)
        self.feed(node.inputs[2], z)
        return node.outputs[0]

    def noise(self, vector, scale, detail=5.0, roughness=0.55, distortion=0.0, w=0.0, lacunarity=2.0):
        node = self.node("ShaderNodeTexNoise", noise_dimensions="4D", normalize=True)
        self.link(vector, node.inputs["Vector"])
        node.inputs["W"].default_value = w
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        node.inputs["Lacunarity"].default_value = lacunarity
        node.inputs["Distortion"].default_value = distortion
        return node.outputs["Fac"]


def coordinates(g):
    coord = g.node("ShaderNodeTexCoord")
    sep = g.node("ShaderNodeSeparateXYZ")
    g.link(coord.outputs["Object"], sep.inputs[0])
    return coord.outputs["Object"], sep.outputs[0], sep.outputs[1], sep.outputs[2]


def stretched(g, p, sx, sy, sz):
    node = g.node("ShaderNodeVectorMath", operation="MULTIPLY")
    g.link(p, node.inputs[0])
    node.inputs[1].default_value = (sx, sy, sz)
    return node.outputs[0]


def warped(g, p, amount, scale, w):
    offset = g.node("ShaderNodeTexNoise", noise_dimensions="4D", normalize=True)
    g.link(p, offset.inputs["Vector"])
    offset.inputs["W"].default_value = w
    offset.inputs["Scale"].default_value = scale
    offset.inputs["Detail"].default_value = 2.0
    shifted = g.node("ShaderNodeVectorMath", operation="SCALE")
    centred = g.node("ShaderNodeVectorMath", operation="SUBTRACT")
    g.link(offset.outputs["Color"], centred.inputs[0])
    centred.inputs[1].default_value = (0.5, 0.5, 0.5)
    g.link(centred.outputs[0], shifted.inputs[0])
    shifted.inputs["Scale"].default_value = amount
    out = g.node("ShaderNodeVectorMath", operation="ADD")
    g.link(p, out.inputs[0])
    g.link(shifted.outputs[0], out.inputs[1])
    return out.outputs[0]


def clip_disc(g, x, y, z, edge=0.8):
    r2 = g.add(g.add(g.mul(x, x), g.mul(y, y)), g.mul(z, z))
    r = g.math("SQRT", r2)
    return g.sub(1.0, g.remap(r, edge - 0.28, edge, 0.0, 1.0, "SMOOTHSTEP")), r


def clumps(g, p, scale, w, lo, hi, detail=5.0, roughness=0.58, distortion=0.0):
    return g.remap(g.noise(p, scale, detail, roughness, distortion, w), lo, hi, 0.0, 1.0, "SMOOTHSTEP")


def shape_pillar(g, p, x, y, z):
    q = warped(g, p, 0.35, 1.6, 1.0)
    qs = g.node("ShaderNodeSeparateXYZ")
    g.link(q, qs.inputs[0])
    qx, qy = qs.outputs[0], qs.outputs[1]
    width = g.add(0.17, g.mul(g.sub(0.9, qy), 0.13))
    sway = g.mul(g.math("SINE", g.mul(qy, 2.6)), 0.09)
    off = g.absval(g.sub(qx, sway))
    body = g.sub(1.0, g.remap(off, g.mul(width, 0.35), width, 0.0, 1.0, "SMOOTHSTEP"))
    cap = g.sub(1.0, g.remap(qy, 0.45, 0.8, 0.0, 1.0, "SMOOTHSTEP"))
    depth = g.sub(1.0, g.remap(g.absval(z), 0.2, 0.7, 0.0, 1.0, "SMOOTHSTEP"))
    texture = clumps(g, stretched(g, p, 2.2, 0.8, 2.2), 3.0, 2.0, 0.28, 0.7, 6.0, 0.62)
    env = g.mul(g.mul(body, cap), depth)
    dens = g.mul(env, g.add(0.35, g.mul(texture, 0.9)))
    rim = g.mul(g.sub(1.0, g.remap(g.absval(g.sub(g.absval(g.sub(qx, sway)), width)), 0.0, 0.2, 0.0, 1.0, "SMOOTHSTEP")), cap)
    emit = g.mul(g.add(g.mul(dens, 0.3), g.mul(rim, 0.9)), g.sub(1.0, g.mul(g.remap(qx, -0.2, 0.3, 0.0, 1.0), 0.5)))
    absorb = g.mul(dens, 1.4)
    temp = g.remap(y, -0.8, 0.8, 0.9, 0.0)
    return g.mul(emit, depth), absorb, temp


def shape_bubble(g, p, x, y, z):
    q = warped(g, p, 0.22, 1.8, 3.0)
    qs = g.node("ShaderNodeSeparateXYZ")
    g.link(q, qs.inputs[0])
    qx, qy, qz = qs.outputs[0], qs.outputs[1], qs.outputs[2]
    r = g.math("SQRT", g.add(g.add(g.mul(qx, qx), g.mul(qy, qy)), g.mul(qz, qz)))
    shell = g.sub(1.0, g.remap(g.absval(g.sub(r, 0.55)), 0.02, 0.13, 0.0, 1.0, "SMOOTHSTEP"))
    broken = clumps(g, p, 2.4, 7.0, 0.42, 0.68, 6.0, 0.6)
    dens = g.mul(shell, g.add(0.2, g.mul(broken, 1.0)))
    side = g.remap(g.add(x, g.mul(y, 0.6)), -0.5, 0.5, 0.55, 1.2)
    interior = g.mul(g.sub(1.0, g.remap(r, 0.0, 0.5, 0.0, 1.0)), 0.06)
    emit = g.add(g.mul(g.mul(dens, side), 0.85), interior)
    absorb = g.mul(g.mul(dens, g.remap(g.add(x, g.mul(y, 0.6)), -0.4, 0.6, 1.2, 0.2)), 0.7)
    temp = g.remap(r, 0.3, 0.75, 0.0, 1.0)
    return emit, absorb, temp


def shape_wing(g, p, x, y, z):
    q = warped(g, p, 0.3, 1.4, 5.0)
    qs = g.node("ShaderNodeSeparateXYZ")
    g.link(q, qs.inputs[0])
    qx, qy, qz = qs.outputs[0], qs.outputs[1], qs.outputs[2]
    curve = g.sub(g.mul(g.mul(qx, qx), 0.55), 0.35)
    dist = g.absval(g.sub(qy, curve))
    thick = g.add(0.05, g.mul(g.absval(qx), 0.2))
    sheet = g.sub(1.0, g.remap(dist, g.mul(thick, 0.1), thick, 0.0, 1.0, "SMOOTHSTEP"))
    reach = g.sub(1.0, g.remap(g.absval(qx), 0.45, 0.9, 0.0, 1.0, "SMOOTHSTEP"))
    streak = clumps(g, stretched(g, p, 0.7, 3.2, 1.4), 3.4, 9.0, 0.3, 0.72, 6.0, 0.64)
    dens = g.mul(g.mul(sheet, reach), g.add(0.15, g.mul(streak, 1.0)))
    emit = g.mul(dens, 0.95)
    absorb = g.mul(dens, 0.35)
    temp = g.remap(qx, -0.7, 0.7, 1.0, 0.0)
    return emit, absorb, temp


def shape_globule(g, p, x, y, z):
    q = warped(g, p, 0.25, 2.0, 7.0)
    qs = g.node("ShaderNodeSeparateXYZ")
    g.link(q, qs.inputs[0])
    qx, qy, qz = qs.outputs[0], qs.outputs[1], qs.outputs[2]
    sx = g.mul(qx, 1.0)
    r = g.math("SQRT", g.add(g.add(g.mul(sx, sx), g.mul(g.mul(qy, 1.15), g.mul(qy, 1.15))), g.mul(qz, qz)))
    body = g.sub(1.0, g.remap(r, 0.12, 0.55, 0.0, 1.0, "SMOOTHSTEP"))
    mottled = clumps(g, p, 3.5, 11.0, 0.25, 0.75, 6.0, 0.6)
    dens = g.mul(body, g.add(0.5, g.mul(mottled, 0.7)))
    rim = g.sub(1.0, g.remap(g.absval(g.sub(r, 0.6)), 0.0, 0.16, 0.0, 1.0, "SMOOTHSTEP"))
    emit = g.mul(g.mul(rim, g.add(0.15, g.mul(mottled, 0.6))), 0.55)
    absorb = g.mul(dens, 3.2)
    temp = 0.6
    return emit, absorb, temp


def shape_filaments(g, p, x, y, z):
    q = warped(g, p, 0.45, 1.7, 9.0)
    qs = g.node("ShaderNodeSeparateXYZ")
    g.link(q, qs.inputs[0])
    qx, qy = qs.outputs[0], qs.outputs[1]
    slant = g.add(g.mul(qx, 0.5), g.mul(qy, 0.0))
    stripes = g.noise(stretched(g, q, 0.9, 5.0, 1.2), 2.6, 5.0, 0.6, 0.0, 13.0)
    ridge = g.sub(1.0, g.remap(g.absval(g.sub(stripes, 0.5)), 0.0, 0.07, 0.0, 1.0, "SMOOTHSTEP"))
    fade = g.sub(1.0, g.remap(g.absval(slant), 0.25, 0.8, 0.0, 1.0, "SMOOTHSTEP"))
    patch = clumps(g, p, 1.6, 15.0, 0.42, 0.62, 3.0, 0.5)
    dens = g.mul(g.mul(ridge, fade), g.add(0.25, g.mul(patch, 0.9)))
    emit = g.mul(dens, 0.9)
    absorb = g.mul(dens, 0.45)
    temp = g.remap(qy, -0.7, 0.7, 0.0, 1.0)
    return emit, absorb, temp


def shape_haze(g, p, x, y, z):
    q = warped(g, p, 0.4, 1.3, 17.0)
    qs = g.node("ShaderNodeSeparateXYZ")
    g.link(q, qs.inputs[0])
    qx, qy, qz = qs.outputs[0], qs.outputs[1], qs.outputs[2]
    r = g.math("SQRT", g.add(g.add(g.mul(g.mul(qx, 0.8), g.mul(qx, 0.8)), g.mul(qy, qy)), g.mul(g.mul(qz, 0.8), g.mul(qz, 0.8))))
    body = g.sub(1.0, g.remap(r, 0.0, 0.7, 0.0, 1.0, "SMOOTHSTEP"))
    cloud = clumps(g, p, 2.1, 19.0, 0.4, 0.7, 6.0, 0.62)
    lane_field = g.noise(stretched(g, q, 0.6, 2.4, 1.0), 2.3, 3.0, 0.5, 0.0, 21.0)
    lane = g.sub(1.0, g.remap(g.absval(g.sub(lane_field, 0.5)), 0.0, 0.09, 0.0, 1.0, "SMOOTHSTEP"))
    dens = g.mul(body, g.add(0.2, cloud))
    emit = g.mul(dens, g.sub(1.0, g.mul(lane, 0.8)))
    absorb = g.mul(g.mul(dens, lane), 1.7)
    temp = g.remap(r, 0.0, 0.7, 0.8, 0.1)
    return emit, absorb, temp


SHAPES = [shape_pillar, shape_bubble, shape_wing, shape_globule, shape_filaments, shape_haze]
EMIT_SCALE = [2.2, 2.0, 2.4, 2.0, 2.2, 2.0]
ABSORB_SCALE = [0.3, 0.6, 0.5, 0.6, 0.5, 0.6]


def build_material(index, mode):
    mat = bpy.data.materials.new(f"cloud{index}_{mode}")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = Graph(tree)
    p, x, y, z = coordinates(g)
    inside, _ = clip_disc(g, x, y, z)
    emit, absorb, temp = SHAPES[index](g, p, x, y, z)
    out = g.node("ShaderNodeOutputMaterial")
    if mode == "absorb":
        shader = g.node("ShaderNodeVolumeAbsorption")
        shader.inputs["Color"].default_value = (0, 0, 0, 1)
        g.feed(shader.inputs["Density"], g.mul(g.mul(absorb, inside), ABSORB_SCALE[index]))
    else:
        value = emit if mode == "emit" else g.mul(emit, temp)
        shader = g.node("ShaderNodeEmission")
        shader.inputs["Color"].default_value = (1, 1, 1, 1)
        g.feed(shader.inputs["Strength"], g.mul(g.mul(value, inside), EMIT_SCALE[index]))
    tree.links.new(shader.outputs[0], out.inputs["Volume"])
    return mat


def volume_object(scene, index, mode, col, row):
    mesh = bmesh.new()
    bmesh.ops.create_uvsphere(mesh, u_segments=24, v_segments=12, radius=1.0)
    data = bpy.data.meshes.new(f"cloud{index}_{mode}")
    mesh.to_mesh(data)
    mesh.free()
    data.materials.append(build_material(index, mode))
    obj = bpy.data.objects.new(f"cloud{index}_{mode}", data)
    obj.location = (-2.0 + 2.0 * col, 1.0 - 2.0 * row, 0.0)
    scene.collection.objects.link(obj)


def make_scene(mode):
    scene = bpy.data.scenes.new(mode)
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.device = "CPU"
    cycles.samples = SAMPLES
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.volume_step_rate = 1.0
    cycles.volume_preview_step_rate = 1.0
    cycles.volume_max_steps = 96
    cycles.max_bounces = 0
    cycles.volume_bounces = 0
    scene.render.resolution_x = CELL * COLS
    scene.render.resolution_y = CELL * ROWS
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.display_settings.display_device = "sRGB"
    scene.render.dither_intensity = 0.0
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    world = bpy.data.worlds.new(mode)
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1, 1, 1, 1) if mode == "absorb" else (0, 0, 0, 1)
    bg.inputs["Strength"].default_value = 1.0
    scene.world = world
    cam_data = bpy.data.cameras.new(mode)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.0 * COLS
    cam = bpy.data.objects.new(mode, cam_data)
    cam.location = (0, 0, 10)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene


def render_pass(mode):
    scene = make_scene(mode)
    for index in range(len(SHAPES)):
        volume_object(scene, index, mode, index % COLS, index // COLS)
    path = os.path.join(SCRATCH, f"{mode}.exr")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)
    image = bpy.data.images.load(path)
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(CELL * ROWS, CELL * COLS, 4)[..., 0]
    bpy.data.images.remove(image)
    return pixels


def main():
    os.makedirs(SCRATCH, exist_ok=True)
    emit = render_pass("emit")
    warm = render_pass("warm")
    through = render_pass("absorb")
    absorb = 1.0 - np.clip(through, 0.0, 1.0)

    atlas = np.zeros((CELL * ROWS, CELL * COLS, 4), dtype=np.float32)
    for index in range(len(SHAPES)):
        col, row = index % COLS, index // COLS
        sl = (slice(row * CELL, (row + 1) * CELL), slice(col * CELL, (col + 1) * CELL))
        e = emit[sl]
        peak = max(float(e.max()), 1e-4)
        scale = EMISSION_PEAK / peak
        atlas[sl][..., 0] = np.clip(e * scale, 0, 1)
        atlas[sl][..., 2] = np.clip(warm[sl] * scale, 0, 1)
        atlas[sl][..., 1] = np.clip(absorb[sl], 0, 1)
    atlas[..., 3] = 1.0

    image = bpy.data.images.new("gas-clouds", CELL * COLS, CELL * ROWS, alpha=False, float_buffer=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(atlas.reshape(-1))
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = 92
    scene.render.image_settings.color_mode = "RGB"
    image.save_render(OUT, scene=scene)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


main()
