"""Integration checks from a fresh workspace, including runs with no Blender on PATH."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
from PIL import Image
import trimesh
from portable_mesh import load
from portable import topology

ROOT = Path(__file__).resolve().parents[1]


def fixture(path, subdivisions=2):
    mesh = trimesh.creation.icosphere(subdivisions=subdivisions, radius=0.05)
    color = trimesh.visual.material.PBRMaterial(
        baseColorFactor=[0.6, 0.2, 0.05, 1.0], metallicFactor=0.7, roughnessFactor=0.35
    )
    mesh.visual = trimesh.visual.TextureVisuals(material=color)
    path.write_bytes(mesh.export(file_type="glb"))


def run(folder):
    subprocess.run([sys.executable, "-B", str(ROOT / "tools/test_detail_budget.py")], check=True)
    env = dict(os.environ, PATH=str(Path(sys.executable).parent), PYTHONDONTWRITEBYTECODE="1")
    if "--meshoptimizer" in sys.argv:
        env["PATH"] = os.environ["PATH"]
    env.pop("BLENDER_BIN", None)
    env.pop("MESHOPT_MODULE", None)
    high, low = folder / "master.glb", folder / "low.glb"
    fixture(high)
    fixture(low, 1)
    original = high.read_bytes()

    def call(*args, fail=False):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/modeling.py"), *map(str, args)],
            cwd=folder,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if bool(result.returncode) != fail:
            raise RuntimeError(result.stdout.decode(errors="replace")[-2000:])
        return result.stdout

    doctor = json.loads(call("doctor", "--backend", "portable"))
    assert doctor["tools"]["blender_probe"] == "skipped"
    # At 120 triangles the indexed simplifier can exceed the 4% projection limit.
    budget = 256 if "--meshoptimizer" in sys.argv else 120
    for task, options in [
        ("print", ["--task", "print"]),
        ("inspect", ["--task", "inspect"]),
        ("optimize", ["--triangles", budget]),
        ("bake", [low, "--task", "bake"]),
    ]:
        path = folder / task
        if task == "optimize":
            options.extend(
                ["--simplifier", "meshoptimizer" if "--meshoptimizer" in sys.argv else "fast"]
            )
        if task != "print":
            options.extend(["--resolution", 256])
        call("build", high, *options, "--backend", "portable", "--out", path)
        report = json.loads((path / "report.json").read_text())
        assert report["backend"] == "portable" and report["task"] == task
        if task == "optimize":
            assert report["simplifier"] == (
                "meshoptimizer" if "--meshoptimizer" in sys.argv else "fast-simplification"
            )
        if task in ("optimize", "bake"):
            assert report["glb"]["triangles"] <= budget and not report["uv"]["conflict_pixels"]
            assert report["glb"]["images"] == 3 and report["uv"]["occupied_pixels"] > 1000
            assert not any(topology(load(path / "model.glb")).values())
            color = np.median(np.asarray(Image.open(path / "BaseColor.png")), axis=(0, 1))
            orm = np.median(np.asarray(Image.open(path / "ORM.png")), axis=(0, 1))
            assert np.allclose(color, [203, 124, 63], atol=3), color
            assert np.allclose(orm[1:], [89, 179], atol=2), orm
        if task == "print":
            assert (path / "model-mm.stl").is_file() and report["stl_units"] == "mm"
        print("PASS portable", task, flush=True)
    if "--meshoptimizer" in sys.argv:
        call(
            "build",
            high,
            "--backend",
            "portable",
            "--triangles",
            32,
            "--resolution",
            256,
            "--simplifier",
            "meshoptimizer",
            "--out",
            folder / "too-coarse",
            fail=True,
        )
        assert not (folder / "too-coarse/report.json").exists()
    call("build", high, "--backend", "portable", "--out", folder / "bake", fail=True)
    call(
        "build",
        high,
        "--backend",
        "portable",
        "--triangles",
        10,
        "--task",
        "bake",
        low,
        "--out",
        folder / "bad",
        fail=True,
    )
    assert not (folder / "bad/report.json").exists() and original == high.read_bytes()
    shifted = trimesh.load_mesh(low, process=False)
    shifted.apply_translation([1, 0, 0])
    offset = folder / "offset.glb"
    offset.write_bytes(shifted.export(file_type="glb"))
    call(
        "build",
        high,
        offset,
        "--backend",
        "portable",
        "--task",
        "bake",
        "--out",
        folder / "misaligned",
        fail=True,
    )
    assert not (folder / "misaligned/report.json").exists()
    print("PASS refusal and input preservation")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="3D portable ") as folder:
        run(Path(folder))
