"""Regression fixtures built from math, without project-specific assets."""

import unittest
import numpy as np
from detail_budget import allocate, audit, connect, profile, rebuild, projection_groups


def bend():
    angles = np.linspace(0, np.pi * 0.7, 51)
    theta = np.arange(20)[:, None] * np.pi / 10
    rings = []
    for a in angles:
        u = np.array([np.cos(a), np.sin(a), 0])
        rings.append((9 + np.cos(theta)) * u + np.sin(theta) * [0, 0, -1])
    return connect(rings, 20)


def collar():
    t = np.arange(48) * np.pi / 24
    return connect(
        [
            np.stack([r * np.cos(t), r * np.sin(t), np.full_like(t, h)], axis=1)
            for h, r in [(0, 2), (0.2, 2.1), (1, 2.1), (1.2, 2)]
        ],
        48,
    )


class DetailTests(unittest.TestCase):
    def assert_closed(self, result, limit):
        v, f = result
        self.assertLessEqual(len(f), limit)
        edges = f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
        self.assertEqual(len(edges), len(set(map(tuple, edges))))
        self.assertEqual(set(map(tuple, edges)), set(map(tuple, edges[:, ::-1])))
        a, b, c = v[f].transpose(1, 0, 2)
        self.assertTrue(np.all(np.linalg.norm(np.cross(b - a, c - a), axis=1) > 0))

    def test_bent_tube_shuffled_and_transformed(self):
        v, f = bend()
        perm = np.random.default_rng(42).permutation(len(v))
        v = v[perm][:, [2, 0, 1]] * 0.001 + [1, 2, 3]
        f = np.argsort(perm)[f[::-1]]
        a = profile(v, f)
        self.assertIsNotNone(a["rows"])
        low = rebuild(a, 380)
        self.assert_closed(low, 380)
        entry = {}
        audit((v, f), low, entry)
        self.assertGreater(min(entry["silhouette_iou"].values()), 0.94)
        self.assertFalse(entry["review"])
        self.assertIsNone(rebuild(a, 40))

    def test_revolved_solid(self):
        v, f = collar()
        a = profile(v, f)
        self.assertIsNotNone(a["radial"])
        low = rebuild(a, 220)
        self.assert_closed(low, 220)
        np.testing.assert_allclose(np.ptp(low[0], axis=0)[2], 1.2)
        self.assertIsNone(rebuild(a, len(f)))

    def test_irregular_inverted_and_open_meshes_use_fallback(self):
        for v, f in (bend(), collar()):
            self.assertIsNone(rebuild(profile(v, f[:-1]), 200))
            self.assertIsNone(rebuild(profile(v, f[:, ::-1]), 200))
            self.assertIsNone(rebuild(profile(v * [0.6, 1, 1], f), 200))
            v[0] += 0.2
            self.assertIsNone(rebuild(profile(v, f), 200))

    def test_repeated_small_parts_and_budget(self):
        v, f = collar()
        info = [profile(*bend())] + [profile(v * 0.01, f)] * 40
        limits = allocate(info, 1200)
        self.assertGreater(limits[0], 500)
        self.assertTrue(np.all(limits >= 12))
        self.assertLessEqual(limits.sum(), 1200)
        with self.assertRaises(ValueError):
            allocate(info, 480)
        full = allocate(info, 999999)
        np.testing.assert_array_equal(full, [a["count"] for a in info])

    def test_transfer_requires_repeated_supported_shallow_solids(self):
        v, f = collar()
        t = np.arange(16)[:, None] * 2 * np.pi / 16
        rim = np.hstack([0.03 * np.cos(t), 0.03 * np.sin(t), np.zeros_like(t)])
        x, y = connect([rim + [0, 0, 1.199], rim + [0, 0, 1.206]], 16)
        parts = [(v, f)] + [(x + [dx, 0, 0], y) for dx in [-1, -0.5, 0.5, 1]]
        parts.extend([(x + [0, 0, 0.1], y), (x + [2.1, 0, 0], y), (x, y[:-1])])
        names = list("abcdefgh")
        report = {}
        groups = projection_groups(parts, names, 500, 1024, report)
        self.assertEqual(groups, [[0, 1, 2, 3, 4], [5], [6], [7]])
        self.assertEqual(report["baked_relief"], [dict(host="a", members=list("bcde"))])
        for budget, res, keep in [(500, 1024, True), (500, 128, False), (10000, 1024, False)]:
            self.assertEqual(
                len(projection_groups(parts, names, budget, res, {}, keep)), len(parts)
            )

    def test_mask_flags_displacement(self):
        v, f = bend()
        data = {}
        audit((v, f), (v + [2, 0, 0], f), data)
        self.assertTrue(data["review"])
        audit((v, f), (v, f), data)
        self.assertEqual(min(data["silhouette_iou"].values()), 1)


if __name__ == "__main__":
    unittest.main()
