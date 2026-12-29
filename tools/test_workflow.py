"""Local command and Blender integration checks. No global installation or network."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import struct
import modeling

def call(*args,fail=False):
    cmd=[sys.executable,"-B",str(Path(__file__).with_name("modeling.py")),*map(str,args)]
    p=subprocess.run(cmd,capture_output=True,encoding="utf-8",errors="replace")
    if (p.returncode!=0)!=fail:
        print(p.stdout[-1800:],p.stderr[-1400:])
        raise RuntimeError(cmd)
    if not fail and args[0]=="plan":
        return json.loads(p.stdout)

def run(d,exe):
    image=d/"sample.png"
    image.touch()
    a,b=d/"master.glb",d/"target.glb"
    subprocess.run([exe,"-b","--factory-startup","--disable-autoexec","-t","3","--python-exit-code","1",
                    "--python",str(Path(__file__).with_name("fixture.py")),"--",str(d)],check=True)
    assert call("plan",image)["skills"][0]=="reference-accurate-3d"
    blob=a.read_bytes()
    length=struct.unpack_from("<I",blob,12)[0]
    doc=json.loads(blob[20:20+length])
    for key in ("missing","alpha","missing_uv0","missing_uv1","transform"):
        bad=copy.deepcopy(doc)
        if key=="missing":
            bad["images"]=[{"uri":"lost.png"}]
        elif key=="alpha":
            bad["materials"]=[{"alphaMode":"BLEND"}]
        else:
            primitive=bad["meshes"][0]["primitives"][0]
            bad["images"]=[{"bufferView":0,"mimeType":"image/png"}]
            bad["textures"]=[{"source":0}]
            info={"index":0}
            if key=="missing_uv1":
                info["texCoord"]=1
            if key=="transform":
                info["extensions"]={"KHR_texture_transform":{"texCoord":1}}
            channel="TEXCOORD_"+str(info.get("texCoord",0))
            primitive["attributes"].pop(channel,None)
            slot="metallicRoughnessTexture" if key=="missing_uv1" else "baseColorTexture"
            bad["materials"][primitive["material"]]["pbrMetallicRoughness"][slot]=info
        header=json.dumps(bad).encode()
        header+=b" "*(-len(header)%4)
        fixture=d/(key+".glb")
        fixture.write_bytes(blob[:8]+struct.pack("<II",len(blob)-length+len(header),len(header))
                            +b"JSON"+header+blob[20+length:])
        refused=call("plan",fixture)
        assert refused["mode"]=="agent-guided"
        if key.startswith("missing_uv"):
            assert channel in refused["reasons"][0], refused
        if key=="transform":
            assert "transforms" in refused["reasons"][0], refused
        call("build",fixture,"--out",d/key,fail=True)
        assert not (d/key).exists()
    names=set()
    for profile in modeling.PROFILES:
        plan=call("plan",a,"--profile",profile)
        assert plan["profile"]==profile
        names.update(plan["skills"])
        if profile=="3d-printing":
            assert "texture-baking" not in plan["skills"]
    assert names|{"reference-accurate-3d"}=={p.parent.name for p in (modeling.ROOT/"skills").glob("*/SKILL.md")}
    call("plan",a,b,fail=True)
    call("plan",a,a,"--task","bake",fail=True)
    call("build",image,"--out",d/"unsupported",fail=True)
    call("setup","--venv",d,fail=True)
    for task,options in [("print",["--profile","3d-printing"]),("inspect",["--task","inspect"]),
                         ("optimize",["--triangles","120","--resolution","256"]),
                         ("bake",[b,"--task","bake","--resolution","256"])]:
        path=d/task
        call("build",a,*options,"--out",path)
        result=json.loads((path/"report.json").read_text(encoding="utf-8"))
        assert result["task"]==task
        if task in ("optimize","bake"):
            assert result["glb"]["triangles"]<=120 and result["glb"]["images"]==3
            assert not result["uv"]["conflict_pixels"]
        if task=="print":
            assert result["stl_units"]=="mm" and (path/"model-mm.stl").is_file()
        print("PASS",task,flush=True)
    call("build",a,"--out",d/"bake",fail=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="3D workflow ") as tmp:
        run(Path(tmp),modeling.discover("blender"))
