import math
import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM_FILE = os.path.expanduser("~/.cache/galaxy-bake/collision/collision.npz")
CELL_PX = 256
SAMPLES = 96
ORTHO_SCALE = 27.0
CAMERA_TILT_DEGREES = 28.0
SPECK_SIZE = 0.17
CORE_RADIUS = 0.2
SUBSTEP_FRACTIONS = (0.0, 0.14, 0.3)
SUBSTEP_WEIGHTS = (1.0, 0.55, 0.28)
SPECK_OPACITY = 0.35
KNOT_GRID_CELL = 0.35
KNOT_REFERENCE_COUNT = 45.0
KNOT_POWER = 2.0

sim = np.load(SIM_FILE)
positions = sim["positions"].astype(np.float64)
labels = sim["labels"]
cores = sim["cores"].astype(np.float64)
frame_count, particle_count, _ = positions.shape

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "GalaxyCollision"
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = False
scene.cycles.transparent_max_bounces = 64
scene.cycles.max_bounces = 4
scene.render.resolution_x = CELL_PX
scene.render.resolution_y = CELL_PX
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.render.filepath = "//render/collision_####"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "16"
scene.render.dither_intensity = 0
scene.view_settings.view_transform = "Raw"
scene.view_settings.look = "None"
scene.display_settings.display_device = "sRGB"
scene.frame_start = 1
scene.frame_end = frame_count
scene.world = bpy.data.worlds.new("black")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0

camera_data = bpy.data.cameras.new("collision cam")
camera_data.type = "ORTHO"
camera_data.ortho_scale = ORTHO_SCALE
camera = bpy.data.objects.new("collision cam", camera_data)
tilt = math.radians(CAMERA_TILT_DEGREES)
camera.location = (0, -math.sin(tilt) * 60, math.cos(tilt) * 60)
camera.rotation_euler = (tilt, 0, 0)
scene.collection.objects.link(camera)
scene.camera = camera

material = bpy.data.materials.new("collision light")
material.use_nodes = True
tree = material.node_tree
tree.nodes.clear()
attribute = tree.nodes.new("ShaderNodeVertexColor")
attribute.layer_name = "light"
emission = tree.nodes.new("ShaderNodeEmission")
transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
mix = tree.nodes.new("ShaderNodeMixShader")
mix.inputs["Fac"].default_value = SPECK_OPACITY
output = tree.nodes.new("ShaderNodeOutputMaterial")
tree.links.new(attribute.outputs["Color"], emission.inputs["Color"])
tree.links.new(transparent.outputs["BSDF"], mix.inputs[1])
tree.links.new(emission.outputs["Emission"], mix.inputs[2])
tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])


def knot_strength(points):
    index = np.floor((points[:, :2] + ORTHO_SCALE) / KNOT_GRID_CELL).astype(int)
    span = int(2 * ORTHO_SCALE / KNOT_GRID_CELL) + 1
    index = np.clip(index, 0, span - 1)
    grid = np.zeros((span, span))
    np.add.at(grid, (index[:, 0], index[:, 1]), 1)
    local = grid[index[:, 0], index[:, 1]]
    return np.clip(local / KNOT_REFERENCE_COUNT, 0, 1) ** KNOT_POWER


def speck_colours(frame):
    galaxy_b = labels == 1
    knots = knot_strength(positions[frame])
    colours = np.zeros((particle_count, 3))
    colours[~galaxy_b, 0] = 1.0
    colours[galaxy_b, 1] = 1.0
    colours[:, 2] = knots
    return colours


def triangle_offsets():
    angles = np.array([0.0, 2.0944, 4.18879]) + 0.5
    return SPECK_SIZE * np.stack([np.cos(angles), np.sin(angles), np.zeros(3)], axis=1)


def core_fan(centre):
    verts = [centre]
    for i in range(6):
        a = i * math.pi / 3
        verts.append(centre + CORE_RADIUS * np.array([math.cos(a), math.sin(a), 0.0]))
    faces = [(0, 1 + i, 1 + (i + 1) % 6) for i in range(6)]
    return np.array(verts), faces


def build_frame(frame):
    previous = positions[max(frame - 1, 0)]
    current = positions[frame]
    travelled = current - previous
    base_colours = speck_colours(frame)
    offsets = triangle_offsets()
    vertex_blocks = []
    colour_blocks = []
    for fraction, weight in zip(SUBSTEP_FRACTIONS, SUBSTEP_WEIGHTS):
        centres = current - travelled * fraction
        vertex_blocks.append((centres[:, None, :] + offsets[None, :, :]).reshape(-1, 3))
        colour_blocks.append(np.repeat(base_colours * weight, 3, axis=0))
    verts = np.concatenate(vertex_blocks)
    colours = np.concatenate(colour_blocks)
    faces = np.arange(len(verts)).reshape(-1, 3)

    for core_index in range(2):
        fan_verts, fan_faces = core_fan(cores[frame, core_index])
        faces = np.concatenate([faces, np.array(fan_faces) + len(verts)])
        verts = np.concatenate([verts, fan_verts])
        tone = np.array([1.0, 0.25, 1.0]) if core_index == 0 else np.array([0.25, 1.0, 1.0])
        colours = np.concatenate([colours, np.tile(tone, (len(fan_verts), 1))])

    mesh = bpy.data.meshes.new(f"collision_{frame + 1:02d}")
    mesh.from_pydata(verts.tolist(), [], faces.tolist())
    mesh.update()
    layer = mesh.color_attributes.new("light", "FLOAT_COLOR", "POINT")
    rgba = np.concatenate([colours, np.ones((len(colours), 1))], axis=1)
    layer.data.foreach_set("color", rgba.ravel())
    mesh.materials.append(material)
    return bpy.data.objects.new(mesh.name, mesh)


def keyframe_visibility(obj, frame):
    for f in range(1, frame_count + 1):
        obj.hide_render = f != frame + 1
        obj.keyframe_insert("hide_render", frame=f)


for frame in range(frame_count):
    obj = build_frame(frame)
    scene.collection.objects.link(obj)
    keyframe_visibility(obj, frame)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "collision.blend"))
print("DONE", frame_count, "frames")
