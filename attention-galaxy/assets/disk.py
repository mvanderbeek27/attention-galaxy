import os
import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "frontend", "public", "galactic-disk.webp"))
BLEND = os.path.join(HERE, "disk.blend")
SIZE = 1024
ARMS = 2
WIND = 2.6


class Graph:
    def __init__(self, tree):
        self.n = tree.nodes
        self.l = tree.links

    def node(self, kind, **props):
        node = self.n.new(kind)
        for key, value in props.items():
            setattr(node, key, value)
        return node

    def feed(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            self.l.new(value, socket)

    def math(self, op, a, b=None, c=None, clamp=False):
        node = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for socket, value in zip(node.inputs, (a, b, c)):
            if value is not None:
                self.feed(socket, value)
        return node.outputs[0]

    def remap(self, x, lo, hi, out_lo=0.0, out_hi=1.0, kind="SMOOTHSTEP"):
        node = self.node("ShaderNodeMapRange", interpolation_type=kind, clamp=True)
        self.feed(node.inputs["Value"], x)
        self.feed(node.inputs["From Min"], lo)
        self.feed(node.inputs["From Max"], hi)
        self.feed(node.inputs["To Min"], out_lo)
        self.feed(node.inputs["To Max"], out_hi)
        return node.outputs["Result"]

    def noise(self, vector, scale, detail, roughness, w):
        node = self.node("ShaderNodeTexNoise", noise_dimensions="4D", normalize=True)
        self.l.new(vector, node.inputs["Vector"])
        node.inputs["W"].default_value = w
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        return node.outputs["Fac"]


def arm_wave(g, theta, log_r, shift):
    phase = g.math("ADD", g.math("MULTIPLY", theta, float(ARMS)), g.math("MULTIPLY", log_r, WIND))
    phase = g.math("ADD", phase, shift)
    return g.math("ADD", 0.5, g.math("MULTIPLY", g.math("COSINE", phase), 0.5))


def build_material():
    mat = bpy.data.materials.new("disk")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = Graph(tree)
    coord = g.node("ShaderNodeTexCoord")
    sep = g.node("ShaderNodeSeparateXYZ")
    g.l.new(coord.outputs["Object"], sep.inputs[0])
    x, y = sep.outputs[0], sep.outputs[1]
    r = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", x, x), g.math("MULTIPLY", y, y)))
    theta = g.math("ARCTAN2", y, x)
    log_r = g.math("LOGARITHM", g.math("MAXIMUM", r, 0.02), 2.718281828)

    arms = arm_wave(g, theta, log_r, 0.0)
    soft_arms = g.math("POWER", arms, 1.6)
    lane_wave = arm_wave(g, theta, log_r, 0.85)
    lanes = g.remap(lane_wave, 0.72, 1.0, 0.0, 1.0)

    rough = g.noise(coord.outputs["Object"], 7.0, 6.0, 0.62, 1.0)
    clumps = g.remap(rough, 0.3, 0.75, 0.35, 1.0)
    fine = g.noise(coord.outputs["Object"], 26.0, 4.0, 0.55, 3.0)
    grain = g.remap(fine, 0.25, 0.8, 0.6, 1.0)

    envelope = g.math("MULTIPLY", g.math("EXPONENT", g.math("MULTIPLY", r, -2.0)), g.remap(r, 0.97, 0.7, 0.0, 1.0))
    base = g.math("ADD", 0.18, g.math("MULTIPLY", soft_arms, 0.82))
    dust = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", g.math("MULTIPLY", lanes, g.remap(r, 0.08, 0.3, 0.0, 1.0)), 0.75))
    disk = g.math("MULTIPLY", g.math("MULTIPLY", g.math("MULTIPLY", g.math("MULTIPLY", envelope, base), clumps), grain), dust)
    disk = g.math("MULTIPLY", disk, 3.0, clamp=True)

    bulge = g.math("EXPONENT", g.math("MULTIPLY", g.math("MULTIPLY", r, r), -70.0))
    bulge = g.math("MULTIPLY", bulge, g.remap(rough, 0.2, 0.9, 0.75, 1.0))

    color = g.node("ShaderNodeCombineColor")
    g.feed(color.inputs[0], disk)
    g.feed(color.inputs[1], bulge)
    color.inputs[2].default_value = 0.0
    emission = g.node("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = 1.0
    g.l.new(color.outputs[0], emission.inputs["Color"])
    out = g.node("ShaderNodeOutputMaterial")
    g.l.new(emission.outputs[0], out.inputs["Surface"])
    return mat


def main():
    scene = bpy.context.scene
    for stale in list(bpy.data.objects):
        bpy.data.objects.remove(stale)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.render.resolution_x = SIZE
    scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.render.dither_intensity = 0.0
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = 92
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = OUT
    scene.world = bpy.data.worlds.new("black")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)

    mesh = bmesh.new()
    bmesh.ops.create_grid(mesh, x_segments=1, y_segments=1, size=1.0)
    data = bpy.data.meshes.new("disk")
    mesh.to_mesh(data)
    mesh.free()
    data.materials.append(build_material())
    obj = bpy.data.objects.new("disk", data)
    scene.collection.objects.link(obj)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.0
    cam = bpy.data.objects.new("cam", cam_data)
    cam.location = (0, 0, 5)
    scene.collection.objects.link(cam)
    scene.camera = cam

    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


main()
