"""Blender Cycles high-to-low projection helpers. Use a disposable working scene."""
import math
from pathlib import Path
import tempfile
import shutil
import bpy
from mathutils import Vector


def _bounds(group):
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in group:
        evaluated = obj.evaluated_get(graph)
        if not len(evaluated.data.polygons):
            raise ValueError(f"{obj.name}: mesh has no faces")
        points.extend(evaluated.matrix_world @ Vector(v) for v in evaluated.bound_box)
    if not all(math.isfinite(x) for v in points for x in v):
        raise ValueError("Non-finite group bounds")
    return tuple(Vector([fn(p[k] for p in points) for k in range(3)]) for fn in (min, max))


def isolate(groups, distance=1.0, gap=2.0, *, ray_limit=.01, ao_distance=.015, extrusion=.003):
    """Separate whole groups along X. Pass the same projection distances as bake."""
    groups = [list(g) for g in groups]
    if not groups or not all(groups):
        raise ValueError("Nonempty projection groups required")
    if not all(math.isfinite(x) and x > 0 for x in (distance,gap,ray_limit,ao_distance,extrusion)):
        raise ValueError("Positive finite spacing and projection distances required")
    bpy.context.view_layer.update()
    saved = {}
    for group in groups:
        for obj in group:
            if (obj in saved or obj.type != 'MESH' or obj.parent or obj.constraints
                    or obj.animation_data or obj.library):
                raise ValueError(f"{obj.name}: use disjoint, unparented static mesh copies")
            saved[obj] = obj.location.copy()
    bounds = [_bounds(g) for g in groups]
    clearance = 2 * (ray_limit + extrusion + ao_distance)
    step = max(distance*gap, max((hi-lo).x for lo,hi in bounds) + clearance*1.1)
    try:
        for index,(group,(lo,hi)) in enumerate(zip(groups,bounds)):
            delta = Vector(((index-(len(groups)-1)*.5)*step,0,0)) - (lo+hi)*.5
            for obj in group:
                obj.location += delta
        bpy.context.view_layer.update()
        after = [_bounds(g) for g in groups]
        if any(right[0].x-left[1].x < clearance for left,right in zip(after,after[1:])):
            raise ValueError("Projection groups are not safely separated")
        return saved
    except Exception:
        restore(saved)
        raise


def restore(saved):
    for o,location in saved.items():
        o.location=location
    bpy.context.view_layer.update()


def direct_source(material):
    tree = material.node_tree
    out = tree.get_output_node('CYCLES') if tree else None
    if not out or out.mute:
        raise ValueError(f"{material.name}: missing active Cycles material output")
    links = out.inputs['Surface'].links
    if len(links)!=1 or links[0].is_muted or not links[0].is_valid:
        raise ValueError(f"{material.name}: expected a connected surface")
    node = links[0].from_node
    if node.type != 'BSDF_PRINCIPLED' or node.mute:
        raise ValueError(f"{material.name}: connect a single Principled BSDF directly to Surface")
    return out, node


def emit(material, source, mode, ao_distance, samples):
    """Reuse the original active source after switching the output to emission."""
    tree=material.node_tree
    out,bsdf=source
    shader=tree.nodes.new('ShaderNodeEmission')
    def connect(src, dst):
        if src.is_linked:
            tree.links.new(src.links[0].from_socket,dst)
        else:
            dst.default_value=src.default_value
    if mode=='BaseColor':
        connect(bsdf.inputs['Base Color'],shader.inputs['Color'])
    elif mode=='ORM':
        ao=tree.nodes.new('ShaderNodeAmbientOcclusion')
        ao.samples=samples
        ao.inputs['Distance'].default_value=ao_distance
        combine=tree.nodes.new('ShaderNodeCombineColor')
        tree.links.new(ao.outputs['AO'],combine.inputs[0])
        connect(bsdf.inputs['Roughness'],combine.inputs[1])
        connect(bsdf.inputs['Metallic'],combine.inputs[2])
        tree.links.new(combine.outputs[0],shader.inputs[0])
    else:
        raise ValueError(mode)
    tree.links.new(shader.outputs[0],out.inputs['Surface'])

def bake(target, sources, directory, resolution=1024, extrusion=.003, ray_limit=.01,
         margin=5, ao_distance=.015, samples=8):
    """One triangulated low mesh with a non-overlapping atlas, one or more sources."""
    directory=Path(directory).resolve(strict=True)
    for name in ('Normal.png','BaseColor.png','ORM.png'):
        if (directory/name).exists() or (directory/name).is_symlink():
            raise FileExistsError(f"Choose a fresh output directory. Refusing to overwrite {name}")
    sources = list(sources)
    if not sources or target in sources or not target.data.uv_layers.active:
        raise ValueError("Check high/low selection and UVs")
    if any(len(p.vertices)!=3 for p in target.data.polygons):
        raise ValueError("Freeze target triangles first")
    if len(set(sources)) != len(sources):
        raise ValueError("Select distinct source meshes and one independent target")
    if target.data.users != 1 or any(o.type!='MESH' or not o.data.polygons for o in [target,*sources]):
        raise ValueError("Use a private bake target and nonempty mesh sources")
    if any(not o.material_slots for o in sources):
        raise ValueError("Every source needs an explicit material")
    for obj in sources:
        for slot in obj.material_slots:
            if slot.material is None:
                raise ValueError(f"{obj.name}: empty material slot")
            direct_source(slot.material)
    if not all(math.isfinite(x) and x>0 for x in (ray_limit,extrusion,ao_distance)):
        raise ValueError("Use positive finite ray, cage and AO distances")
    if type(resolution)!=int or not 1<=resolution<=16384 or type(margin)!=int or not 0<=margin<resolution/2:
        raise ValueError("Invalid image size or margin")
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=1
    scene.cycles.device='CPU'
    bpy.ops.object.select_all(action='DESELECT')
    for o in [*sources,target]:
        o.select_set(True)
    bpy.context.view_layer.objects.active=target
    old={slot:slot.material for o in sources for slot in o.material_slots}
    if not all(old.values()):
        raise ValueError("Empty source slot")
    mats={m:m.copy() for m in set(old.values())}
    linked={m:direct_source(m) for m in mats.values()}
    dest=bpy.data.materials.new('Bake destination')
    dest.use_nodes=True
    target.data.materials.clear()
    target.data.materials.append(dest)
    nodes=dest.node_tree.nodes
    tex=nodes.new('ShaderNodeTexImage')
    nodes.active=tex
    images={}
    try:
        for slot,m in old.items():
            slot.material=mats[m]
        for mode in ('Normal','BaseColor','ORM'):
            print('STATUS baking',mode,flush=True)
            image=bpy.data.images.new(mode,resolution,resolution,alpha=False)
            space='sRGB' if mode=='BaseColor' else 'Non-Color'
            try:
                image.colorspace_settings.name=space
            except (TypeError,ValueError) as exc:
                raise ValueError(f"{mode}: color configuration must provide {space}") from exc
            tex.image=image
            if mode!='Normal':
                for mat in mats.values():
                    emit(mat,linked[mat],mode,ao_distance,samples)
            result=bpy.ops.object.bake(type='NORMAL' if mode=='Normal' else 'EMIT',
                use_selected_to_active=True, use_cage=False, cage_extrusion=extrusion,
                max_ray_distance=ray_limit, normal_space='TANGENT', normal_g='POS_Y',
                margin=margin, margin_type='EXTEND', use_clear=True)
            if 'FINISHED' not in result:
                raise RuntimeError(f"Bake failed for {mode}")
            dest_path=directory/(mode+'.png')
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                staged=Path(tmp)/dest_path.name
                image.filepath_raw=str(staged)
                image.file_format='PNG'
                image.save()
                with staged.open("rb") as src, dest_path.open("xb") as output:
                    shutil.copyfileobj(src,output)
            image.filepath_raw=str(dest_path)
            images[mode]=image
    finally:
        for slot,m in old.items():
            slot.material=m
        for mat in mats.values():
            bpy.data.materials.remove(mat)
    return images
