"""Blender worker for a single static GLB asset. Run via modeling.py."""
import bpy
import bmesh
import json
from pathlib import Path
import runpy
import sys
import numpy as np
from mathutils import Matrix

ROOT=Path(__file__).resolve().parents[1]
def script(skill,name):
    return runpy.run_path(str(ROOT/"skills"/skill/"scripts"/(name+".py")))

detail=runpy.run_path(str(ROOT/"tools/detail_budget.py"))
inspect_input=runpy.run_path(str(ROOT/"tools/preflight.py"))["inspect_input"]
qa=script("game-asset-qa","inspect_asset")
low=script("low-poly-modeling","prepare")
atlas=script("smart-uv-mapping","atlas")
coverage=script("smart-uv-mapping","coverage")
baker=script("texture-baking","project")
pbr=script("pbr-texturing","pbr")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0


def load(path):
    inspect_input(path)
    old_images=set(bpy.data.images)
    if 'FINISHED' not in bpy.ops.import_scene.gltf(filepath=str(path),import_shading="NORMALS"):
        raise ValueError(f"Cannot import {path}")
    bpy.context.view_layer.update()
    for image in set(bpy.data.images)-old_images:
        if min(image.size)<=0 or not len(image.pixels):
            raise ValueError(f"{image.name}: image could not be decoded")
    selected=list(bpy.context.selected_objects)
    meshes=[o for o in selected if o.type=="MESH"]
    if not meshes or any(o.type not in ("MESH","EMPTY") or o.animation_data or
                         o.modifiers or o.constraints or (o.type=='MESH' and o.data.shape_keys)
                         for o in selected):
        raise ValueError("This worker needs static meshes. Use agent-guided steps for animation or other scene data.")
    worlds={o:o.matrix_world.copy() for o in meshes}
    for o,w in worlds.items():
        if abs(w.to_3x3().determinant())<1e-15:
            raise ValueError(f"{o.name}: singular transform")
        o.data=o.data.copy()
        o.parent=None
        o.data.transform(w)
        if w.to_3x3().determinant()<0:
            o.data.flip_normals()
        o.matrix_world=Matrix.Identity(4)
        o.data.update()
    for o in selected:
        if o.type=="EMPTY":
            bpy.data.objects.remove(o,do_unlink=True)
    bpy.context.view_layer.update()
    return meshes


def arrays(obj):
    m=obj.data
    m.calc_loop_triangles()
    v=np.empty(len(m.vertices)*3,np.float32)
    f=np.empty(len(m.loop_triangles)*3,np.int32)
    m.vertices.foreach_get("co",v)
    m.loop_triangles.foreach_get("vertices",f)
    return v.reshape(-1,3).astype(float),f.reshape(-1,3)


def reduce(source,budget,report):
    # glTF splits vertices along UVs, hard edges and material boundaries.
    # Join coincident corners on reduction copies only.
    clean=[]
    for original in source:
        obj=original.copy()
        obj.data=original.data.copy()
        bm=bmesh.new()
        try:
            bm.from_mesh(obj.data)
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-8)
            bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=1e-9)
            bm.to_mesh(obj.data)
        finally:
            bm.free()
        obj.data.update()
        clean.append(obj)
    source=clean
    info=[detail["profile"](*arrays(o)) for o in source]
    remaining=budget
    for _ in range(6):
        result=[]
        limits=detail["allocate"](info,remaining)
        decisions=[]
        for original,row,n in zip(source,info,limits):
            o=original.copy()
            o.data=original.data.copy()
            bpy.context.scene.collection.objects.link(o)
            sweep=detail["rebuild"](row,n)
            if sweep is not None:
                v,f=sweep
                o.data.clear_geometry()
                o.data.from_pydata(v.tolist(),[],f.tolist())
                o.data.update()
                for face in o.data.polygons:
                    face.use_smooth=True
            elif n<row["count"]:
                atlas["select"]([o])
                mod=o.modifiers.new("Budget","DECIMATE")
                mod.ratio=min(1.,(n+.1)/row["count"])
                mod.use_collapse_triangulate=True
                bpy.ops.object.modifier_apply(modifier=mod.name)
            if not len(o.data.polygons):
                raise ValueError("A part collapsed. Increase budget or simplify manually.")
            decisions.append(detail["record"](o.name,row,n,len(o.data.polygons),sweep is not None))
            result.append(o)
        actual=qa["mesh_report"](result)["triangles"]
        if actual<=budget:
            for original,reduced,entry in zip(source,result,decisions):
                detail["audit"](arrays(original),arrays(reduced),entry)
            for obj in clean:
                mesh=obj.data
                bpy.data.objects.remove(obj,do_unlink=True)
                if not mesh.users:
                    bpy.data.meshes.remove(mesh)
            report["detail_budget"]=decisions
            return result
        remaining-=actual-budget+2
        for o in result:
            bpy.data.objects.remove(o,do_unlink=True)
    raise ValueError("Cannot preserve all parts under this budget. Use a guided rebuild.")


def build(job,out):
    task=job["task"]
    cfg=job["settings"]
    paths=job["inputs"]
    report={"backend":"blender","profile":job["profile"],"task":task,"source":paths,"review_required":True}
    reset()
    if task=="inspect":
        report["files"]=[]
        for path in paths:
            reset()
            meshes=load(path)
            report["files"].append(dict(file=path,glb=qa["glb_summary"](Path(path)),
                                         mesh=qa["mesh_report"](meshes,1e-6)))
        return report
    if task=="print":
        if len(paths)!=1:
            raise ValueError("Provide one print source")
        meshes=load(paths[0])
        stats=qa["mesh_report"](meshes,1e-6)
        if (stats["welded"]["nonmanifold"] or stats["raw"]["degenerate"]
            or stats["welded"]["inconsistent_winding"] or stats["welded"]["degenerate"]):
            raise ValueError("Open, inconsistently wound or degenerate mesh. Repair the source before print export.")
        atlas["select"](meshes)
        path=out/"model-mm.stl"
        bpy.ops.wm.stl_export(filepath=str(path),export_selected_objects=True,global_scale=1000.,
                              use_scene_unit=False,forward_axis='Y',up_axis='Z')
        reset()
        bpy.ops.wm.stl_import(filepath=str(path),global_scale=.001,use_scene_unit=False,
                              forward_axis='Y',up_axis='Z')
        again=qa["mesh_report"](list(bpy.context.selected_objects),1e-6)
        if (not np.allclose(stats["bounds"],again["bounds"],atol=1e-6)
            or again["triangles"]!=stats["triangles"] or again["welded"]["nonmanifold"]
            or again["welded"]["inconsistent_winding"] or again["raw"]["degenerate"]):
            raise ValueError("STL round trip failed. Check units, bounds and topology.")
        report.update(stl_units="mm",mesh=stats,reimport=again)
        return report

    inspect_input(paths[0],project_materials=True)
    high=load(paths[0])
    source=qa["mesh_report"](high)
    if task=="bake":
        targets=load(paths[1])
    else:
        grouped=detail["projection_groups"]([arrays(o) for o in high],[o.name for o in high],
            cfg["triangles"],cfg["resolution"],report,job.get("keep_parts",False))
        targets=reduce([high[g[0]] for g in grouped],cfg["triangles"],report)
    for obj in targets:
        while obj.data.uv_layers:
            obj.data.uv_layers.remove(obj.data.uv_layers[0])
        obj.data.materials.clear()
        if obj.data.has_custom_normals:
            atlas["select"]([obj])
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    size=cfg["resolution"]
    gutter=max(2,size//256)
    atlas["pack"](targets,size,gutter)
    low["triangulate"](targets)
    report["budget"]=low["inventory"](targets,cfg["triangles"])
    split=set()
    owners,stats=coverage["ownership"](targets,size,split)
    repaired=0
    for attempt in range(5):
        if not split:
            break
        repaired+=len(split)
        # Project each folded triangle onto its own plane and separate it
        # from the original island before asking Blender to repack.
        for serial,(i,face) in enumerate(sorted(split)):
            mesh=targets[i].data
            poly=mesh.polygons[face]
            a,b,c=[mesh.vertices[k].co for k in poly.vertices]
            axis=(b-a).normalized()
            up=axis.cross(c-a).length
            if up<=0:
                raise ValueError("Degenerate triangle during UV repair")
            scale=max((b-a).length,(c-a).length)
            for loop,(x,y) in zip(poly.loop_indices,[(0,0),((b-a).length,0),((c-a).dot(axis),up)]):
                mesh.uv_layers.active.data[loop].uv=(3+serial*3+x/scale,y/scale)
        atlas["pack"](targets,size,gutter,prepared=targets)
        split=set()
        owners,stats=coverage["ownership"](targets,size,split)
    if split:
        raise ValueError("Unresolved folded or overlapping UVs after five repacks")
    report["reprojected_faces"]=repaired
    report["uv"]=stats
    seen=set(owners[owners>=0])
    missing=[o.name for i,o in enumerate(targets) if i not in seen]
    print("Atlas:",stats,"Unsampled:",missing,flush=True)
    if stats["conflict_pixels"] or missing:
        raise ValueError("Atlas conflict or unsampled part. Review the UVs or increase map size.")
    scale=max(b-a for a,b in zip(*source["bounds"]))
    rays=dict(extrusion=.012*scale,ray_limit=.04*scale,ao_distance=.04*scale)
    if task=="bake":
        low_bounds=qa["mesh_report"](targets)["bounds"]
        if not np.allclose(source["bounds"],low_bounds,rtol=0,atol=.04*scale):
            raise ValueError("The high and low inputs must be aligned at the same scale")
        groups=[[*high,*targets]]
    else:
        groups=[[*[high[i] for i in g],target] for g,target in zip(grouped,targets)]
    snap=baker["isolate"](groups,distance=scale,**rays)
    temp=[]
    for o in targets:
        obj=o.copy()
        obj.data=o.data.copy()
        bpy.context.scene.collection.objects.link(obj)
        temp.append(obj)
        o.hide_render=True
    atlas["select"](temp)
    if len(temp)>1:
        bpy.ops.object.join()
    target=bpy.context.object
    try:
        images=baker["bake"](target,high,out,resolution=size,margin=gutter,samples=cfg["samples"],**rays)
        values=np.empty(size*size*4,np.float32)
        images["Normal"].pixels.foreach_get(values)
        report["backfacing_normal_pixels"]=int(((values.reshape(size,size,4)[:,:,2]<.49)&(owners>=0)).sum())
    finally:
        baker["restore"](snap)
    for o in [*high,target]:
        bpy.data.objects.remove(o,do_unlink=True)
    mat=pbr["material"](out)
    for obj in targets:
        obj.hide_render=False
        obj.data.materials.append(mat)
        for f in obj.data.polygons:
            f.material_index=0
    before=qa["mesh_report"](targets)
    if before["degenerate"] or before["zero_uv"] or before["uv_outside"]:
        raise ValueError("Invalid geometry or atlas. Inspect target manually.")
    report.update(master=source,target=before,projection=rays)
    atlas["select"](targets)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"model.blend"))
    path=out/"model.glb"
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",export_tangents=True,
                              use_selection=True,export_animations=False)
    report["glb"]=qa["glb_summary"](path)
    reset()
    imported=load(path)
    after=qa["mesh_report"](imported,1e-6)
    report["reimport"]=after
    if (before["triangles"]!=after["triangles"] or after["missing_uv"] or after["degenerate"]
        or not np.allclose(before["bounds"],after["bounds"],atol=1e-6)
        or report["glb"]["images"]!=3 or "TANGENT" not in report["glb"]["attributes"]
        or not all(all(m.values()) for m in report["glb"]["pbr"])):
        raise ValueError("Check geometry and material channels after GLB export")
    return report


if __name__=="__main__":
    job_file=Path(sys.argv[-1])
    out=job_file.parent
    result=build(json.loads(job_file.read_text(encoding="utf-8")),out)
    with (out/"report.json").open("x",encoding="utf-8") as file:
        json.dump(result,file,indent=2,allow_nan=False)
