"""Blender helpers for fixed export triangulation and per-part budget reports."""
import bpy
import bmesh

def triangulate(objects):
    for obj in objects:
        if obj.data.users != 1 or obj.data.shape_keys or obj.modifiers:
            raise ValueError(f"{obj.name}: pass a private evaluated mesh without shape keys")
        bm = bmesh.new()
        try:
            bm.from_mesh(obj.data)
            bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="FIXED", ngon_method="BEAUTY")
            bm.to_mesh(obj.data)
            obj.data.update()
        finally:
            bm.free()

def inventory(objects, limit):
    report = {}
    for obj in objects:
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        mesh.calc_loop_triangles()
        report[obj.name] = len(mesh.loop_triangles)
    total = sum(report.values())
    if not total or total > limit:
        raise ValueError(f"Triangle count {total} outside 1..{limit}")
    return {"limit":limit, "triangles":total, "parts":report}
