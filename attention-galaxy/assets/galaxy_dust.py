import bpy
import os
from cycles.osl import update_internal_script

here = os.path.dirname(os.path.abspath(bpy.data.filepath))
source = open(os.path.join(here, "galaxy_sprite.osl")).read()
text = bpy.data.texts["galaxy_sprite.osl"]
text.clear()
text.write(source)

ok, path, bytecode, bytecode_hash = update_internal_script(lambda *a: print(*a), text)
assert ok and bytecode, "OSL compile failed"

for name in ("spiral", "elliptical", "barred", "edge_on"):
    node = bpy.data.materials[name].node_tree.nodes["Script"]
    node.mode = "INTERNAL"
    node.script = text
    node.bytecode = bytecode
    node.bytecode_hash = bytecode_hash

scene = bpy.data.scenes["Galaxies"]
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.dither_intensity = 0
bpy.ops.wm.save_mainfile()
bpy.ops.render.render(write_still=True, scene="Galaxies")
print("DONE", scene.render.filepath, scene.render.image_settings.color_mode)
