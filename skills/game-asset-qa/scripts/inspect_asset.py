"""Blender diagnostics on a static mesh or imported GLB. Never weld the deliverable."""
import bpy, bmesh, json, struct, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def glb_summary(path):
    with open(path,'rb') as f:
        magic,version,size,length,kind=struct.unpack('<4sIII4s',f.read(20))
        if (magic,version,kind)!=(b'glTF',2,b'JSON') or size!=path.stat().st_size:
            raise ValueError('Invalid GLB header')
        g=json.loads(f.read(length))
    prim=[p for m in g['meshes'] for p in m['primitives']]
    if any(p.get('mode',4)!=4 or 'indices' not in p for p in prim):
        raise ValueError('This check needs indexed triangle primitives')
    if not prim:
        raise ValueError("No primitives to inspect")
    position_ids=[p['attributes']['POSITION'] for p in prim]
    unique=sum(g['accessors'][i]['count'] for i in set(position_ids))
    attrs=set.intersection(*(set(p['attributes']) for p in prim))
    return dict(count_basis="Stored mesh primitives, excluding node instances",
        triangles=sum(g['accessors'][p['indices']]['count']//3 for p in prim),
        exported_vertices=unique,unique_position_records=unique,
        primitive_position_records=sum(g['accessors'][i]['count'] for i in position_ids),
        primitives=len(prim),attributes=sorted(attrs),materials=len(g.get('materials',[])),
        images=len(g.get('images',[])),pbr=[dict(base='baseColorTexture' in m.get('pbrMetallicRoughness',{}),
        normal='normalTexture' in m,occlusion='occlusionTexture' in m,
        metal_rough='metallicRoughnessTexture' in m.get('pbrMetallicRoughness',{})) for m in g.get('materials',[])])

def _meshes(objects):
    objects=list(objects)
    if not objects or len(set(objects))!=len(objects):
        raise ValueError("Expected distinct nonempty mesh objects")
    for obj in objects:
        if obj.type!='MESH' or not len(obj.data.polygons):
            raise ValueError(f"{obj.name}: mesh with faces required")
        if not all(math.isfinite(x) for row in obj.matrix_world for x in row):
            raise ValueError("Non-finite transform")
    return objects


def mesh_report(objects, weld=0.0, area_epsilon=1e-14):
    """Report world-space geometry. Top-level geometry counts always use raw triangles."""
    bpy.context.view_layer.update()
    objects=_meshes(objects)
    if not all(math.isfinite(x) and x>=0 for x in (weld,area_epsilon)):
        raise ValueError("Invalid distance or area threshold")
    lo=Vector((math.inf,)*3)
    hi=-lo
    raw=dict(triangles=0,nonmanifold=0,degenerate=0,inconsistent_winding=0)
    welded=raw.copy()
    info=dict(missing_uv=0,zero_uv=0,uv_outside=0,area_threshold_world_units_squared=area_epsilon)
    for obj in objects:
        mesh=obj.data
        mesh.calc_loop_triangles()
        xyz=[obj.matrix_world@v.co for v in mesh.vertices]
        for v in xyz:
            for k in range(3):
                if not math.isfinite(v[k]):
                    raise ValueError("Non-finite vertex")
                lo[k]=min(lo[k],v[k])
                hi[k]=max(hi[k],v[k])
        bm=bmesh.new()
        try:
            bm.from_mesh(mesh)
            bm.transform(obj.matrix_world)
            raw['nonmanifold']+=sum(not e.is_manifold for e in bm.edges)
            raw['inconsistent_winding']+=sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
            raw['triangles']+=len(mesh.loop_triangles)
            for f in mesh.loop_triangles:
                a,b,c=(xyz[i] for i in f.vertices)
                raw['degenerate']+=int((b-a).cross(c-a).length*.5<=area_epsilon)
            if weld:
                bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=weld)
                bmesh.ops.triangulate(bm,faces=list(bm.faces))
                welded['nonmanifold']+=sum(not e.is_manifold for e in bm.edges)
                welded['inconsistent_winding']+=sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
                welded['triangles']+=len(bm.faces)
                welded['degenerate']+=sum(f.calc_area()<=area_epsilon for f in bm.faces)
        finally:
            bm.free()
        if not mesh.uv_layers.active:
            info['missing_uv']+=1
            continue
        uv=mesh.uv_layers.active.data
        info['uv_outside']+=sum(min(x.uv)<-1e-5 or max(x.uv)>1.00001 for x in uv)
        for f in mesh.loop_triangles:
            a,b,c=[uv[k].uv for k in f.loops]
            info['zero_uv']+=int(abs((b-a).cross(c-a))<1e-12)
    info.update(raw)
    info.update(count_basis="World-space objects including instances",bounds=[list(lo),list(hi)],raw=raw,weld_distance_world_units=weld,
                welded=welded if weld else None)
    return info


def sample_lift(fixed,moving,delta,count, *, report=False):
    """Test rigid translation on prepared static meshes. Request report=True for coverage."""
    bpy.context.view_layer.update()
    fixed,moving=_meshes(fixed),_meshes(moving)
    if set(fixed)&set(moving):
        raise ValueError("Moving and stationary groups must be disjoint")
    if type(count)!=int or count<2:
        raise ValueError("At least two samples required")
    if not isinstance(delta,(tuple,list,Vector)) or len(delta)!=3 or not all(
            type(x) in (float,int) and math.isfinite(x) for x in delta):
        raise ValueError("Expected a finite 3D translation")
    delta=Vector(delta)
    if not all(math.isfinite(x) for x in delta):
        raise ValueError("Translation outside working range")
    def tree(objects,offset):
        verts=[];faces=[]
        for o in objects:
            n=len(verts)
            faces.extend([tuple(n+i for i in p.vertices) for p in o.data.polygons])
            verts.extend([o.matrix_world@v.co+offset for v in o.data.vertices])
        return BVHTree.FromPolygons(verts,faces)
    stationary=tree(fixed,Vector())
    hits=[i for i in range(count) if stationary.overlap(tree(moving,delta*(i/(count-1))))]
    if report:
        return dict(fixed_objects=len(fixed),moving_objects=len(moving),samples_checked=count,
                    translation=list(delta),intersection_samples=hits)
    return hits
