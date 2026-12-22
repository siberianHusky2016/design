"""Print-aware edge rounds and the outlines shared by both toy cams."""

from math import cos, pi, sin, sqrt

import manifold3d as md
import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

THUMB_Y = -135.2
INNER = 15.5, 20.0
OUTER = 22.9, 27.8
GRIP_Y = 5.4


def rounded(x0, y0, x1, y1, r):
    return box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=10)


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


def legend(word, step, width, height, stroke, curved=True):
    # Arc-length placement along the middle of the elliptical lower rim.
    rx, ry = (x + y for x, y in zip(INNER, OUTER))
    rx /= 2
    ry /= 2
    arc = np.linspace(-pi / 2, pi / 2, 801)
    length = np.r_[0, np.cumsum(np.hypot(np.diff(rx * np.sin(arc)), np.diff(ry * np.cos(arc))))]
    length -= length[len(length) // 2]
    paths = []
    for i, ch in enumerate(word):
        mid = (i - (len(word) - 1) / 2) * step
        t = np.interp(mid, length, arc)
        if curved:
            center = np.array([rx * sin(t), THUMB_Y - ry * cos(t)])
            across = np.array([rx * cos(t), ry * sin(t)])
            across /= np.linalg.norm(across)
        else:
            center = np.array([mid, -111.45])
            across = np.array([1.0, 0.0])
        up = np.array([-across[1], across[0]])
        for run in GLYPHS[ch]:
            pts = [
                center + (int(x) / 9 - 0.5) * width * across + (int(y) / 9 - 0.5) * height * up
                for x, y in zip(run[::2], run[1::2])
            ]
            paths.append(LineString(pts).buffer(stroke / 2, quad_segs=5))
    return unary_union(paths)
