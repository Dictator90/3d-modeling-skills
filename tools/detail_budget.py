"""Shared, unit-free static mesh analysis. Only NumPy is needed in Blender."""

import numpy as np


def norm(v):
    return np.linalg.norm(v, axis=-1)


def sweep_rows(v, edges, sharp):
    """Recognize closed, constant-radius, triangulated circular sweeps conservatively."""
    if len(sharp) < 16 or len(sharp) % 2:
        return None
    size = len(sharp) // 2
    if size > 256 or len(v) % size or len(v) < 5 * size:
        return None
    counts = np.bincount(sharp.ravel(), minlength=len(v))
    if (counts == 2).sum() != 2 * size:
        return None
    cap = {}
    for i, j in sharp:
        cap.setdefault(i, []).append(j)
        cap.setdefault(j, []).append(i)
    first = [min(cap)]
    for _ in range(size - 1):
        a, b = cap[first[-1]]
        first.append(b if a in first else a)
    if len(set(first)) != size or first[0] not in cap[first[-1]]:
        return None
    adj = [set() for _ in v]
    for i, j in edges:
        adj[i].add(j)
        adj[j].add(i)
    rows = []
    seen = set()
    indices = set(first)
    while indices:
        if len(indices) != size:
            return None
        rows.append(sorted(indices))
        seen.update(indices)
        indices = set().union(*(adj[i] for i in indices)) - seen
    if len(seen) != len(v) or not np.all(counts[rows[-1]] == 2):
        return None
    rings = v[np.array(rows)]
    path = rings.mean(axis=1)
    radial = rings - path[:, None, :]
    radius = norm(radial).mean()
    if radius <= 0 or np.max(abs(norm(radial) / radius - 1)) > 0.002:
        return None
    tangent = np.gradient(path, axis=0)
    if np.min(norm(tangent)) <= radius * 1e-6:
        return None
    tangent /= norm(tangent)[:, None]
    # One-sided differences are less accurate at the two ends of an arc.
    drift = np.max(abs(np.einsum("ijk,ik->ij", radial, tangent)), axis=1)
    if drift[1:-1].max() > radius * 0.02 or drift[[0, -1]].max() > radius * 0.035:
        return None
    # Reject stars and nonuniform polygons inscribed in the same circle.
    u = radial[:, 0] / radius
    angles = np.arctan2(
        np.einsum("ijk,ik->ij", radial, np.cross(tangent, u)), np.einsum("ijk,ik->ij", radial, u)
    )
    delta = np.diff(np.sort(angles), axis=1)
    if np.max(abs(delta - 2 * np.pi / size)) > 0.002:
        return None
    return path, radius, u[0], size


def profile(v, f):
    tri = v[f]
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = norm(normal)
    normal /= np.maximum(area[:, None], 1e-30)
    edges = np.sort(f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    order = np.lexsort(edges.T)
    e = edges[order]
    pairs = np.flatnonzero((e[:-1] == e[1:]).all(axis=1))
    i, j = order[pairs] // 3, order[pairs + 1] // 3
    phi = np.arccos(np.clip(np.einsum("ij,ij->i", normal[i], normal[j]), -1, 1))
    matched = e[pairs]
    length = norm(v[matched[:, 1]] - v[matched[:, 0]])
    span = norm(np.ptp(v, axis=0))
    if not span or not area.sum():
        raise ValueError("Empty or degenerate mesh")
    rows = radial = None
    if (
        len(f) == 2 * len(v) - 4
        and 2 * len(pairs) == len(edges)
        and np.array_equal(pairs, np.arange(0, len(edges), 2))
        and np.einsum("ij,ij->", tri[:, 0] - v[0], normal * area[:, None]) > 0
    ):
        rows = sweep_rows(v, matched, matched[phi > np.pi / 3])
        if rows is None:
            radial = radial_rows(v, matched, normal, area, span)
    return dict(
        count=len(f),
        span=span,
        bend=float(phi @ length / span),
        length=0 if rows is None else float(norm(np.diff(rows[0], axis=0)).sum() / rows[1]),
        broad=float(area.sum() / (2 * span**2)),
        rows=rows,
        radial=radial,
    )


def allocate(info, budget, minimum=None):
    sizes = np.array([a["count"] for a in info])
    limits = np.minimum(sizes, 12) if minimum is None else minimum.copy()
    if limits.sum() > budget:
        raise ValueError("Triangle budget too small to retain each part")
    scale = max(a["span"] for a in info)
    weights = []
    for a in info:
        span = a["span"] / scale
        score = (a["count"] / 500) ** 0.5 * span**0.96
        score *= np.clip((a["bend"] / 10) ** 0.2, 0.8, 1.25)
        if a["radial"] is not None and span > 0.1:
            score *= 1.65 if a["broad"] > 0.85 else 1.15
        elif a["broad"] > 1.0 and span > 0.35:
            score *= 0.6
        if span < 0.04:
            score *= span / 0.04
        if a["length"]:
            score = max(score, (0.63 + a["length"] * 0.14) * span**0.25)
        weights.append(score)
    weights = np.array(weights)
    # Water filling with capacity limits. Closed triangulated shells need pairs.
    while True:
        free = budget - limits.sum()
        active = limits + 2 <= sizes
        if free < 2 or not active.any():
            break
        w = weights * active
        share = w / w.sum() * (free // 2)
        increment = np.minimum((sizes - limits) // 2, share.astype(int))
        if not increment.any():
            increment[np.argsort(-share, kind="stable")[: min(free // 2, active.sum())]] = 1
        limits += 2 * increment
    return limits


def rebuild(a, limit):
    """Resample the actual path and transport a circular frame along it."""
    if limit < a["count"] and a["radial"] is not None:
        return lathe(a["radial"], limit)
    if a["rows"] is None or limit >= a["count"] or limit < 76:
        return None
    path, radius, u, original = a["rows"]
    delta = np.diff(path, axis=0)
    distance = norm(delta)
    if np.min(distance) <= 1e-8 * radius:
        return None
    directions = delta / distance[:, None]
    turns = np.arccos(np.clip((directions[1:] * directions[:-1]).sum(1), -1, 1))
    # A heavily coiled spine needs more longitudinal rings than a straight run.
    sides = min(original, 8 if turns.sum() > 5 or limit < 180 else 12)
    count = min(len(path), (limit + 4) // (2 * sides))
    if count < 5 or turns.sum() > (count - 2) * 0.7:
        return None
    weights = distance / radius + np.r_[0, turns] + np.r_[turns, 0]
    axis = np.r_[0, np.cumsum(weights)]
    t = np.linspace(0, axis[-1], count)
    p = np.column_stack([np.interp(t, axis, col) for col in path.T])
    tangent = np.gradient(p, axis=0)
    tangent[[0, -1]] = directions[[0, -1]]
    if np.min(norm(tangent)) < radius * 1e-7:
        return None
    tangent /= norm(tangent)[:, None]
    if np.min((tangent[1:] * tangent[:-1]).sum(1)) < 0.55:
        return None
    theta = np.arange(sides)[:, None] * (2 * np.pi / sides)
    rings = []
    for center, direction in zip(p, tangent):
        w = np.cross(direction, u)
        w /= norm(w)
        u = np.cross(w, direction)
        rings.append(center + radius * (np.cos(theta) * u + np.sin(theta) * w))
    return connect(rings, sides)


def connect(rings, sides):
    count = len(rings)
    faces = []
    for i in range(count - 1):
        for j in range(sides):
            b = i * sides + j
            c = i * sides + (j + 1) % sides
            faces.extend([(b, c, c + sides), (b, c + sides, b + sides)])
    last = (count - 1) * sides
    for j in range(1, sides - 1):
        faces.extend([(0, j + 1, j), (last, last + j, last + j + 1)])
    return np.vstack(rings), np.asarray(faces)


def record(name, row, limit, after, swept):
    return dict(
        part=name,
        source=int(row["count"]),
        limit=int(limit),
        actual=int(after),
        method=("lathe" if row["radial"] is not None else "circular-sweep")
        if swept
        else "unchanged"
        if after == row["count"]
        else "reduce",
    )


def radial_rows(v, edges, normal, area, span):
    """Recognize coaxial stacks with circular caps and a single radius per level."""
    axis = normal[area.argmax()]
    origin = v.mean(0)
    z = (v - origin) @ axis
    order = np.argsort(z)
    starts = np.flatnonzero(np.diff(z[order]) > span * 2e-5) + 1
    if not len(starts) or starts[0] < 12 or len(v) % starts[0] or len(starts) > 512:
        return None
    size = int(starts[0])
    if not np.all(np.diff(np.r_[0, starts, len(v)]) == size):
        return None
    levels = np.empty(len(v), int)
    levels[order] = np.arange(len(v)) // size
    if np.max(abs(levels[edges[:, 0]] - levels[edges[:, 1]])) > 1:
        return None
    idx = order.reshape(-1, size)
    h = z[idx].mean(1)
    if np.max(np.ptp(z[idx], axis=1)) > span * 4e-5:
        return None
    radial = v[idx] - origin - h[:, None, None] * axis
    r = norm(radial).mean(1)
    if r.min() < span * 1e-4 or np.max(abs(norm(radial) / r[:, None] - 1)) > 0.001:
        return None
    u = radial[0, 0] / r[0]
    w = np.cross(axis, u)
    w /= norm(w)
    u = np.cross(w, axis)
    theta = np.arctan2(radial @ w, radial @ u)
    if np.max(abs(np.diff(np.sort(theta), axis=1) - 2 * np.pi / size)) > 0.001:
        return None
    return origin, axis, u, w, size, np.stack([h, r], axis=1)


def lathe(params, limit):
    origin, axis, u, w, size, profile = params
    # Allocate rings where the meridian bends, then spend the rest on roundness.
    keep = [0, len(profile) - 1]
    if limit < 44:
        return None
    while True:
        sides = min(size, (limit + 4) // (2 * len(keep)))
        worst, index = 0, None
        for a, b in zip(keep, keep[1:]):
            if b == a + 1:
                continue
            d = profile[b] - profile[a]
            x = profile[a + 1 : b] - profile[a]
            distance = norm(x - np.clip(x @ d / (d @ d), 0, 1)[:, None] * d)
            if distance.max() > worst:
                worst, index = distance.max(), a + 1 + int(distance.argmax())
        if (
            index is None
            or sides < 28
            or worst < profile[:, 1].max() * (1 - np.cos(np.pi / sides)) * 2
        ):
            break
        keep.append(index)
        keep.sort()
    theta = np.arange(sides)[:, None] * (2 * np.pi / sides)
    rim = np.cos(theta) * u + np.sin(theta) * w
    rings = [origin + axis * z + radius * rim for z, radius in profile[keep]]
    return connect(rings, sides)


def mask(triangles, size):
    """Fill projected triangles by scanline intervals, unioning overlapping faces."""
    diff = np.zeros((size, size + 1), dtype=np.int32)
    rows = np.arange(size)[None, :] + 0.5
    for start in range(0, len(triangles), 1024):
        tri = triangles[start : start + 1024]
        left = np.full((len(tri), size), size, dtype=float)
        right = np.zeros_like(left)
        for i in range(3):
            a, b = tri[:, i], tri[:, i - 1]
            y0, y1 = a[:, 1, None], b[:, 1, None]
            use = (rows >= y0) != (rows >= y1)
            dx = (b[:, 0, None] - a[:, 0, None]) / np.where(y1 != y0, y1 - y0, 1)
            x = a[:, 0, None] + dx * (rows - y0)
            np.minimum(left, x, out=left, where=use)
            np.maximum(right, x, out=right, where=use)
        a, b = [np.clip(np.ceil(x - 0.5), 0, size).astype(int) for x in (left, right)]
        i, j = np.nonzero(a < b)
        np.add.at(diff, (j, a[i, j]), 1)
        np.add.at(diff, (j, b[i, j]), -1)
    return np.cumsum(diff[:, :size], axis=1) > 0


def audit(before, after, entry, size=64):
    """Measure isolated orthographic masks at a shared scale within each view."""
    v, f = before
    w, g = after
    origin = np.minimum(v.min(0), w.min(0))
    extent = np.maximum(v.max(0), w.max(0)) - origin
    scores = {}
    for axes, key in [([0, 1], "xy"), ([1, 2], "yz"), ([0, 2], "xz")]:
        e = extent[axes]
        scale = (size - 2) / e.max() if e.max() else 0
        if e.min() * scale < 1:
            continue
        center = origin[axes] + 0.5 * e
        x, y = [
            mask(((pts[:, axes] - center) * scale + size * 0.5)[faces], size)
            for pts, faces in ((v, f), (w, g))
        ]
        if (x | y).any():
            scores[key] = round(float((x & y).sum() / (x | y).sum()), 5)
    entry.update(silhouette_iou=scores, review=not scores or min(scores.values()) < 0.90)


def projection_groups(meshes, names, budget, resolution, report, keep=False):
    """Fold repeated shallow round relief into a verified solid cap, never loose parts."""
    groups = {i: [i] for i in range(len(meshes))}
    report["baked_relief"] = []
    if keep or len(meshes) < 5 or sum(len(f) for v, f in meshes) <= budget:
        return list(groups.values())
    spans = np.array([norm(np.ptp(v, axis=0)) for v, f in meshes])
    scale = spans.max()
    candidates = []
    for i, (v, f) in enumerate(meshes):
        if not (4 / resolution <= spans[i] / scale < 0.025 and len(f) >= 12):
            continue
        p = np.unique(v, axis=0)
        c = p.mean(0)
        _, axes = np.linalg.eigh((p - c).T @ (p - c))
        h = np.ptp((p - c) @ axes[:, 0])
        radius = norm((p - c) @ axes[:, 1:]).max()
        if radius <= 0 or h <= 0 or h > 0.28 * radius:
            continue
        # A shallow, round, closed solid only. Holes, sheets and open rims stay geometry.
        tri = (v - c)[f]
        volume = np.einsum("ij,ij->", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])) / 6
        if not 0.82 * np.pi * radius**2 * h <= volume <= 1.01 * np.pi * radius**2 * h:
            continue
        _, ids = np.unique(v, axis=0, return_inverse=True)
        a = ids.reshape(-1)[f]
        edges = a[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
        if len(f) != 2 * len(p) - 4 or not np.array_equal(
            np.unique(edges, axis=0), np.unique(edges[:, ::-1], axis=0)
        ):
            continue
        candidates.append((i, c, axes[:, 0], radius, h))
    if len(candidates) < 4:
        return list(groups.values())
    hits = {}
    for j, (v, f) in enumerate(meshes):
        if spans[j] < 0.08 * scale or len(f) < 24:
            continue
        lo, hi = v.min(0), v.max(0)
        near = [
            item
            for item in candidates
            if np.all(item[1] >= lo - item[4]) and np.all(item[1] <= hi + item[4])
        ]
        if len(near) < 4:
            continue
        p, ids = np.unique(v, axis=0, return_inverse=True)
        faces = ids.reshape(-1)[f]
        tri = p[faces]
        faces = faces[norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])) > 1e-18]
        if not len(faces):
            continue
        radial = profile(p, faces)["radial"]
        if radial is None:
            continue
        center, axis, _, _, sides, levels = radial
        for sign, (z, r) in [(-1, levels[0]), (1, levels[-1])]:
            for i, c, normal, radius, h in near:
                distance = (c - center) @ axis
                offset = norm(c - center - distance * axis)
                if (
                    abs(normal @ axis) > 0.9999
                    and offset + 1.4 * radius < r * np.cos(np.pi / sides)
                    and 0 <= sign * (distance - z) <= 0.51 * h
                ):
                    hits.setdefault(i, []).append((j, sign, radius, h))
    families = {}
    for i, matches in hits.items():
        if len(matches) == 1:
            j, sign, r, h = matches[0]
            key = (
                j,
                sign,
                len(meshes[i][1]),
                round(float(r / scale), 5),
                round(float(h / scale), 5),
            )
            families.setdefault(key, []).append(i)
    for (j, *_), members in families.items():
        if len(members) < 4:
            continue
        groups[j].extend(members)
        for i in members:
            del groups[i]
        report["baked_relief"].append(dict(host=names[j], members=[names[i] for i in members]))
    return list(groups.values())
