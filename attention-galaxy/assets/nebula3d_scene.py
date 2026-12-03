import math
import os

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(HERE, "nebula3d.blend")

GRID = 8
CELL = 256
SAMPLES = 192
ORTHO_SCALE = 2.4
CAMERA_DISTANCE = 6.0
NEBULA_COUNT = 3
VIEWS = GRID * GRID
LAST_FRAME = NEBULA_COUNT * VIEWS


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
    centred = g.node("ShaderNodeVectorMath", operation="SUBTRACT")
    g.link(offset.outputs["Color"], centred.inputs[0])
    centred.inputs[1].default_value = (0.5, 0.5, 0.5)
    shifted = g.node("ShaderNodeVectorMath", operation="SCALE")
    g.link(centred.outputs[0], shifted.inputs[0])
    shifted.inputs["Scale"].default_value = amount
    out = g.node("ShaderNodeVectorMath", operation="ADD")
    g.link(p, out.inputs[0])
    g.link(shifted.outputs[0], out.inputs[1])
    return out.outputs[0]


class Shape:
    def __init__(self, g):
        self.g = g
        coord = g.node("ShaderNodeTexCoord")
        sep = g.node("ShaderNodeSeparateXYZ")
        g.link(coord.outputs["Object"], sep.inputs[0])
        self.p = coord.outputs["Object"]
        self.x, self.y, self.z = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    def split(self, vector):
        sep = self.g.node("ShaderNodeSeparateXYZ")
        self.g.link(vector, sep.inputs[0])
        return sep.outputs[0], sep.outputs[1], sep.outputs[2]

    def length(self, *parts):
        g = self.g
        total = g.mul(parts[0], parts[0])
        for part in parts[1:]:
            total = g.add(total, g.mul(part, part))
        return g.math("SQRT", total)

    def band(self, value, centre, half_width, softness):
        g = self.g
        distance = g.absval(g.sub(value, centre))
        return g.sub(1.0, g.remap(distance, half_width, g.add(half_width, softness), 0.0, 1.0, "SMOOTHSTEP"))

    def fall(self, value, start, end):
        return self.g.sub(1.0, self.g.remap(value, start, end, 0.0, 1.0, "SMOOTHSTEP"))

    def rise(self, value, start, end):
        return self.g.remap(value, start, end, 0.0, 1.0, "SMOOTHSTEP")

    def clumps(self, p, scale, w, lo, hi, detail=5.0, roughness=0.58):
        return self.g.remap(self.g.noise(p, scale, detail, roughness, 0.0, w), lo, hi, 0.0, 1.0, "SMOOTHSTEP")


def hourglass(s):
    g = s.g
    q = warped(g, s.p, 0.16, 2.2, 1.0)
    qx, qy, qz = s.split(q)
    rho = s.length(qx, qy)
    height = g.absval(qz)
    swell = g.math("SINE", g.mul(g.remap(height, 0.0, 0.88, 0.0, 1.0), math.pi))
    profile = g.add(0.07, g.mul(swell, 0.5))
    inside_lobe = g.mul(s.fall(rho, g.mul(profile, 0.92), profile), s.fall(height, 0.82, 0.9))
    skin = g.mul(s.band(rho, profile, 0.012, 0.075), s.fall(height, 0.84, 0.9))
    grain = s.clumps(s.p, 3.4, 3.0, 0.32, 0.72, 6.0, 0.62)
    streaks = s.clumps(stretched(g, s.p, 3.6, 3.6, 0.7), 3.0, 8.0, 0.3, 0.7, 6.0, 0.6)
    skin_density = g.mul(skin, g.add(0.25, g.add(g.mul(grain, 0.8), g.mul(streaks, 0.55))))
    ring_distance = s.length(g.sub(rho, 0.23), g.mul(qz, 1.6))
    ring_clump = s.clumps(s.p, 5.0, 13.0, 0.25, 0.7, 5.0, 0.6)
    ring = g.mul(s.fall(ring_distance, 0.03, 0.12), g.add(0.45, g.mul(ring_clump, 0.8)))
    haze = g.mul(inside_lobe, g.add(0.04, g.mul(s.clumps(s.p, 2.0, 5.0, 0.35, 0.7), 0.1)))
    emit = g.add(g.add(g.mul(skin_density, 0.95), g.mul(ring, 2.2)), haze)
    absorb = g.add(g.mul(ring, 3.2), g.mul(skin_density, 0.5))
    tip = g.remap(height, 0.1, 0.85, 0.2, 0.0)
    temp = g.add(tip, g.mul(s.fall(ring_distance, 0.0, 0.16), 0.9))
    return emit, absorb, temp


def remnant(s):
    g = s.g
    q = warped(g, s.p, 0.3, 1.5, 4.0)
    qx, qy, qz = s.split(q)
    r = s.length(qx, qy, qz)
    wobble = g.mul(g.sub(g.noise(s.p, 1.3, 3.0, 0.5, 0.0, 6.0), 0.5), 0.34)
    shell = s.band(r, g.add(0.6, wobble), 0.015, 0.14)
    stripes = g.noise(q, 3.4, 6.0, 0.62, 0.0, 9.0)
    ridge = s.band(stripes, 0.5, 0.0, 0.065)
    tendrils = g.noise(stretched(g, q, 1.0, 1.0, 2.4), 2.4, 5.0, 0.6, 0.0, 12.0)
    inner_ridge = s.band(tendrils, 0.5, 0.0, 0.055)
    knots = s.clumps(s.p, 6.5, 15.0, 0.62, 0.78, 3.0, 0.5)
    lit_side = g.remap(g.add(qx, g.mul(qz, 0.5)), -0.6, 0.6, 0.45, 1.25)
    sheet = g.mul(shell, g.add(0.18, g.mul(ridge, 1.5)))
    inner = g.mul(s.fall(r, 0.3, 0.55), g.mul(inner_ridge, 0.55))
    density = g.add(sheet, inner)
    emit = g.add(g.mul(density, lit_side), g.mul(g.mul(shell, knots), 1.4))
    absorb = g.mul(g.mul(shell, g.add(0.25, g.mul(ridge, 0.6))), 0.9)
    temp = g.remap(r, 0.35, 0.8, 0.0, 1.0)
    return emit, absorb, temp


PILLARS = [
    (-0.34, 0.1, 0.17, 0.5),
    (0.08, -0.22, 0.2, 0.66),
    (0.42, 0.18, 0.14, 0.34),
]


def pillars(s):
    g = s.g
    q = warped(g, s.p, 0.14, 2.4, 7.0)
    qx, qy, qz = s.split(q)
    field = None
    for cx, cy, width, top in PILLARS:
        spread = g.add(width, g.mul(s.fall(qz, -0.78, 0.1), 0.2))
        dist = s.length(g.sub(qx, cx), g.sub(qy, cy))
        body = g.mul(s.fall(dist, g.mul(spread, 0.5), spread), s.fall(qz, top - 0.2, top))
        field = body if field is None else g.math("MAXIMUM", field, body)
    base = g.mul(s.fall(qz, -0.9, -0.55), 0.9)
    texture = s.clumps(stretched(g, s.p, 2.0, 2.0, 1.0), 3.0, 17.0, 0.28, 0.7, 6.0, 0.62)
    solid = g.mul(g.math("MAXIMUM", field, base), g.add(0.6, g.mul(texture, 0.55)))
    rim = g.mul(s.band(solid, 0.4, 0.02, 0.2), g.remap(qz, -0.6, 0.6, 0.25, 1.1))
    backdrop = s.fall(s.length(s.x, s.y, g.mul(s.z, 0.9)), 0.15, 0.85)
    haze = g.mul(backdrop, g.add(0.1, g.mul(s.clumps(s.p, 1.8, 19.0, 0.35, 0.7), 0.18)))
    emit = g.add(g.mul(rim, 1.5), haze)
    absorb = g.mul(s.rise(solid, 0.25, 0.65), 6.0)
    temp = g.remap(qz, -0.6, 0.7, 0.9, 0.1)
    return emit, absorb, temp


SHAPES = [hourglass, remnant, pillars]
EMIT_SCALE = [1.4, 1.5, 1.6]
ABSORB_SCALE = [1.0, 1.0, 1.0]


def build_material(index):
    mat = bpy.data.materials.new(f"nebula{index}")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = Graph(tree)
    s = Shape(g)
    emit, absorb, temp = SHAPES[index](s)
    inside = s.fall(s.length(s.x, s.y, s.z), 0.8, 0.97)
    out = g.node("ShaderNodeOutputMaterial")
    emission = g.node("ShaderNodeEmission")
    warmth = g.math("MINIMUM", g.math("MAXIMUM", temp, 0.0), 1.0)
    g.link(g.vec(1.0, warmth, 0.0), emission.inputs["Color"])
    g.feed(emission.inputs["Strength"], g.mul(g.mul(emit, inside), EMIT_SCALE[index]))
    absorption = g.node("ShaderNodeVolumeAbsorption")
    absorption.inputs["Color"].default_value = (0, 0, 0, 1)
    g.feed(absorption.inputs["Density"], g.mul(g.mul(absorb, inside), ABSORB_SCALE[index]))
    total = g.node("ShaderNodeAddShader")
    g.link(emission.outputs[0], total.inputs[0])
    g.link(absorption.outputs[0], total.inputs[1])
    tree.links.new(total.outputs[0], out.inputs["Volume"])
    return mat


def octahedral_direction(u, v):
    x, y = u * 2.0 - 1.0, v * 2.0 - 1.0
    z = 1.0 - abs(x) - abs(y)
    if z < 0.0:
        x, y = (1.0 - abs(y)) * math.copysign(1.0, x), (1.0 - abs(x)) * math.copysign(1.0, y)
    return Vector((x, z, y)).normalized()


def view_basis(direction):
    up = Vector((0.0, 1.0, 0.0))
    if abs(direction.dot(up)) > 0.999:
        up = Vector((0.0, 0.0, -1.0))
    up = (up - direction * direction.dot(up)).normalized()
    return up.cross(direction), up


def to_blender(v):
    return Vector((v.x, -v.z, v.y))


def make_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.device = "GPU"
    cycles.samples = SAMPLES
    cycles.use_denoising = False
    cycles.volume_step_rate = 1.0
    cycles.volume_preview_step_rate = 1.0
    cycles.volume_max_steps = 512
    cycles.max_bounces = 0
    cycles.volume_bounces = 0
    scene.render.resolution_x = CELL
    scene.render.resolution_y = CELL
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.display_settings.display_device = "sRGB"
    scene.render.dither_intensity = 0.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.render.filepath = "//render/nebula3d_"
    scene.frame_start = 1
    scene.frame_end = LAST_FRAME
    world = bpy.data.worlds.new("nebula3d")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    scene.world = world
    return scene


def make_camera(scene):
    data = bpy.data.cameras.new("nebula3d")
    data.type = "ORTHO"
    data.ortho_scale = ORTHO_SCALE
    data.clip_start = 0.1
    data.clip_end = 20.0
    cam = bpy.data.objects.new("nebula3d", data)
    cam.rotation_mode = "QUATERNION"
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def make_volume(scene, index):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0)
    volume = bpy.context.active_object
    volume.name = f"nebula{index}"
    volume.data.materials.append(build_material(index))
    return volume


def animate(cam, volumes):
    for frame in range(1, LAST_FRAME + 1):
        for nebula, volume in enumerate(volumes):
            volume.hide_render = (frame - 1) // VIEWS != nebula
            volume.keyframe_insert("hide_render", frame=frame)
        view = (frame - 1) % VIEWS
        direction = octahedral_direction(((view % GRID) + 0.5) / GRID, ((view // GRID) + 0.5) / GRID)
        right, up = view_basis(direction)
        r, u, d = to_blender(right), to_blender(up), to_blender(direction)
        rotation = Matrix(((r.x, u.x, d.x), (r.y, u.y, d.y), (r.z, u.z, d.z)))
        cam.location = d * CAMERA_DISTANCE
        cam.rotation_quaternion = rotation.to_quaternion()
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_quaternion", frame=frame)


def main():
    for stale in list(bpy.data.objects):
        bpy.data.objects.remove(stale)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
    scene = make_scene()
    cam = make_camera(scene)
    volumes = [make_volume(scene, index) for index in range(NEBULA_COUNT)]
    animate(cam, volumes)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


main()
