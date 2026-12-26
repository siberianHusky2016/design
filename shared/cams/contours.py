"""Print-aware edge rounds and the outlines shared by both toy cams."""

from math import cos, pi, sin, sqrt

import manifold3d as md
import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union


def rounded_plate(shape, height, top, foot=0):
    """Loft a quarter round at the top and a self-supporting round at the bed.

    Positive inset is into the material, even on an inner ring. At the bed,
    replace the first 45 degrees of the arc with its tangent. Keep mating
    faces flush by setting the radius on that face to zero. Drill all
    dimension-critical bores after forming the edge.
    """
    assert top + foot < height
    shape = orient(shape.simplify(0.008, preserve_topology=True))
    rings = []
    faces = []
    n = 0
    for path in (shape.exterior, *shape.interiors):
        p = np.asarray(path.coords)[:-1]
        edge = np.roll(p, -1, axis=0) - p
        normal = np.column_stack([-edge[:, 1], edge[:, 0]]) / np.linalg.norm(edge, axis=1)[:, None]
        previous = np.roll(normal, 1, axis=0)
        # Intersection of the two adjacent parallel offsets.
        bisector = (normal + previous) / (1 + (normal * previous).sum(axis=1)[:, None])
        rings.append((p, bisector))
        n += len(p)

    levels = [(0.0, foot * (2 - sqrt(2)))]
    if foot:
        levels.extend((foot * (1 - sin(a)), foot * (1 - cos(a))) for a in np.linspace(pi / 4, 0, 5))
    levels.append((height - top, 0.0))
    if top:
        levels.extend(
            (height - top + top * sin(a), top * (1 - cos(a))) for a in np.linspace(0, pi / 2, 9)[1:]
        )
    verts = []
    for layer, (z, offset) in enumerate(levels):
        loops = [p + direction * offset for p, direction in rings]
        cross = Polygon(loops[0], loops[1:])
        if not cross.is_valid:
            from shapely import is_valid_reason

            raise ValueError(
                f"Invalid edge offset {offset:.4f} at Z {z:.4f}: {is_valid_reason(cross)}"
            )
        verts.append(np.column_stack([np.vstack(loops), np.full(n, z)]))
        if layer in (0, len(levels) - 1):
            ends = md.triangulate(loops, allow_convex=False)
            faces.append(ends[:, ::-1] if not layer else ends + layer * n)
        if layer:
            j = (layer - 1) * n
            for loop in loops:
                a = np.arange(j, j + len(loop))
                b = np.roll(a, -1)
                faces.extend((np.column_stack([a, b, b + n]), np.column_stack([a, b + n, a + n])))
                j += len(loop)
    mesh = md.Mesh(np.vstack(verts).astype("f4"), np.vstack(faces).astype("u4"))
    plate = md.Manifold(mesh)
    assert plate.status() == md.Error.NoError and plate.num_tri() > 0
    return plate


def bezier(p0, p1, p2, p3):
    t = np.linspace(0.0, 1.0, 25)[1:, None]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * p3


def symmetric(right):
    pts = list(map(tuple, right))
    return Polygon(pts + [(-x, y) for x, y in pts[-2:0:-1]])


# Stroke lettering keeps the same minimum tool width on any host.
GLYPHS = {
    "A": ["005900", "2464"],
    "C": ["992907022090"],
    "D": ["00096997926000"],
    "E": ["99090090", "0484"],
    "I": ["1999", "5950", "1090"],
    "L": ["090090"],
    "M": ["0009549990"],
    "N": ["00099099"],
    "O": ["200207297997927020"],
    "R": ["00097997957303", "5390"],
    "T": ["0999", "4940"],
    "U": ["090220709299"],
    "Y": ["095499", "5450"],
}


def legend(text, step, width, height, stroke, *, center_y=0.0, quad_segs=10):
    """Center the stroke letters on the x axis at the supplied height."""
    paths = []
    for i, ch in enumerate(text):
        offset = (i - (len(text) - 1) / 2) * step
        for run in GLYPHS[ch]:
            pts = [
                (offset + (int(x) / 9 - 0.5) * width, center_y + (int(y) / 9 - 0.5) * height)
                for x, y in zip(run[::2], run[1::2])
            ]
            paths.append(LineString(pts).buffer(stroke / 2, quad_segs=quad_segs))
    return unary_union(paths)
