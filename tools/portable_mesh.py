"""Geometry preparation for the optional, Blender-independent CPU worker."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import numpy as np
import trimesh
import xatlas
import detail_budget
from preflight import inspect_input, portable_checks


def validate(path, project=False):
    doc = inspect_input(path, project)
    portable_checks(doc, project)
    if project:
        # Decode explicitly. Some readers silently discard corrupt embedded maps.
        import io, struct
        from PIL import Image

        data = Path(path).read_bytes()
        start = 28 + struct.unpack_from("<I", data, 12)[0]
        if doc.get("images") and data[start - 4 : start] != b"BIN\0":
            raise ValueError("Missing embedded image buffer")
        for image in doc.get("images", []):
            view = doc["bufferViews"][image["bufferView"]]
            offset = start + view.get("byteOffset", 0)
            end = offset + view["byteLength"]
            if view["buffer"] != 0 or not start <= offset < end <= len(data):
                raise ValueError("Invalid image view")
            with Image.open(io.BytesIO(data[offset:end])) as im:
                im.load()
    return doc


def load(path, project=False):
    validate(path, project)
    scene = trimesh.load_scene(path, process=False, merge_primitives=False)
    parts = []
    for node in sorted(scene.graph.nodes_geometry):
        matrix, key = scene.graph[node]
        mesh = scene.geometry[key].copy()
        if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
            raise ValueError(f"{node}: expected a triangle mesh")
        if abs(np.linalg.det(matrix[:3, :3])) < 1e-15:
            raise ValueError("Singular transform")
        mesh.apply_transform(matrix)
        if not np.isfinite(mesh.vertices).all():
            raise ValueError("Non-finite mesh")
        if project and not isinstance(
            getattr(mesh.visual, "material", None), trimesh.visual.material.PBRMaterial
        ):
            raise ValueError(f"{node}: expected PBR material")
        mesh.metadata["part"] = node
        parts.append(mesh)
    if not parts:
        raise ValueError("Empty scene")
    return parts


def stats(parts):
    bounds = np.array([p.bounds for p in parts])
    return dict(
        parts=len(parts),
        triangles=sum(len(p.faces) for p in parts),
        degenerate=sum(int((p.area_faces <= 1e-14).sum()) for p in parts),
        bounds=[bounds[:, 0].min(0).tolist(), bounds[:, 1].max(0).tolist()],
    )


def clean(v, f):
    verts, remap = np.unique(v, axis=0, return_inverse=True)
    mesh = trimesh.Trimesh(verts, remap.reshape(-1)[f], process=False)
    mesh.update_faces(mesh.area_faces > 1e-14)
    mesh.remove_unreferenced_vertices()
    if not len(mesh.faces):
        raise ValueError("Empty or degenerate part. Increase budget or rebuild.")
    return mesh


def simplify(high, budget, engine, report=None):
    import fast_simplification as fs

    src = [clean(p.vertices, p.faces) for p in high]
    sizes = np.array([len(p.faces) for p in src])
    if sizes.sum() <= budget:
        return src, "unchanged"
    floor = np.minimum(sizes, 12)
    if floor.sum() > budget:
        raise ValueError("Triangle budget too small to retain each part")
    npm = Path(
        os.environ.get(
            "MESHOPT_MODULE",
            str(Path(sys.prefix) / "node_modules/meshoptimizer/meshopt_simplifier.js"),
        )
    )
    use_js = engine == "meshoptimizer" or (
        engine == "auto" and npm.is_file() and shutil.which("node")
    )
    if use_js and (not npm.is_file() or not shutil.which("node")):
        raise ValueError(
            "Install Node and run setup --portable --meshoptimizer in a fresh environment"
        )
    info = [detail_budget.profile(np.asarray(p.vertices), np.asarray(p.faces)) for p in src]
    remaining = budget
    minimum = floor.copy()
    for attempt in range(6):
        limits = detail_budget.allocate(info, remaining, minimum)
        sweeps = [detail_budget.rebuild(a, n) for a, n in zip(info, limits)]
        if use_js:
            request = [
                dict(
                    positions=m.vertices.ravel().tolist(),
                    indices=m.faces.ravel().tolist(),
                    limit=int(n),
                )
                for m, n in zip(src, limits)
            ]
            result = subprocess.run(
                [
                    shutil.which("node"),
                    str(Path(__file__).with_name("reduce.mjs")),
                    str(npm.resolve()),
                ],
                input=json.dumps(request),
                text=True,
                stdout=subprocess.PIPE,
                check=True,
            )
            indices = json.loads(result.stdout)
        low = []
        for i, (m, n) in enumerate(zip(src, limits)):
            if sweeps[i] is not None:
                low.append(clean(*sweeps[i]))
                continue
            if n == len(m.faces):
                low.append(m)
                continue
            if use_js:
                v, f = m.vertices, np.asarray(indices[i], dtype=int).reshape(-1, 3)
            else:
                # A slower collapse schedule limits jumps across thin boundaries.
                # Normalize the tolerance to the part rather than scene units.
                span = np.linalg.norm(m.extents) / 0.4
                for aggression in (3, 5, 7):
                    v, f = fs.simplify(
                        np.array((m.vertices - m.bounds[0]) / span),
                        np.array(m.faces, dtype=np.int32),
                        target_count=int(n),
                        agg=aggression,
                    )
                    if len(f) <= n:
                        break
                v = v * span + m.bounds[0]
            reduced = clean(v, f)
            if (
                not use_js
                and m.is_watertight
                and m.is_winding_consistent
                and (
                    not reduced.is_watertight
                    or not reduced.is_winding_consistent
                    or len(f) > n + 2
                    or np.max(abs(m.bounds - reduced.bounds)) > 0.02 * max(m.extents)
                )
            ):
                import point_cloud_utils as pcu

                v, f, _, _ = pcu.decimate_triangle_mesh(
                    np.array(m.vertices), np.array(m.faces, dtype=np.int32), int(n)
                )
                reduced = clean(v, f)
            low.append(reduced)
        # Thin rings may become nonmanifold under aggressive collapse.
        retry = False
        for i, (before, after) in enumerate(zip(src, low)):
            if (
                before.is_watertight
                and before.is_winding_consistent
                and (not after.is_watertight or not after.is_winding_consistent)
            ):
                minimum[i] = min(sizes[i], int(limits[i] * 1.35) + 2)
                retry = True
        total = sum(len(m.faces) for m in low)
        if retry:
            remaining = max(0, remaining - max(0, total - budget))
            continue
        if total <= budget:
            if report is not None:
                report["detail_budget"] = [
                    detail_budget.record(
                        p.metadata["part"], row, n, len(m.faces), sweep is not None
                    )
                    for p, row, n, m, sweep in zip(high, info, limits, low, sweeps)
                ]
                for before, after, entry in zip(src, low, report["detail_budget"]):
                    detail_budget.audit(
                        (np.asarray(before.vertices), np.asarray(before.faces)),
                        (np.asarray(after.vertices), np.asarray(after.faces)),
                        entry,
                    )
            return low, ("meshoptimizer" if use_js else "fast-simplification")
        remaining = max(0, remaining - (total - budget) - 2)
    raise ValueError("Cannot preserve all parts under this budget")


def unwrap(parts, size, padding):
    atlas = xatlas.Atlas()
    # Normalize units for the chart builder's fixed geometric epsilon.
    scale = 100 / max(np.ptp(np.vstack([m.bounds for m in parts]), axis=0))
    for mesh in parts:
        atlas.add_mesh(
            np.asarray((mesh.vertices - mesh.bounds[0]) * scale, np.float32),
            np.asarray(mesh.faces, np.uint32),
        )
    pack = xatlas.PackOptions()
    pack.resolution = size
    pack.padding = padding
    pack.bilinear = True
    chart = xatlas.ChartOptions()
    chart.fix_winding = True
    atlas.generate(chart, pack)
    if atlas.atlas_count != 1:
        raise ValueError("Multiple atlases required. Increase resolution.")
    targets = []
    for i, mesh in enumerate(parts):
        mapping, indices, uv = atlas[i]
        uv = uv.astype(float)
        if (
            len(indices) != len(mesh.faces)
            or not np.isfinite(uv).all()
            or uv.min() < 0
            or uv.max() > 1
        ):
            raise ValueError("Invalid atlas")
        dst = trimesh.Trimesh(mesh.vertices[mapping], indices, process=False)
        # Smooth inside charts only. Retain the same basis for baking and export.
        normal = dst.vertex_normals.copy()
        p = dst.triangles
        st = uv[indices]
        a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
        x, y = st[:, 1] - st[:, 0], st[:, 2] - st[:, 0]
        det = x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]
        if (abs(det) < 1e-12).any():
            raise ValueError("Zero-area UV triangle")
        tan = (a * y[:, 1, None] - b * x[:, 1, None]) / det[:, None]
        bit = (b * x[:, 0, None] - a * y[:, 0, None]) / det[:, None]
        t = np.zeros_like(normal)
        h = np.zeros_like(normal)
        for corners in indices.T:
            np.add.at(t, corners, unit(tan))
            np.add.at(h, corners, unit(bit))
        t = unit(t - normal * dot(normal, t)[:, None])
        # Normal textures are +Y (up), opposite the increasing glTF image row.
        sign = np.where(dot(np.cross(normal, t), h) < 0, 1.0, -1.0)
        if (np.linalg.norm(t, axis=1) < 0.9).any() or (np.linalg.norm(normal, axis=1) < 0.9).any():
            raise ValueError("Invalid tangent frame")
        targets.append((dst, uv, normal, np.column_stack([t, sign])))
    return targets, dict(
        atlas_width=atlas.width, atlas_height=atlas.height, charts=atlas.chart_count
    )


def dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-20)
