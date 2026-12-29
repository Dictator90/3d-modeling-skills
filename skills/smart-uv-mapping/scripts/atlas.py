"""Create one UV atlas in Blender. Prepare only distinct bake representatives."""
import bpy
from math import radians

def select(objects):
    if not objects or bpy.context.mode != 'OBJECT':
        raise ValueError("Select at least one editable mesh in Object mode")
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]

def edit(objects, operation):
    select(objects)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        if 'FINISHED' not in operation():
            raise RuntimeError("UV operation failed")
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')

def pack(objects, resolution, gutter, prepared=(), angle=54):
    """Keep the supplied custom unwraps. Project remaining isolated hard surfaces."""
    if resolution < 32 or not 0 < gutter < resolution/8:
        raise ValueError("Check atlas resolution and gutter")
    plain = [o for o in objects if o not in prepared]
    for o in plain:
        if o.data.uv_layers:
            raise ValueError(f"Explicitly mark {o.name} as prepared or start from an unwrapped copy with no UVs")
        o.data.uv_layers.new(name='UV0')
    if plain:
        edit(plain, lambda: bpy.ops.uv.smart_project(angle_limit=radians(angle),
             island_margin=0.0003, area_weight=0, correct_aspect=False, scale_to_bounds=False))
    def layout():
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        return bpy.ops.uv.pack_islands(rotate=True, rotate_method='CARDINAL',
               margin_method='FRACTION', margin=gutter/resolution,
               merge_overlap=False, shape_method='AABB')
    edit(objects, layout)

def reuse(source, target, epsilon=1e-6):
    """Copy UVs after baking only for translated copies with identical corner order."""
    bpy.context.view_layer.update()
    a,b = source.data,target.data
    if a==b or not a.polygons or not a.uv_layers.active:
        raise ValueError("Use distinct meshes and a mapped representative")
    if len(a.vertices)!=len(b.vertices) or len(a.loops)!=len(b.loops) or len(a.polygons)!=len(b.polygons):
        raise ValueError("Different topology")
    shift = target.matrix_world @ b.vertices[0].co - source.matrix_world @ a.vertices[0].co
    for v,w in zip(a.vertices,b.vertices):
        if (target.matrix_world @ w.co - source.matrix_world @ v.co - shift).length > epsilon:
            raise ValueError("Parts are not translated copies")
    if any(tuple(f.vertices)!=tuple(g.vertices) for f,g in zip(a.polygons,b.polygons)):
        raise ValueError("Corner ordering differs")
    uv=b.uv_layers.active or b.uv_layers.new(name="UV0")
    for x,y in zip(a.uv_layers.active.data,uv.data):
        y.uv=x.uv
