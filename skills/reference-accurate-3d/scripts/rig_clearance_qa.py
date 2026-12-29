#!/usr/bin/env python3
"""Read-only Blender scene motion surface-overlap checks for declared groups.

Usage: blender -b model.blend --python rig_clearance_qa.py -- manifest.json output.json
Use --self-test with a blank Blender process. Does not save or edit an existing scene.
"""
import sys,json,math
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree


def mesh_tree(obj,depsgraph):
    e=obj.evaluated_get(depsgraph)
    mesh=e.to_mesh()
    if mesh is None:raise ValueError(f"No evaluated mesh: {obj.name}")
    try:
        mesh.calc_loop_triangles()
        verts=[e.matrix_world @ v.co for v in mesh.vertices]
        faces=[tuple(t.vertices) for t in mesh.loop_triangles]
        if not verts or not faces:raise ValueError(f"Empty evaluated mesh: {obj.name}")
        return BVHTree.FromPolygons(verts,faces,all_triangles=True,epsilon=0.0),faces
    finally:
        e.to_mesh_clear()


def run(cfg):
    scene=bpy.context.scene
    start,end,step=[float(cfg[k]) for k in ("start","end","step")]
    if not all(map(math.isfinite,(start,end,step))) or step<=0 or end<start:
        raise ValueError("Invalid sample interval")
    count=math.floor((end-start)/step+1e-10)+1
    if count>20000:raise ValueError("Too many samples; explicitly segment the timeline")
    times=[start+i*step for i in range(count)]
    if end-times[-1]>1e-8:times.append(end)
    groups=cfg["groups"]
    if not isinstance(groups,dict) or not groups:
        raise ValueError("Named groups required")
    for key,names in groups.items():
        if not isinstance(names,list) or not names or len(set(names))!=len(names):
            raise ValueError(f"Empty, duplicate, or invalid group: {key}")
        for n in names:
            o=bpy.data.objects.get(n)
            if o is None or o.type!="MESH" or scene.objects.get(n) is None:
                raise ValueError(f"Missing/nonmesh/non-scene object: {n}")
    pairs=[]
    for p in cfg.get("pairs",[]):
        a,b=p["a"],p["b"]
        if a not in groups or b not in groups:raise ValueError("Unknown group")
        if set(groups[a])&set(groups[b]):raise ValueError("Pair groups must not share object names; use self_groups for self checks")
        name=p.get("name",a+" vs "+b)
        pairs.append((name,a,b))
    self_groups=cfg.get("self_groups",[])
    for key in self_groups:
        if key not in groups:raise ValueError("Unknown self group")
    labels=[name for name,_,_ in pairs]+["self:"+x for x in self_groups]
    if not labels or len(set(labels))!=len(labels):raise ValueError("Unique nonempty checks required")
    used={n for _,a,b in pairs for g in (a,b) for n in groups[g]}
    used.update(n for g in self_groups for n in groups[g])
    failures=[];ledger=[];summary={l:{"failure_samples":0,"max_triangle_pairs":0} for l in labels}
    frame_before=scene.frame_current;sub_before=scene.frame_subframe
    try:
        for t in times:
            f=math.floor(t);scene.frame_set(f,subframe=t-f);bpy.context.view_layer.update()
            deps=bpy.context.evaluated_depsgraph_get()
            cache={n:mesh_tree(bpy.data.objects[n],deps) for n in used}
            row={"frame":t,"checks":{}}
            for label,a,b in pairs:
                hit=[]
                for x in groups[a]:
                    for y in groups[b]:
                        n=len(cache[x][0].overlap(cache[y][0]))
                        if n:hit.append({"a":x,"b":y,"triangle_pairs":n})
                row["checks"][label]=hit
            for key in self_groups:
                hit=[]
                for x in groups[key]:
                    tree,faces=cache[x]
                    # Surface intersections between nonadjacent triangles of one mesh.
                    # Shared-vertex neighbours and identical/reversed pairs excluded.
                    n=sum(1 for i,j in tree.overlap(tree)
                          if i<j and not set(faces[i]).intersection(faces[j]))
                    if n:hit.append({"object":x,"nonadjacent_triangle_pairs":n})
                row["checks"]["self:"+key]=hit
            for label,hit in row["checks"].items():
                n=sum(h.get("triangle_pairs",h.get("nonadjacent_triangle_pairs",0)) for h in hit)
                summary[label]["max_triangle_pairs"]=max(summary[label]["max_triangle_pairs"],n)
                if n:summary[label]["failure_samples"]+=1
            if any(row["checks"].values()):failures.append(t)
            ledger.append(row)
    finally:
        scene.frame_set(frame_before,subframe=sub_before)
    return {"scope":"Evaluated world-space triangle-surface intersection at discrete samples, not continuous collision/containment, minimum distance, physics, or engine qualification.",
            "sample_count":len(times),"failed_sample_count":len(failures),"failed_frames":failures,
            "all_selected_sampled_pairs_clear":not failures,"summary":summary,"ledger":ledger}


def self_test():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,0));a=bpy.context.object;a.name="static"
    bpy.ops.mesh.primitive_cube_add(size=1,location=(-2,0,0));b=bpy.context.object;b.name="moving"
    b.keyframe_insert("location",frame=1);b.location=(0.5,0.2,0.3);b.keyframe_insert("location",frame=2)
    b.location=(2,0,0);b.keyframe_insert("location",frame=3)
    c={"start":1,"end":3,"step":1,"groups":{"A":["static"],"B":["moving"]},"pairs":[{"a":"A","b":"B","name":"cross"}],"self_groups":["A"]}
    r=run(c)
    assert r["sample_count"]==3 and r["failed_frames"]==[2.0],r
    assert r["summary"]["self:A"]["failure_samples"]==0
    print("PASS synthetic: detects middle-frame crossing; static mesh self-check clear")


def main():
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    if args==["--self-test"]:
        self_test()
    elif len(args)==2:
        c=json.loads(Path(args[0]).read_text(encoding="utf-8"))
        r=run(c)
        with Path(args[1]).open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
        print("sample_count",r["sample_count"],"failed_sample_count",r["failed_sample_count"])
    else:raise SystemExit("Pass manifest.json output.json, or --self-test")
if __name__=="__main__":main()
