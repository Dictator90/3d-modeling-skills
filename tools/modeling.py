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
from preflight import inspect_input, portable_checks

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


def portable_packages():
    names=["numpy","scipy","Pillow","trimesh","xatlas","fast-simplification","point-cloud-utils"]
    missing=[]
    for name in names:
        try:
            importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(name)
    return missing


def environment(blender=None,backend="auto"):
    tools={"blender":discover("blender",blender),"bob":discover("bob"),"python":sys.executable}
    installed={}
    for pkg,required in PY_PACKAGES.items():
        try:
            actual=importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            actual=None
        installed[pkg]=dict(installed=actual,tested=required)
    advice=[]
    if backend=="portable":
        tools["blender_probe"]="skipped"
    elif not tools["blender"]:
        advice.append("Use the portable worker or set --blender PATH.")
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
        advice.append("Bob is optional for parametric modeling.")
    if any(v["installed"]!=v["tested"] for v in installed.values()):
        advice.append("For the tested numerical tools run setup --venv NEW_DIRECTORY with Python 3.12. This is optional for Blender.")
    missing=portable_packages()
    if missing:
        advice.append("For CPU processing without Blender run setup --portable --venv NEW_DIRECTORY.")
    module=Path(os.environ.get("MESHOPT_MODULE",str(Path(sys.prefix)/"node_modules/meshoptimizer/meshopt_simplifier.js")))
    tools["node"]=shutil.which("node")
    tools["meshoptimizer"]=str(module) if module.is_file() else None
    return dict(portable_missing=missing,system=platform.platform(),architecture=platform.machine(),
                python_version=platform.python_version(),tools=tools,packages=installed,advice=advice)


def setup(dest,portable=False,meshoptimizer=False):
    if dest.exists() or dest.is_symlink():
        raise ValueError("Provide a new environment directory. Existing environments are never modified.")
    if dest.resolve().is_relative_to(ROOT):
        raise ValueError("Choose an environment outside the plugin.")
    if sys.version_info<(3,12):
        raise ValueError("Create the numerical environment with Python 3.12 or later.")
    if meshoptimizer and (not portable or not shutil.which("npm") or not shutil.which("node")):
        raise ValueError("--meshoptimizer needs --portable, Node.js and npm")
    venv.EnvBuilder(with_pip=True).create(dest)
    python=dest/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    requirements="requirements-portable.txt" if portable else "requirements.txt"
    subprocess.run([str(python),"-I","-m","pip","--isolated","install","--only-binary=:all:",
                    "-r",str(ROOT/requirements)],check=True)
    subprocess.run([str(python),"-I","-c","import numpy,scipy,PIL"],check=True)
    if portable:
        subprocess.run([str(python),"-I","-c","import trimesh,xatlas,fast_simplification,point_cloud_utils"],check=True)
    if meshoptimizer:
        subprocess.run([shutil.which("npm"),"install","--prefix",str(dest),"--ignore-scripts",
                        "--no-audit","--no-fund","meshoptimizer@1.3.0"],check=True)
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
    backend=args.backend
    if backend=="auto":
        backend="blender" if args.blender or os.environ.get("BLENDER_BIN") or discover("blender") else "portable"
    if args.simplifier!="auto" and (backend!="portable" or task!="optimize"):
        raise ValueError("Choose --backend portable with optimize to override the simplifier.")
    if supported:
        for index,path in enumerate(inputs):
            try:
                project=index==0 and task in ("bake","optimize")
                doc=inspect_input(path,project_materials=project)
                if backend=="portable":
                    portable_checks(doc,project)
            except (ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
                reasons.append(f"{path.name}: {exc}")
        supported=not reasons
    if args.keep_parts and task!="optimize":
        raise ValueError("--keep-parts only applies to optimization")
    return dict(backend=backend,keep_parts=args.keep_parts,simplifier=args.simplifier,task=task,profile=profile,settings=settings,inputs=list(map(str,inputs)),reasons=reasons,
                skills=stages,mode="static-glb" if supported else "agent-guided")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender",help="Blender executable, also BLENDER_BIN")
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("doctor").add_argument("--backend",choices=["auto","portable","blender"],default="auto")
    install=commands.add_parser("setup")
    install.add_argument("--portable",action="store_true")
    install.add_argument("--meshoptimizer",action="store_true")
    install.add_argument("--venv",type=Path,required=True)
    for name in ("plan","build"):
        cmd=commands.add_parser(name)
        cmd.add_argument("--keep-parts",action="store_true",help="Keep repeated surface relief as separate geometry")
        cmd.add_argument("inputs",type=Path,nargs="+")
        cmd.add_argument("--backend",choices=["auto","blender","portable"],default="auto")
        cmd.add_argument("--simplifier",choices=["auto","meshoptimizer","fast"],default="auto")
        cmd.add_argument("--profile",choices=PROFILES,default="mobile")
        cmd.add_argument("--task",choices=["auto",*TASKS],default="auto")
        cmd.add_argument("--triangles",type=int)
        cmd.add_argument("--resolution",type=int,choices=[128,256,512,1024,2048,4096])
        if name=="build":
            cmd.add_argument("--out",type=Path,required=True)
            cmd.add_argument("--threads",type=int,choices=range(1,33),default=4)
    args=parser.parse_args()
    if args.command=="doctor":
        result=environment(args.blender,args.backend)
    elif args.command=="setup":
        result=setup(args.venv.expanduser().absolute(),args.portable,args.meshoptimizer)
    else:
        result=plan(args)
        if args.command=="build":
            if result["mode"]!="static-glb":
                raise ValueError(" ".join(result["reasons"]) or "Use plan and the guided skills for this input.")
            portable=result["backend"]=="portable"
            if portable and portable_packages():
                raise ValueError("Run setup --portable --venv NEW_DIRECTORY and use its Python. Missing: "+", ".join(portable_packages()))
            exe=None if portable else discover("blender",args.blender)
            if not portable and not exe:
                raise ValueError("Blender was not found. Run doctor.")
            if args.out.is_symlink():
                raise ValueError("Choose a fresh output directory without a symlink.")
            out=args.out.resolve()
            if out.is_relative_to(ROOT):
                raise ValueError("Choose a new output directory outside this plugin.")
            out.mkdir(parents=True,exist_ok=False)
            job=out/"job.json"
            job.write_text(json.dumps(result,indent=2),encoding="utf-8")
            if portable:
                env=dict(os.environ,OMP_NUM_THREADS=str(args.threads),OPENBLAS_NUM_THREADS="1")
                subprocess.run([sys.executable,"-B",str(ROOT/"tools/portable.py"),str(job)],env=env,check=True)
            else:
                subprocess.run([exe,"-b","--factory-startup","--disable-autoexec","-t",str(args.threads),
                                "--python-exit-code","1","--python",str(ROOT/"tools/build.py"),"--",str(job)],check=True)
            result=json.loads((out/"report.json").read_text(encoding="utf-8"))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit(f"Modeling error: {exc}")
