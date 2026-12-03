import math
from pathlib import Path

import bpy

BLEND = Path(__file__).resolve().parent / "blackhole.blend"

INNER = 0.25
FLARE = 0.045
THICKNESS_AT_INNER = 0.008
SPIRAL = 2.6
STREAK = (1.6, 9.0, 14.0)
DENSITY = 140.0
EMISSION = 9.0
CORE_LIGHT_W = 60.0
RESOLUTION = 1024
SAMPLES = 384


def math_node(nodes, links, op, a, b=None, value=None):
    node = nodes.new("ShaderNodeMath")
    node.operation = op
    for slot, source in ((0, a), (1, b)):
        if source is None:
            continue
        if isinstance(source, (int, float)):
            node.inputs[slot].default_value = source
        else:
            links.new(source, node.inputs[slot])
    if value is not None:
        node.inputs[1].default_value = value
    return node.outputs[0]


def build_material():
    mat = bpy.data.materials.new("accretion")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    coords = nodes.new("ShaderNodeTexCoord")
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Object"], xyz.inputs[0])
    x, y, z = xyz.outputs

    m = lambda op, a, b=None: math_node(nodes, links, op, a, b)
    r = m("SQRT", m("ADD", m("MULTIPLY", x, x), m("MULTIPLY", y, y)))
    phi = m("ARCTAN2", y, x)
    log_r = m("LOGARITHM", r, math.e)
    twisted = m("ADD", phi, m("MULTIPLY", log_r, SPIRAL))

    vec = nodes.new("ShaderNodeCombineXYZ")
    links.new(m("MULTIPLY", m("COSINE", twisted), STREAK[0]), vec.inputs[0])
    links.new(m("MULTIPLY", m("SINE", twisted), STREAK[0]), vec.inputs[1])
    links.new(m("MULTIPLY", z, STREAK[2]), vec.inputs[2])

    def noise(scale, detail, rough, w_scale, distortion):
        node = nodes.new("ShaderNodeTexNoise")
        node.noise_dimensions = "4D"
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough
        node.inputs["Distortion"].default_value = distortion
        links.new(vec.outputs[0], node.inputs["Vector"])
        links.new(m("MULTIPLY", log_r, w_scale), node.inputs["W"])
        return node.outputs["Fac"]

    broad = noise(1.4, 6.0, 0.62, STREAK[1], 0.4)
    fine = noise(4.0, 4.0, 0.55, STREAK[1] * 2.5, 0.2)
    lumps = m("POWER", m("MAXIMUM", m("SUBTRACT", m("MULTIPLY", broad, 1.7), 0.45), 0.0), 2.2)
    grain = m("ADD", m("MULTIPLY", fine, 0.8), 0.6)
    structure = m("MULTIPLY", lumps, grain)

    inner_edge = m("MINIMUM", m("MAXIMUM", m("MULTIPLY", m("SUBTRACT", r, INNER), 30.0), 0.0), 1.0)
    outer_edge = m("SUBTRACT", 1.0, m("POWER", m("MINIMUM", r, 1.0), 6.0))
    radial = m("MULTIPLY", inner_edge, outer_edge)

    height = m("ADD", m("MULTIPLY", m("SUBTRACT", r, INNER), FLARE), THICKNESS_AT_INNER)
    zn = m("DIVIDE", z, height)
    vertical = m("EXPONENT", m("MULTIPLY", m("MULTIPLY", zn, zn), -1.0))

    density = m("MULTIPLY", m("MULTIPLY", radial, vertical), structure)
    heat = m("POWER", m("DIVIDE", INNER, m("MAXIMUM", r, INNER)), 2.2)

    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.9, 0.9, 0.9, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.35
    vol.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(m("MULTIPLY", density, DENSITY), vol.inputs["Density"])
    links.new(m("MULTIPLY", m("MULTIPLY", density, heat), EMISSION), vol.inputs["Emission Strength"])
    links.new(vol.outputs[0], out.inputs["Volume"])
    return mat


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.volume_step_rate = 0.5
    scene.cycles.volume_max_steps = 2048
    scene.cycles.max_bounces = 8
    scene.cycles.volume_bounces = 4
    scene.render.film_transparent = True
    scene.render.resolution_x = RESOLUTION
    scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.render.dither_intensity = 0.0
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.render.filepath = "//render/accretion_"
    scene.frame_start = 1
    scene.frame_end = 1

    world = bpy.data.worlds.new("void")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    scene.world = world

    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.02, depth=0.3, location=(0, 0, 0))
    disk = bpy.context.active_object
    disk.name = "disk"
    disk.data.materials.append(build_material())

    light_data = bpy.data.lights.new("core", "POINT")
    light_data.energy = CORE_LIGHT_W
    light_data.shadow_soft_size = INNER * 0.6
    light = bpy.data.objects.new("core", light_data)
    scene.collection.objects.link(light)

    cam_data = bpy.data.cameras.new("top")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.08
    cam_data.clip_end = 20.0
    cam = bpy.data.objects.new("top", cam_data)
    cam.location = (0, 0, 5)
    scene.collection.objects.link(cam)
    scene.camera = cam

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))


build()
