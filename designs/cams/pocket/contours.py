"""Print-aware edge rounds and the outlines shared by both toy cams."""

from math import cos, pi, sin, sqrt

import manifold3d as md
import numpy as np
from shapely import affinity as af
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

THUMB_Y = -135.2
INNER = 15.5, 20.0
OUTER = 22.9, 27.8
GRIP_X = 30.7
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


def opening():
    return af.scale(Point(0, THUMB_Y).buffer(1, quad_segs=48), *INNER, origin=(0, THUMB_Y))


def stem_outline(split):
    """Blend the spine tangentially into the thumb loop, with no label tab."""
    w = 9.8 if split else 7.2
    right = [(8 * sin(t), 8 * cos(t)) for t in np.linspace(0, pi / 2, 32)]
    right.extend(bezier(right[-1], (8, -12), (w, -23), (w, -39)))
    right.append((w, -100))
    t0 = 0.81
    rx, ry = OUTER
    xy = (rx * sin(t0), THUMB_Y + ry * cos(t0))
    tangent = (xy[0] - 0.26 * rx * cos(t0), xy[1] + 0.26 * ry * sin(t0))
    right.extend(bezier(right[-1], (w, -108.2), tangent, xy))
    right.extend((rx * sin(t), THUMB_Y + ry * cos(t)) for t in np.linspace(t0, pi, 91)[1:])
    return symmetric(right) - opening()


def thumb_core():
    return stem_outline(False) & box(-24, -165, 24, -108.6)


def trigger_outline():
    """Rising ends catch the fingers. The low point keeps the original stroke."""
    p = [(0, 6.6)]
    p.extend(bezier(p[-1], (6, 6.6), (10, 6.2), (14.5, 6.2)))
    p.extend(bezier(p[-1], (20, 6.2), (24.8, GRIP_Y), (GRIP_X - 0.8, GRIP_Y)))
    p.append((GRIP_X + 0.8, GRIP_Y))
    p.extend(bezier(p[-1], (35.4, GRIP_Y), (38.4, 8.4), (41.8, 8.4)))
    p.extend(bezier(p[-1], (46.9, 8.4), (46.5, 1.1), (43, -1.3)))
    p.extend(bezier(p[-1], (38, -4.8), (25, -3.4), (15, -6.2)))
    p.extend(bezier(p[-1], (8.6, -8), (6.3, -11.6), (6.3, -15.6)))
    p.extend(bezier(p[-1], (6.3, -19.3), (3.6, -21.6), (0, -21.6)))
    return symmetric(p)


def finger_pad():
    edge = trigger_outline() & box(20.2, -9, 47, 10)
    # Round off only the inboard seam. The rest follows the finger saddle.
    return edge.buffer(-2.45, quad_segs=16).buffer(2.45, quad_segs=16)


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


def lettering(split=True, rear=False):
    word = "TOYTEM" if split else "MILDCOUNTRY" if rear else "NEEDLE"
    letters = (
        legend(word, 4.92, 2.72, 3.35, 0.86)
        if len(word) == 6
        else legend(word, 3.85, 2.08, 3.25, 0.75)
    )
    return unary_union([legend("DEMO", 4.15, 2.45, 3.1, 0.83, False), letters])


def trim():
    # A short and a long curved paint well at each side of the thumb.
    return unary_union(
        [
            LineString(
                [(side * 19.2 * sin(t), THUMB_Y - 23.9 * cos(t)) for t in np.linspace(a, b, 42)]
            ).buffer(0.81)
            for side in (-1, 1)
            for a, b in ((1.31, 1.48), (1.60, 2.34))
        ]
    )
