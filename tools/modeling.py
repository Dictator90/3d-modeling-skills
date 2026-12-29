"""Cross-platform entry point. Discovery and planning never install software."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import venv
from preflight import inspect_input

ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "tools/profiles.json").read_text(encoding="utf-8"))
PY_PACKAGES = dict(line.split("==") for line in (ROOT / "requirements.txt").read_text(
    encoding="utf-8").splitlines() if "==" in line and not line.startswith("#"))
TASKS = {
    "reference": ["reference-accurate-3d"],
    "optimize": ["low-poly-modeling", "smart-uv-mapping", "texture-baking",
                 "pbr-texturing", "game-asset-qa"],
    "bake": ["smart-uv-mapping","texture-baking","pbr-texturing","game-asset-qa"],
    "inspect": ["game-asset-qa"],
    "print": ["low-poly-modeling","game-asset-qa"],
}


def discover(name, override=None):
    """Honor an explicit binary. Never mask a bad override with another installation."""
    explicit=override or os.environ.get(name.upper()+"_BIN")
    if explicit:
        return shutil.which(str(Path(explicit).expanduser()))
    found=shutil.which(name)
    if found:
        return found
    if name=="python":
        return sys.executable
    paths=[]
    if name=="blender":
        if sys.platform=="win32":
            for env in ["ProgramFiles","LOCALAPPDATA"]:
                if env in os.environ:
                    base=Path(os.environ[env])
                    for parent in (base,base/"Programs"):
                        paths.extend(sorted(parent.glob("Blender Foundation/Blender */blender.exe"),reverse=True))
        elif sys.platform=="darwin":
            for apps in (Path("/Applications"),Path.home()/"Applications"):
                paths.extend(sorted(apps.glob("Blender*.app/Contents/MacOS/Blender"),reverse=True))
        else:
            paths=[Path("/snap/bin/blender"),Path("/usr/bin/blender")]
            for base in (Path("/opt"),Path.home()/".local/opt"):
                paths.extend(sorted(base.glob("blender*/blender"),reverse=True))
    elif name=="bob":
        paths=[Path.home()/".local/bin"/f for f in ("bob","bob.exe","bob.cmd")]
    return next((str(p) for p in paths if p.is_file() and os.access(p,os.X_OK)),None)


def environment(blender=None):
    tools={"blender":discover("blender",blender),"bob":discover("bob"),"python":sys.executable}
    installed={}
    for pkg,required in PY_PACKAGES.items():
        try:
            actual=importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            actual=None
        installed[pkg]=dict(installed=actual,tested=required)
    advice=[]
    if not tools["blender"]:
        advice.append("Install Blender from https://www.blender.org/download/ or pass --blender PATH.")
    else:
        try:
            p=subprocess.run([tools["blender"],"--version"],capture_output=True,timeout=20,
                             text=True,errors="replace",check=True)
            version=next(line for line in p.stdout.splitlines() if line.startswith("Blender "))
            tools["blender_version"]=version
        except (OSError,StopIteration,subprocess.SubprocessError) as exc:
            tools["blender_error"]=str(exc)
            advice.append("Blender did not start. Check the executable and its shared libraries.")
    if not tools["bob"]:
        advice.append("Bob is optional. Use Blender directly for modeling.")
    if any(v["installed"]!=v["tested"] for v in installed.values()):
        advice.append("For the tested numerical tools run setup --venv NEW_DIRECTORY with Python 3.12. This is optional for Blender.")
    return dict(system=platform.platform(),architecture=platform.machine(),
                python_version=platform.python_version(),tools=tools,packages=installed,advice=advice)


def setup(dest):
    if dest.exists() or dest.is_symlink():
        raise ValueError("Provide a new environment directory. Existing environments are never modified.")
    if dest.resolve().is_relative_to(ROOT):
        raise ValueError("Choose an environment outside the plugin.")
    if sys.version_info<(3,12):
        raise ValueError("Create the numerical environment with Python 3.12 or later.")
    venv.EnvBuilder(with_pip=True).create(dest)
    python=dest/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    subprocess.run([str(python),"-I","-m","pip","--isolated","install","--only-binary=:all:",
                    "-r",str(ROOT/"requirements.txt")],check=True)
    subprocess.run([str(python),"-I","-c","import numpy,scipy,PIL"],check=True)
    return dict(python=str(python))


def plan(args):
    inputs=[p.resolve(strict=True) for p in args.inputs]
    if not all(p.is_file() for p in inputs):
        raise ValueError("Provide files, not folders.")
    photos={".png",".jpg",".jpeg",".webp",".tif",".tiff"}
    meshes={".glb",".blend",".fbx",".obj",".stl",".gltf"}
    kinds={p.suffix.lower() for p in inputs}
    if kinds-(photos|meshes):
        raise ValueError("Unknown input format")
    task=args.task
    if task=="auto":
        if kinds & photos:
            task="reference"
        elif args.profile=="3d-printing":
            task="print"
        elif len(inputs)==1:
            task="optimize"
        else:
            raise ValueError("Multiple models are ambiguous. Set --task bake (high then low) or --task inspect.")
    if task=="bake" and (len(inputs)!=2 or len(set(inputs))!=2 or not kinds<=meshes):
        raise ValueError("Pass the distinct high and low files in that order.")
    if task=="reference" and not kinds & photos:
        raise ValueError("Reference work requires an image.")
    if task!="reference" and not kinds<=meshes:
        raise ValueError("This task requires model files.")
    if task in ("optimize","print") and len(inputs)!=1:
        raise ValueError("Use one master at a time.")
    profile="3d-printing" if task=="print" else args.profile
    if profile=="3d-printing" and task in ("optimize","bake"):
        raise ValueError("The print profile does not use a game atlas.")
    settings=dict(PROFILES[profile])
    if args.triangles is not None:
        if args.triangles<4 or profile=="3d-printing":
            raise ValueError("Invalid game triangle budget")
        settings["triangles"]=args.triangles
    if args.resolution is not None:
        if profile=="3d-printing":
            raise ValueError("No map size for STL")
        settings["resolution"]=args.resolution
    stages=TASKS[task][:]
    if task=="reference":
        stages+=TASKS["print" if profile=="3d-printing" else "optimize"]
    supported=task in ("optimize","bake","print","inspect") and kinds=={".glb"}
    reasons=[]
    if supported:
        for index,path in enumerate(inputs):
            try:
                inspect_input(path,project_materials=index==0 and task in ("bake","optimize"))
            except (ValueError,TypeError,KeyError,AttributeError) as exc:
                reasons.append(f"{path.name}: {exc}")
        supported=not reasons
    return dict(task=task,profile=profile,settings=settings,inputs=list(map(str,inputs)),reasons=reasons,
                skills=stages,mode="static-glb" if supported else "agent-guided")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender",help="Blender executable, also BLENDER_BIN")
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("doctor")
    commands.add_parser("setup").add_argument("--venv",type=Path,required=True)
    for name in ("plan","build"):
        cmd=commands.add_parser(name)
        cmd.add_argument("inputs",type=Path,nargs="+")
        cmd.add_argument("--profile",choices=PROFILES,default="mobile")
        cmd.add_argument("--task",choices=["auto",*TASKS],default="auto")
        cmd.add_argument("--triangles",type=int)
        cmd.add_argument("--resolution",type=int,choices=[128,256,512,1024,2048,4096])
        if name=="build":
            cmd.add_argument("--out",type=Path,required=True)
            cmd.add_argument("--threads",type=int,choices=range(1,33),default=4)
    args=parser.parse_args()
    if args.command=="doctor":
        result=environment(args.blender)
    elif args.command=="setup":
        result=setup(args.venv.expanduser().absolute())
    else:
        result=plan(args)
        if args.command=="build":
            if result["mode"]!="static-glb":
                raise ValueError(" ".join(result["reasons"]) or "Use plan and the guided skills for this input.")
            exe=discover("blender",args.blender)
            if not exe:
                raise ValueError("Blender was not found. Run doctor.")
            out=args.out.resolve()
            if out.is_relative_to(ROOT):
                raise ValueError("Choose a new output directory outside this plugin.")
            out.mkdir(parents=True,exist_ok=False)
            job=out/"job.json"
            job.write_text(json.dumps(result,indent=2),encoding="utf-8")
            subprocess.run([exe,"-b","--factory-startup","--disable-autoexec","-t",str(args.threads),
                "--python-exit-code","1","--python",str(ROOT/"tools/build.py"),"--",str(job)],check=True)
            result=json.loads((out/"report.json").read_text(encoding="utf-8"))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit(f"Modeling error: {exc}")
