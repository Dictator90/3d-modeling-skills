"""Blender-only integration fixture. Write one beveled master and aligned target."""
import bpy
import sys
from pathlib import Path
out=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=.1)
obj=bpy.context.object
mat=bpy.data.materials.new("Copper")
mat.use_nodes=True
p=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
p.inputs["Base Color"].default_value=(.85,.32,.13,1)
p.inputs["Metallic"].default_value=.65
obj.data.materials.append(mat)
def save(name):
    bpy.ops.export_scene.gltf(filepath=str(out/name),export_format="GLB")
save("target.glb")
m=obj.modifiers.new("Rim","BEVEL")
m.width=.001
m.segments=4
bpy.ops.object.modifier_apply(modifier=m.name)
save("master.glb")
