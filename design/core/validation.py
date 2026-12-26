"""Rigid assembly, motion and wire checks for tabletop models. Dimensions in mm."""

from itertools import combinations
from math import pi

import manifold3d as md
import numpy as np


def assembled(parts, matrices):
    return [
        p.solid.transform(matrix[:3]) for p, matrix in zip(parts, matrices, strict=True)
    ]


def interference(parts, solids, t):
    # Ignore touching faces and skip pairs that share a rigid motion already
    # checked at the open stop. All possibly overlapping boxes get a solid test.
    boxes = [np.array(p.bounding_box()).reshape(2, 3) for p in solids]
    for i, j in combinations(range(len(parts)), 2):
        a, b = parts[i], parts[j]
        if t and a.group == b.group:
            continue
        lo, hi = boxes[i]
        low, high = boxes[j]
        if np.any(np.minimum(hi, high) - np.maximum(lo, low) < 1e-6):
            continue
        overlap = solids[i] ^ solids[j]
        assert overlap.status() == md.Error.NoError
        assert overlap.volume() < 1e-6, (a.name, b.name, t, overlap.volume())


def sweep_wire(path, diameter):
    """Parallel-transported circular sections, with radial allowance for facets."""
    n = 12
    points = np.asarray(path)
    segments = np.diff(points, axis=0)
    segments /= np.linalg.norm(segments, axis=1)[:, None]
    tangent = np.vstack([segments[0], segments[:-1] + segments[1:], segments[-1]])
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    # Rodrigues transport along a non-planar wire.
    from scipy.spatial.transform import Rotation

    cross = np.cross(tangent[:-1], tangent[1:])
    quat = np.column_stack([cross, 1 + (tangent[:-1] * tangent[1:]).sum(axis=1)])
    steps = Rotation.from_quat(quat).as_matrix()
    ex = np.empty_like(tangent)
    ex[0] = (0, 0, 1)
    for i, mat in enumerate(steps):
        ex[i + 1] = mat @ ex[i]
    ey = np.cross(tangent, ex)
    alpha = 2 * pi * np.arange(n) / n
    radius = diameter / 2 / np.cos(pi / n)
    coords = points[:, None, :] + radius * (
        ex[:, None, :] * np.cos(alpha)[None, :, None]
        + ey[:, None, :] * np.sin(alpha)[None, :, None]
    )
    base = (len(path) - 1) * n
    i = np.arange(base)
    j = np.where((i + 1) % n == 0, i + 1 - n, i + 1)
    k = np.arange(1, n - 1)
    faces = np.vstack(
        [
            np.column_stack([i, j, j + n]),
            np.column_stack([i, j + n, i + n]),
            np.column_stack([0 * k, k + 1, k]),
            base + np.column_stack([0 * k, k, k + 1]),
        ]
    )
    result = md.Manifold(
        md.Mesh(coords.reshape(-1, 3).astype(np.float32), faces.astype(np.uint32))
    )
    assert result.status() == md.Error.NoError and result.volume() > 0
    return result


def overlaps_box(wire, solid):
    lo, hi = np.array(wire.bounding_box()).reshape(2, 3)
    a0, b0 = np.array(solid.bounding_box()).reshape(2, 3)
    return np.all((hi >= a0) & (lo <= b0))
