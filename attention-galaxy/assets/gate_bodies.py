import bpy
import os
import sys
from cycles.osl import update_internal_script

here = os.path.dirname(os.path.abspath(__file__))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "GateBodies"
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.shading_system = True
scene.cycles.samples = 256
scene.cycles.use_denoising = False
scene.render.resolution_x = 1024
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.render.filepath = "//../frontend/public/gate-bodies.png"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.compression = 90
scene.render.dither_intensity = 0
scene.view_settings.view_transform = "Raw"
scene.view_settings.look = "None"
scene.display_settings.display_device = "sRGB"
scene.world = bpy.data.worlds.new("black")
scene.world.use_nodes = False
scene.world.color = (0, 0, 0)

cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = 4.0
cam = bpy.data.objects.new("GateBodies cam", cam_data)
cam.location = (0, 0, 5)
scene.collection.objects.link(cam)
scene.camera = cam

mesh = bpy.data.meshes.new("atlas")
mesh.from_pydata([(-2, -1, 0), (2, -1, 0), (2, 1, 0), (-2, 1, 0)], [], [(0, 1, 2, 3)])
plane = bpy.data.objects.new("atlas", mesh)
scene.collection.objects.link(plane)

text = bpy.data.texts.new("gate_body.osl")
text.write(open(os.path.join(here, "gate_body.osl")).read())
ok, path, bytecode, bytecode_hash = update_internal_script(lambda *a: print(*a), text)
assert ok and bytecode, "OSL compile failed"

mat = bpy.data.materials.new("gate_body")
mat.use_nodes = True
tree = mat.node_tree
tree.nodes.clear()
script = tree.nodes.new("ShaderNodeScript")
script.mode = "INTERNAL"
script.script = text
script.bytecode = bytecode
script.bytecode_hash = bytecode_hash
script.outputs.new("NodeSocketColor", "Out", identifier="Out")
emission = tree.nodes.new("ShaderNodeEmission")
output = tree.nodes.new("ShaderNodeOutputMaterial")
tree.links.new(script.outputs["Out"], emission.inputs["Color"])
tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
mesh.materials.append(mat)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, "gate-bodies.blend"))
bpy.ops.render.render(write_still=True)
print("DONE")
