import math
import os
import random

import bmesh
import bpy
import mathutils

VARIANTS = 7
HERE = os.path.dirname(os.path.abspath(__file__))
BLEND_PATH = os.path.join(HERE, "rocks.blend")
GLB_PATH = os.path.join(HERE, "..", "frontend", "public", "rocks.glb")

bpy.ops.wm.read_factory_settings(use_empty=True)


def build_rock(index):
    rng = random.Random(1000 + index)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    squash = mathutils.Vector((rng.uniform(0.8, 1.25), rng.uniform(0.55, 0.9), rng.uniform(0.75, 1.15)))
    for v in bm.verts:
        bump = rng.uniform(0.62, 1.22)
        v.co = mathutils.Vector((v.co.x * squash.x, v.co.y * squash.y, v.co.z * squash.z)) * bump
    mesh = bpy.data.meshes.new(f"rock_mesh_{index}")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = False
    obj = bpy.data.objects.new(f"rock_{index}", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


for i in range(VARIANTS):
    build_rock(i)

bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
bpy.ops.export_scene.gltf(
    filepath=os.path.normpath(GLB_PATH),
    export_format="GLB",
    export_apply=True,
    export_materials="NONE",
    export_texcoords=False,
    export_normals=True,
    export_cameras=False,
    export_lights=False,
    export_draco_mesh_compression_enable=False,
    export_yup=True,
)
