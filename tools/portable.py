"""Blender-free GLB pipeline. Run through modeling.py in a dedicated environment."""

import json
from pathlib import Path
import struct
import sys
import time
import numpy as np
import trimesh
import detail_budget
from portable_mesh import load, simplify, stats, unwrap
from portable_bake import bake
from preflight import inspect_input


def write_glb(path, parts, names):
    """Emit indexed meshes with explicit tangents, embedded PNGs and shared ORM."""
    binary = bytearray()
    views, accessors, nodes, meshes, images = [], [], [], [], []

    def view(data):
        binary.extend(bytes(-len(binary) % 4))
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(data)))
        binary.extend(data)
        return len(views) - 1

    def accessor(array, kind, bounds=False):
        index = kind == "SCALAR"
        a = np.asarray(array, dtype="<u4" if index else "<f4")
        if not np.isfinite(a).all():
            raise ValueError("Non-finite export data")
        rec = dict(
            bufferView=view(a.tobytes()),
            componentType=5125 if index else 5126,
            count=len(a),
            type=kind,
        )
        if bounds:
            rec.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        accessors.append(rec)
        return len(accessors) - 1

    for name, (m, uv, n, t) in zip(names, parts, strict=True):
        nodes.append(dict(name=name, mesh=len(meshes)))
        attributes = dict(
            POSITION=accessor(m.vertices, "VEC3", True),
            NORMAL=accessor(n, "VEC3"),
            TEXCOORD_0=accessor(uv, "VEC2"),
            TANGENT=accessor(t, "VEC4"),
        )
        meshes.append(
            dict(
                name=name,
                primitives=[
                    dict(
                        attributes=attributes,
                        indices=accessor(m.faces.ravel(), "SCALAR"),
                        material=0,
                    )
                ],
            )
        )
    for name in ("BaseColor", "Normal", "ORM"):
        images.append(
            dict(
                name=name,
                mimeType="image/png",
                bufferView=view((path.parent / (name + ".png")).read_bytes()),
            )
        )
    pbr = dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2))
    material = dict(
        name="Baked",
        pbrMetallicRoughness=pbr,
        normalTexture=dict(index=1),
        occlusionTexture=dict(index=2),
    )
    doc = dict(
        asset=dict(version="2.0", generator="3D Modeling Skills"),
        scene=0,
        scenes=[dict(nodes=list(range(len(nodes))))],
        nodes=nodes,
        meshes=meshes,
        materials=[material],
        images=images,
        textures=[dict(source=i) for i in range(3)],
        accessors=accessors,
        bufferViews=views,
        buffers=[dict(byteLength=len(binary))],
    )
    data = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    data += b" " * (-len(data) % 4)
    binary.extend(bytes(-len(binary) % 4))
    with path.open("xb") as f:
        f.write(
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(data) + len(binary), len(data), b"JSON")
        )
        f.write(data)
        f.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        f.write(binary)


def topology(parts):
    """Diagnose a welded copy only. Do not repair or modify the input."""
    issues = {"open_or_nonmanifold": 0, "winding": 0, "collapsed": 0}
    for p in parts:
        m = trimesh.Trimesh(p.vertices, p.faces, process=False)
        m.merge_vertices(digits_vertex=7)
        issues["open_or_nonmanifold"] += int(not m.is_watertight)
        issues["winding"] += int(not m.is_winding_consistent)
        issues["collapsed"] += int((m.area_faces <= 1e-14).sum())
    return issues


def build(job, out):
    task = job["task"]
    paths = job["inputs"]
    report = dict(
        backend="portable", task=task, source=paths, profile=job["profile"], review_required=True
    )
    if task == "inspect":
        report["files"] = []
        for path in paths:
            parts = load(path)
            report["files"].append(dict(file=path, mesh=stats(parts), topology=topology(parts)))
        return report
    high = load(paths[0], task != "print")
    master = report["master"] = stats(high)
    if task == "print":
        if master["degenerate"] or any(topology(high).values()):
            raise ValueError("Check print geometry, winding and shell closure.")
        mesh = trimesh.util.concatenate(high)
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        mesh.apply_scale(1000)
        fn = out / "model-mm.stl"
        with fn.open("xb") as f:
            f.write(mesh.export(file_type="stl"))
        result = trimesh.load_mesh(fn, process=False)
        if (
            len(result.faces) != master["triangles"]
            or not np.allclose(mesh.bounds, result.bounds, atol=0.001)
            or any(topology([result]).values())
        ):
            raise ValueError("STL round trip failed")
        report.update(stl_units="mm", reimport=stats([result]))
        return report
    cfg = job["settings"]
    size = cfg["resolution"]
    scale = float(np.max(np.ptp(master["bounds"], axis=0)))
    paired = task == "bake"
    grouped = None
    if paired:
        from portable_mesh import clean

        sources = load(paths[1])
        low = [clean(m.vertices, m.faces) for m in sources]
        if stats(low)["triangles"] != stats(sources)["triangles"]:
            raise ValueError("Degenerate supplied target")
        if not np.allclose(master["bounds"], stats(low)["bounds"], rtol=0, atol=0.04 * scale):
            raise ValueError("Align the source and target before projection.")
    else:
        grouped = detail_budget.projection_groups(
            [(np.asarray(m.vertices), np.asarray(m.faces)) for m in high],
            [m.metadata["part"] for m in high],
            cfg["triangles"],
            size,
            report,
            job.get("keep_parts", False),
        )
        sources = [high[g[0]] for g in grouped]
        low, report["simplifier"] = simplify(
            sources, cfg["triangles"], job.get("simplifier", "auto"), report
        )
    target = report["target"] = stats(low)
    if target["triangles"] > cfg["triangles"] or target["degenerate"]:
        raise ValueError("Triangle budget or geometry check failed")
    print("Preparing atlas", flush=True)
    mapped, pack = unwrap(low, size, max(2, size // 256))
    print("Baking maps", flush=True)
    report["uv"] = {**pack, **bake(high, mapped, out, size, cfg["samples"], scale, paired, grouped)}
    path = out / "model.glb"
    write_glb(path, mapped, [m.metadata["part"] for m in sources])
    doc = inspect_input(path)
    restored = load(path)
    result = stats(restored)
    if (
        result["triangles"] != target["triangles"]
        or result["parts"] != target["parts"]
        or result["degenerate"]
        or not np.allclose(result["bounds"], target["bounds"], atol=1e-6)
        or any(
            m.visual.uv is None
            or m.visual.material.normalTexture is None
            or m.visual.material.baseColorTexture is None
            or m.visual.material.metallicRoughnessTexture is None
            or m.visual.material.occlusionTexture is None
            for m in restored
        )
    ):
        raise ValueError("GLB round trip failed")
    report.update(
        glb=dict(triangles=result["triangles"], images=len(doc["images"])),
        topology=topology(restored),
        reimport=result,
    )
    return report


if __name__ == "__main__":
    job = Path(sys.argv[-1])
    start = time.monotonic()
    report = build(json.loads(job.read_text(encoding="utf-8")), job.parent)
    report["elapsed_seconds"] = round(time.monotonic() - start, 3)
    with (job.parent / "report.json").open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
