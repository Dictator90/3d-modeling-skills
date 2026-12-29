"""Sample a static source at atlas texel centers. All coordinates use glTF UVs."""

import math
import numpy as np
from PIL import Image
import point_cloud_utils as pcu
from scipy.ndimage import distance_transform_edt
from portable_mesh import dot, unit


def raster(target, size, owner, part):
    mesh, uv, _, _ = target
    records = []
    for i, face in enumerate(mesh.faces):
        tri = uv[face] * size
        p = tri[0]
        u, v = tri[1:] - p
        x0, y0 = np.floor(tri.min(0)).astype(int)
        x1, y1 = np.ceil(tri.max(0)).astype(int)
        det = u[0] * v[1] - u[1] * v[0]
        x = np.arange(x0, x1)[None, :] + 0.5 - p[0]
        y = np.arange(y0, y1)[:, None] + 0.5 - p[1]
        a = (x * v[1] - y * v[0]) / det
        b = (y * u[0] - x * u[1]) / det
        c = 1 - a - b
        interior = (a > 1e-7) & (b > 1e-7) & (c > 1e-7)
        tile = owner[y0:y1, x0:x1]
        if (interior & (tile >= 0)).any():
            raise ValueError(f"Overlapping UVs on part {part}")
        mask = (a >= -1e-10) & (b >= -1e-10) & (c >= -1e-10) & (tile < 0)
        if not mask.any():
            continue
        tile[mask] = part
        yy, xx = np.nonzero(mask)
        records.append(
            (yy + y0, xx + x0, np.full(len(yy), i), np.stack([c[mask], a[mask], b[mask]], axis=1))
        )
    if not records:
        raise ValueError(f"No texels for part {part}. Increase resolution.")
    return [np.concatenate(t) for t in zip(*records)]


def linear(rgb):
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def sample(image, uv, srgb):
    pix = np.asarray(image.convert("RGB"))
    h, w = pix.shape[:2]
    # Trimesh exposes source v from the bottom. PNG rows start at the top.
    st = uv * np.array([w, -h]) - 0.5
    i, j = np.floor(st).astype(int).T
    a, b = (st - np.floor(st)).T
    result = np.zeros((len(i), 3))
    for x, y, weight in [
        (0, 0, (1 - a) * (1 - b)),
        (1, 0, a * (1 - b)),
        (0, 1, (1 - a) * b),
        (1, 1, a * b),
    ]:
        value = pix[(j + y) % h, (i + x) % w] / 255.0
        result += (linear(value) if srgb else value) * weight[:, None]
    return result


def surface(mesh, faces, bc):
    mat = mesh.visual.material
    base = mat.baseColorFactor
    color = (
        np.ones((len(bc), 3))
        if base is None
        else np.tile(np.asarray(base[:3]) / 255.0, (len(bc), 1))
    )
    mr = np.tile(
        [1 if x is None else x for x in (mat.roughnessFactor, mat.metallicFactor)], (len(bc), 1)
    ).astype(float)
    if mat.baseColorTexture is not None or mat.metallicRoughnessTexture is not None:
        coords = np.einsum("ij,ijk->ik", bc, mesh.visual.uv[mesh.faces[faces]])
        if mat.baseColorTexture is not None:
            color *= sample(mat.baseColorTexture, coords, True)
        if mat.metallicRoughnessTexture is not None:
            mr *= sample(mat.metallicRoughnessTexture, coords, False)[:, 1:3]
    return np.where(color <= 0.0031308, 12.92 * color, 1.055 * color ** (1 / 2.4) - 0.055), mr


def occlusion(source, points, normals, distance, samples):
    scene = pcu.RayMeshIntersector(
        np.ascontiguousarray(source.vertices, dtype=float),
        np.ascontiguousarray(source.faces, dtype=np.int32),
    )
    axis = np.zeros_like(normals)
    axis[:, 1] = 1
    axis[abs(normals[:, 1]) > 0.95] = [1, 0, 0]
    x = unit(np.cross(normals, axis))
    y = np.cross(normals, x)
    result = np.zeros(len(points))
    origin = np.ascontiguousarray(points + normals * (distance * 1e-4))
    for i in range(samples):
        r = math.sqrt((i + 0.5) / samples)
        phi = i * 2.39996323
        d = normals * math.sqrt(1 - r * r) + r * (math.cos(phi) * x + math.sin(phi) * y)
        ids, _, t = scene.intersect_rays(origin, np.ascontiguousarray(d), 0.0, distance)
        result += ((ids >= 0) & (t < distance)).reshape(-1)
    return 1 - result / samples


def project(target, high, indices, weights, scale, samples, tree, relief=False):
    mesh, _, n, t = target
    corners = mesh.faces[indices]

    def interpolate(array):
        return np.einsum("ij,ijk->ik", weights, array[corners])

    pts = interpolate(mesh.vertices)
    normal = unit(interpolate(n))
    tan = interpolate(t)
    tangent = unit(tan[:, :3] - normal * dot(normal, tan[:, :3])[:, None])
    bitangent = np.cross(normal, tangent) * np.sign(tan[:, 3:])
    distance, ids, bc = pcu.closest_points_on_mesh(
        np.ascontiguousarray(pts),
        np.ascontiguousarray(high.vertices, dtype=float),
        np.ascontiguousarray(high.faces, dtype=np.int32),
    )
    if relief:
        # A nearest-point lookup alone would see the cap underneath the relief.
        scene = pcu.RayMeshIntersector(
            np.ascontiguousarray(high.vertices, dtype=float),
            np.ascontiguousarray(high.faces, dtype=np.int32),
        )
        hit, bary, depth = scene.intersect_rays(
            np.ascontiguousarray(pts + normal * 0.012 * scale),
            np.ascontiguousarray(-normal),
            0.0,
            0.024 * scale,
        )
        hit, depth = hit.ravel(), depth.ravel()
        use = (hit >= tree[1][1]) & (depth <= 0.024 * scale)
        ids[use], bc[use] = hit[use], bary[use]
        distance[use] = abs(depth[use] - 0.012 * scale)
    if not np.isfinite(bc).all() or np.max(distance) > 0.04 * scale:
        raise ValueError("Surface outside projection range. Check alignment and triangle budget.")
    hits = np.einsum("ij,ijk->ik", bc, high.triangles[ids])
    src = unit(np.einsum("ij,ijk->ik", bc, high.vertex_normals[high.faces[ids]]))
    colors = np.empty((len(ids), 3))
    mr = np.empty((len(ids), 2))
    if tree is None:
        colors, mr = surface(high, ids, bc)
    else:
        sources, starts = tree
        which = np.searchsorted(starts, ids, side="right") - 1
        for i in np.unique(which):
            where = which == i
            colors[where], mr[where] = surface(sources[i], ids[where] - starts[i], bc[where])
    ao = occlusion(high, hits, src, 0.04 * scale, samples)
    ts = unit(np.stack([dot(src, tangent), dot(src, bitangent), dot(src, normal)], axis=1))
    if not np.isfinite(ts).all() or not np.isfinite(colors).all():
        raise ValueError("Invalid projected values")
    return np.column_stack([colors, 0.5 + 0.5 * ts, ao, mr]), float(np.max(distance))


def bake(high, targets, out, size, samples, scale, paired, grouped=None):
    owner = np.full((size, size), -1, dtype=np.int32)
    pixels = np.empty((size, size, 9), dtype=np.uint8)
    farthest = 0.0
    grazing = 0

    def combine(high):
        import trimesh

        starts = np.cumsum([0] + [len(m.faces) for m in high[:-1]])
        tree = (high, starts)
        joined = trimesh.Trimesh(
            np.vstack([m.vertices for m in high]),
            np.vstack(
                [
                    m.faces + offset
                    for m, offset in zip(
                        high, np.cumsum([0] + [len(m.vertices) for m in high[:-1]])
                    )
                ]
            ),
            vertex_normals=np.vstack([m.vertex_normals for m in high]),
            process=False,
        )
        return joined, tree

    if paired:
        source, tree = combine(high)
    for i, target in enumerate(targets):
        relief = False
        if not paired:
            group = grouped[i] if grouped is not None else [i]
            relief = len(group) > 1
            if relief:
                source, tree = combine([high[j] for j in group])
            else:
                source, tree = high[group[0]], None
        yy, xx, faces, weights = raster(target, size, owner, i)
        for start in range(0, len(yy), 131072):
            sl = slice(start, start + 131072)
            values, d = project(
                target, source, faces[sl], weights[sl], scale, samples, tree, relief
            )
            pixels[yy[sl], xx[sl]] = np.rint(255 * np.clip(values, 0, 1)).astype(np.uint8)
            farthest = max(farthest, d)
            grazing += int(np.count_nonzero(np.abs(values[:, 5] * 2 - 1) < 0.2))
    used = owner >= 0
    nearest = distance_transform_edt(~used, return_distances=False, return_indices=True)
    pixels = pixels[tuple(nearest)]
    for i, name in enumerate(("BaseColor", "Normal", "ORM")):
        with (out / (name + ".png")).open("xb") as f:
            Image.fromarray(pixels[:, :, i * 3 : i * 3 + 3]).save(f, format="PNG")
    return dict(
        resolution=size,
        occupied_pixels=int(used.sum()),
        conflict_pixels=0,
        max_projection_distance=farthest,
        grazing_normal_pixels=grazing,
        backfacing_normal_pixels=int(((pixels[:, :, 5] < 125) & used).sum()),
    )
