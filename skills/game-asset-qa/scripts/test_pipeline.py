"""Run with Blender in a new background process. Creates only temporary files."""
from pathlib import Path
import tempfile
import runpy
import bpy
import json
import struct
import numpy as np

skills = Path(__file__).resolve().parents[2]

def helper(skill, filename):
    return runpy.run_path(str(skills / skill / 'scripts' / (filename+'.py')))

low = helper('low-poly-modeling', 'prepare')
atlas = helper('smart-uv-mapping', 'atlas')
coverage = helper('smart-uv-mapping', 'coverage')
baker = helper('texture-baking', 'project')
pbr = helper('pbr-texturing', 'pbr')
qa = helper('game-asset-qa', 'inspect_asset')

def cube(name):
    bpy.ops.mesh.primitive_cube_add(size=.1,calc_uvs=False)
    mesh = bpy.context.object
    mesh.name = name
    return mesh

def rejected(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("Expected validation failure")

def negative(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    a,b=cube("Fixed"),cube("Moving")
    b.location.x=-2
    rejected(lambda:baker["isolate"]([[a],[b],[b]]))
    assert b.location.x==-2
    snap=baker["isolate"]([[a],[b]])
    assert abs(a.location.x-b.location.x)>.15
    baker["restore"](snap)
    assert a.location.x==0 and b.location.x==-2
    for moving,count,delta in [([],101,(0,0,1)),([b],0,(0,0,1)),([b],1,(0,0,1)),
                              ([b],3,(0,0,float("nan"))),([a],3,(0,0,1))]:
        rejected(lambda:qa["sample_lift"]([a],moving,delta,count))
    atlas["pack"]([a],128,3)
    b.rotation_euler.z=.4
    rejected(lambda:atlas["reuse"](a,b))
    a.data.polygons[0].flip()
    a.data.update()
    assert qa["mesh_report"]([a],1e-6)["welded"]["inconsistent_winding"]>0
    a.scale.z=0
    check=qa["mesh_report"]([a],1e-6)
    assert check["raw"]["degenerate"]==8 and check["welded"]["triangles"]<12
    raw=struct.pack("<12f6H",0,0,0,1,0,0,1,1,0,0,1,0,0,1,2,2,3,0)
    doc=dict(asset=dict(version="2.0"),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0)],
        buffers=[dict(byteLength=len(raw))], bufferViews=[dict(buffer=0,byteLength=48),
        dict(buffer=0,byteOffset=48,byteLength=12)],accessors=[
        dict(bufferView=0,componentType=5126,count=4,type="VEC3",min=[0,0,0],max=[1,1,0])]+[
        dict(bufferView=1,byteOffset=i*6,componentType=5123,count=3,type="SCALAR") for i in (0,1)],
        meshes=[dict(primitives=[dict(attributes=dict(POSITION=0),indices=i) for i in (1,2)])])
    data=json.dumps(doc).encode()
    data+=b" "*(-len(data)%4)
    path=out/"shared.glb"
    path.write_bytes(struct.pack("<4sIII4s",b"glTF",2,28+len(data)+len(raw),len(data),b"JSON")+
                     data+struct.pack("<I4s",len(raw),b"BIN\\0")+raw)
    info=qa["glb_summary"](path)
    assert info["exported_vertices"]==4 and info["primitive_position_records"]==8

def test(out):
    negative(out)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    master = cube('Master')
    mat = bpy.data.materials.new('Metal')
    mat.use_nodes = True
    tree=mat.node_tree
    inactive=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    inactive.inputs['Base Color'].default_value=(0,1,0,1)
    node=tree.nodes.new('ShaderNodeBsdfPrincipled')
    output=tree.get_output_node('CYCLES')
    tree.links.new(node.outputs[0],output.inputs['Surface'])
    node.inputs['Base Color'].default_value = (.6,.2,.05,1)
    node.inputs['Roughness'].default_value = .35
    node.inputs['Metallic'].default_value = .8
    master.data.materials.append(mat)
    bevel=master.modifiers.new('Rim','BEVEL')
    bevel.width=.002
    bevel.segments=3
    target=cube('Low')
    atlas['pack']([target],128,3)
    low['triangulate']([target])
    duplicate=target.copy()
    duplicate.data=target.data.copy()
    bpy.context.scene.collection.objects.link(duplicate)
    duplicate.location.x=.25
    atlas['reuse'](target, duplicate)
    assert low['inventory']([target,duplicate],24)['triangles']==24
    owners,one=coverage['ownership']([target],128)
    _,two=coverage['ownership']([target,duplicate],128)
    assert one['occupied_pixels']>100 and not one['conflict_pixels']
    assert two['conflict_pixels']==one['occupied_pixels']
    saved=baker['isolate']([[master,target],[duplicate]])
    assert abs(target.location.x-duplicate.location.x)>.15
    assert (master.location-target.location).length<1e-6
    baker['restore'](saved)
    tree.links.remove(output.inputs['Surface'].links[0])
    rejected(lambda:baker['bake'](target,[master],out,resolution=128,margin=3,samples=2))
    assert not list(out.glob('*.png'))
    tree.links.new(node.outputs[0],output.inputs['Surface'])
    maps=baker['bake'](target,[master],out,resolution=128,margin=3,samples=2)
    assert len(maps)==3
    interior=owners>=0
    for axis in (0,1):
        for shift in (-4,4):
            interior &= np.roll(owners,shift,axis=axis)>=0
    assert interior.sum()>100
    for key,expected in [('BaseColor',(.6,.2,.05)),('ORM',(1,.35,.8)),('Normal',(.5,.5,1))]:
        rgb=np.array(maps[key].pixels[:]).reshape(128,128,4)[interior,:3]
        if key=='BaseColor':
            rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
        median=np.median(rgb,axis=0)
        print('Measured',key,median,flush=True)
        assert np.allclose(median,expected,atol=.025), (key,median)
    original=(out/"Normal.png").read_bytes()
    try:
        baker['bake'](target,[master],out,resolution=128,margin=3,samples=2)
    except FileExistsError:
        assert (out/"Normal.png").read_bytes()==original
    else:
        raise AssertionError("An existing bake was overwritten")
    baked=pbr['material'](out)
    target.data.materials[0]=baked
    duplicate.data.materials.append(baked)
    assert not qa['sample_lift']([target],[duplicate],(0,0,.05),3)
    atlas['select']([target,duplicate])
    path=out/'sample.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),use_selection=True,export_tangents=True)
    result=qa['glb_summary'](path)
    assert result['triangles']==24 and result['images']==3
    assert all(result['pbr'][0].values())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    check=qa['mesh_report'](list(bpy.context.selected_objects),1e-6)
    assert check['welded']['nonmanifold']==0 and check['welded']['triangles']==24
    assert check['triangles']==24 and not any(check[k] for k in ['zero_uv','missing_uv','degenerate','uv_outside'])
    meshes=list(bpy.context.selected_objects)
    lift=qa['sample_lift'](meshes[:1],meshes[1:],(0,0,.05),3,report=True)
    assert not lift["intersection_samples"] and lift["samples_checked"]==3
    print('PASS: UV sharing, map projection, PBR channels, lift and GLB round trip')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        test(Path(td))
