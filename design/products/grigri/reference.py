"""Static comparison study of the blue 2019 GRIGRI, in the desk model's frame.

The visible surfaces are reconstructed from Petzl's D014BA02 photographs and
technical notice, and the Vertical Museum's specimen 2743. The latter gives the
60 x 103 x 44 mm envelope, sheet stock, lip diameter and eye dimensions. Surface
heights, hidden contours and the registration of the photos are estimates.
These display meshes omit working internals. No print project consumes them.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
import shapely
import trimesh as tm
from scipy.interpolate import PchipInterpolator
from scipy.spatial import Delaunay
from shapely import LineString, Polygon, box
from shapely.affinity import rotate, scale, translate

from design.core.geometry import circle, mesh, prism
from design.products.toytem.parts.geometry import smooth
from shared.cams.contours import rounded_plate

from . import markings
from .model import C, E, H, P, fit, outline

BLUE = "#049acd"
BLUE_INK = "#085581"
GRAPHITE = "#292b30"
BLACK = "#151619"
SILVER = "#c3c4c7"
STEEL = "#d6d8dc"
T = 2.4


def _part(label, shape, color, material):
    geometry = shape if isinstance(shape, tm.Trimesh) else mesh(shape)
    return {
        "name": label,
        "mesh": geometry,
        "material": material,
        "color": color,
        "group": "reference",
        "explode": [0, 0, 0],
        "inside": False,
    }


def _ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _round(plan, low, high, upper, lower):
    return rounded_plate(plan, high - low, upper, lower).translate((0, 0, low))


def _turned(pos, profile):
    """Surface of revolution, including the narrow highlight at a spun edge."""
    return md.Manifold.revolve(md.CrossSection([np.array(profile)]), 96).translate(
        (*pos, 0)
    )


def _head(pos, z, r, h, reverse=False):
    profile = [
        (0, -0.3),
        (0.82, -0.3),
        (0.94, -0.08),
        (0.98, 0.10),
        (1.0, 0.20),
        (1.0, 0.43),
        (0.992, 0.55),
        (0.976, 0.66),
        (0.94, 0.785),
        (0.89, 0.87),
        (0.86, 0.87),
        (0.84, 0.84),
        (0.81, 0.88),
        (0.76, 0.92),
        (0.63, 0.96),
        (0.35, 0.99),
        (0, 1.0),
    ]
    cap = _turned((0, 0), [(a * r, b * h) for a, b in profile])
    if reverse:
        cap = cap.rotate((180, 0, 0))
    return cap.translate((*pos, z))


def _sheet(shape, z_at, thickness=T, edge=0.22, spacing=0.82):
    """Sample both faces of a pressed sheet with small radii on its cut edges.

    The point field resolves the drawn collar and the two changes of curvature
    in the bridge. The same boundary paths close the top and underside.
    """
    planar = shapely.orient_polygons(shape.buffer(-edge, quad_segs=6).simplify(0.008))
    loops = [
        np.asarray(path.segmentize(0.62).coords)[:-1]
        for path in (planar.exterior, *planar.interiors)
    ]
    border = np.vstack(loops)
    u, v, w, h = planar.bounds
    y, x = np.mgrid[v:h:spacing, u:w:spacing]
    x[::2] += 0.5 * spacing
    inside = shapely.contains_xy(planar.buffer(-0.32), x, y)
    xy = np.vstack([border, np.c_[x[inside], y[inside]]])
    triangles = Delaunay(xy).simplices
    tri = xy[triangles]
    triangles = triangles[np.abs(np.linalg.det(tri[:, 1:] - tri[:, :1])) > 1e-8]
    middle = xy[triangles].mean(1)
    top = triangles[shapely.contains_xy(planar, *middle.T)]
    n = len(xy)
    es = np.vstack([top[:, (0, 1)], top[:, (1, 2)], top[:, (2, 0)]])
    flat = np.sort(es, axis=1)
    unique, counts = np.unique(
        flat[:, 0] * n + flat[:, 1], return_index=False, return_counts=True
    )
    rim = es[np.isin(flat[:, 0] * n + flat[:, 1], unique[counts == 1])]
    index, rev = np.unique(rim.ravel(), return_inverse=True)
    start, end = rev.reshape(-1, 2).T
    ring = xy[index]
    d = ring[end] - ring[start]
    normal = np.column_stack((d[:, 1], -d[:, 0])) / np.linalg.norm(d, axis=1)[:, None]
    outer = np.zeros_like(ring)
    np.add.at(outer, start, normal)
    np.add.at(outer, end, normal)
    outer /= np.maximum(np.linalg.norm(outer, axis=1)[:, None], 1.0e-8)

    def points(p, z):
        return np.c_[p, z_at(*p.T) + z]

    vertices = [points(xy, 0), points(xy, -thickness)]
    faces = [top, top[:, ::-1] + n]
    cur = index
    # Traverse the top radius, the straight edge and the lower radius.
    for a in np.linspace(0.0, np.pi, 10)[1:]:
        base = -edge if a < np.pi / 2 else edge - thickness
        if a == np.pi:
            nxt = index + n
        else:
            nxt = np.arange(len(index)) + sum(len(v) for v in vertices)
            vertices.append(
                points(ring + edge * np.sin(a) * outer, base + edge * np.cos(a))
            )
        faces += [
            np.c_[cur[start], nxt[start], nxt[end]],
            np.c_[cur[start], nxt[end], cur[end]],
        ]
        cur = nxt
    result = tm.Trimesh(np.vstack(vertices), np.vstack(faces), process=False)
    assert result.is_watertight and result.is_winding_consistent
    return result


# The two panels draw toward each other at the carabiner end. The raised
# front collar follows the rounded triangular eye, not a circular cylinder.
EYE = fit(
    outline(
        [
            (-9.0, -0.1),
            (-7.5, 4.1),
            (-3.0, 7.1),
            (2.5, 8.1),
            (7.2, 6.8),
            (9.0, 3.1),
            (8.2, -2),
            (5.0, -6.3),
            (0.6, -8.1),
            (-4.3, -6.9),
        ],
        128,
    ),
    E[0] - 8.85,
    E[1] - 7.65,
    17.7,
    15.3,
)
KIDNEY = outline(
    [
        (14.65, 45.3),
        (15.1, 52.6),
        (16.3, 55.2),
        (18.6, 55.3),
        (19.65, 53.8),
        (20.7, 50.2),
        (22.55, 47.9),
        (24.65, 46.15),
        (25.2, 43.55),
        (24.5, 38.8),
        (23.35, 36.5),
        (20.3, 36.1),
        (16.7, 37.05),
        (15.3, 39.2),
    ],
    128,
)


# The left edge of the raised bridge is free on both sides of the axle slot.
def _cut(y):
    return 37.0 - 0.094 * (y - 56.0) - 0.0048 * (y - 56.0) ** 2


def _bridge(x, y):
    k = y - 0.39 * (x - 37.0)
    return 5.55 * _ease((k - 40.1) / 8.3) * _ease((72.1 - k) / 8.5)


def _tail(x, y):
    return _ease((31.0 - y + 0.115 * (x - 42.8)) / 31.0) * _ease((x - 13.0) / 22.0)


def _front(x, y):
    offset = np.where(x >= _cut(y), _bridge(x, y), 0.0)
    d = shapely.distance(shapely.points(x, y), EYE.exterior)
    collar = 2.12 * _ease((4.35 - d) / 3.3) - 0.55 * _ease((0.85 - d) / 0.85)
    return 31.9 - 3.55 * _tail(x, y) + offset + collar


def _back(x, y):
    return 15.0 - 0.3 * _ease((x - 42.0) / 20.0) + 7.25 * _tail(x, y)


LIP_X = PchipInterpolator(
    [14.0, 21.0, 33.0, 45.0, 55.0, 65.0, 75.0, 83.0, 89.0, 94.25],
    [16.8, 14.9, 12.35, 10.85, 10.9, 12.65, 16.05, 19.25, 21.25, 23.7],
)
LIP_START, LIP_END = 14.5, 94.25


def _plate():
    arc = smooth(
        [
            (23.7, 94.25),
            (28, 98.1),
            (33.8, 98.35),
            (38.6, 94.35),
            (44.65, 84.75),
            (49.3, 76.9),
            (55.4, 65.9),
            (58.65, 55.7),
            (59.05, 49.7),
            (59.9, 38.7),
            (59.6, 27.2),
            (57.35, 15.5),
            (53.8, 8.4),
            (49.3, 4.0),
            (42.5, 1.75),
            (32.35, 1.85),
            (21.4, 4.2),
            (14.3, 7.25),
            (12.0, 10.3),
            (12.75, 13.55),
            (16.8, 14.5),
        ],
        315,
    )
    yy = np.linspace(LIP_START, LIP_END, 161)[1:-1]
    face = Polygon(np.vstack([arc, np.c_[LIP_X(yy) - 0.1, yy]]))
    slit = LineString([C, (37.0, 55.0)]).buffer(4.35, quad_segs=32)
    yy = np.linspace(40.4, 71.9, 95)
    slit -= Polygon([*zip(_cut(yy), yy), (50, 72), (50, 40)])
    slit |= LineString(np.c_[_cut(yy), yy]).buffer(0.20)
    foot = face - (slit | KIDNEY | EYE | circle(5.9, *P))
    return _sheet(foot, _front, spacing=0.535)


def _rolled_lip():
    """Open, curled return. A swept sheet gives it a hollow side silhouette."""
    rings = []
    for y in np.linspace(LIP_START, LIP_END, 134):
        f = _ease((LIP_END - y) / 18.0)
        x = LIP_X(y)
        r = 5.3 * (0.14 + 0.86 * f)
        thickness = T * (0.21 + 0.79 * f)
        z = 31.9 - thickness - 3.55 * _tail(x, y)
        wall = (44.0 - 29.5 - 10.6) * f
        stop = 0.045 * np.pi
        # The die flattens and narrows the curl toward the nose.
        theta = np.linspace(0, np.pi / 2, 12)
        phi = np.linspace(0, np.pi / 2 + stop, 20)
        profile = []
        for rad in (r, r - thickness):
            low = np.column_stack((-rad * np.sin(theta), r - rad * np.cos(theta)))
            high = np.column_stack((-rad * np.cos(phi), r + wall + rad * np.sin(phi)))
            high[:, 0] += (
                _ease(phi / (np.pi / 2 + stop)) * (2.28 * _ease((39.0 - y) / 6.0)) * f
            )
            section = np.vstack([low, high])
            if wall == 0:
                section[12, 1] += 0.001
            profile.append(section)
        section = np.vstack([profile[0], profile[1][::-1]])
        section[:, 0] += 0.28
        # The unrolled bottom end has round corners.
        blend = np.minimum(1.0, np.maximum(0.0, (y - LIP_START) / 2.0))
        section[:, 0] -= (1 - blend**0.45) * 2.0 * _ease((section[:, 1] - 9.0) / 5.0)
        rings.append(
            np.column_stack(
                (x + section[:, 0], np.full(len(section), y), z + section[:, 1])
            )
        )
    return _sweep(rings)


def _sweep(rings):
    a = np.array(rings)
    n, k, _ = a.shape
    i = np.arange(n * k).reshape(n, k)[:-1]
    j = np.roll(i, -1, axis=1)
    triangles = [
        np.stack((i, j, i + k), axis=2).reshape(-1, 3),
        np.stack((j, j + k, i + k), axis=2).reshape(-1, 3),
    ]
    for t in (0, n - 1):
        section = a[t][:, (0, 2)]
        ccw = Polygon(section).exterior.is_ccw
        if not ccw:
            section = section[::-1]
        faces = md.triangulate([section], allow_convex=False)
        if not ccw:
            faces = k - 1 - faces[:, ::-1]
        triangles.append((faces[:, ::-1] if t == 0 else faces) + k * t)
    result = tm.Trimesh(a.reshape(-1, 3), np.vstack(triangles), process=False)
    if result.volume < 0:
        result.invert()
    assert result.is_watertight and result.is_winding_consistent
    return result


def rear_plan():
    return fit(
        outline(
            [
                (31.5, 99.3),
                (37.2, 96.0),
                (46.0, 85.0),
                (53.8, 69.5),
                (58.8, 50),
                (60.0, 30.0),
                (59.0, 14.0),
                (55.0, 5.0),
                (48.0, 0.6),
                (35.5, 0.2),
                (26.0, 3.4),
                (21.7, 11.3),
                (24.7, 20.0),
                (24.7, 28.8),
                (18.0, 38.0),
                (11.0, 47.0),
                (11.1, 62.0),
                (18.8, 79.0),
                (24.6, 92.0),
            ]
        ),
        10.6,
        0.0,
        49.4,
        99.6,
    )


def _rear_plate():
    return _sheet(rear_plan() - EYE, _back, spacing=0.9)


def _spine():
    # Narrow black packing, with an exposed concave wall between the two eyes.
    plan = outline(
        [
            (44.5, 80.0),
            (52.9, 69.0),
            (57.6, 53.0),
            (59.65, 34.0),
            (58.4, 19.0),
            (55.5, 9.0),
            (50.8, 4.0),
            (40.3, 1.55),
            (30.2, 3.6),
            (27.3, 7.0),
            (27.7, 10.0),
            (31.7, 10.8),
            (37.0, 6.7),
            (45.3, 6.6),
            (51.3, 11.7),
            (53.0, 20.7),
            (50.7, 27.0),
            (47.4, 32.0),
            (48.1, 48.0),
            (47.8, 60.0),
            (44.0, 70.0),
        ]
    )
    wall = mesh(_round(plan, 0, 1, 0.36, 0.29))
    x, y, t = wall.vertices.T.copy()
    bottom = _back(x, y) - 0.06
    top = 29.56 - 3.55 * _tail(x, y)
    wall.vertices[:, 2] = bottom + (top - bottom) * t
    return wall


def lever_plan():
    return fit(
        outline(
            [
                (35.9, 102.9),
                (30.0, 102.0),
                (23.0, 96.0),
                (13.0, 84.0),
                (4.1, 68.0),
                (0.5, 57.0),
                (0.1, 42.0),
                (3.4, 26.0),
                (6.4, 13.1),
                (9.2, 6.9),
                (15.1, 4.7),
                (22.3, 6.0),
                (28.5, 10.3),
                (31.0, 18.8),
                (29.1, 27.7),
                (23.7, 33.7),
                (17.2, 40.7),
                (13.45, 49.5),
                (15.4, 61.6),
                (21.2, 74.1),
                (30.0, 87.0),
                (38.6, 98.5),
                (39.4, 101.5),
            ]
        ),
        0.0,
        4.1,
        39.45,
        98.9,
    )


def _lever():
    well = outline(
        [
            (33.7, 99.0),
            (28.9, 97.4),
            (20.8, 89.4),
            (12, 77.5),
            (5.2, 63.4),
            (2.6, 48.7),
            (3.2, 40.1),
            (5.0, 35.2),
            (7.4, 38.8),
            (8.55, 49.6),
            (11.25, 60.9),
            (16.2, 72.0),
            (23.3, 84.0),
            (31.0, 94.5),
        ]
    )
    handle = _round(lever_plan(), 0.05, 10.35, 1.45, 1.68)
    well = well.buffer(-0.95).buffer(0.95)
    handle -= _round(well, -1.0, 2.05, 0.60, 0)
    handle -= _round(well, 8.35, 11.0, 0, 0.65)
    # Additional pocket and the molded reinforcing ribs seen on the cam side.
    pocket = outline(
        [
            (5.6, 32.3),
            (4.8, 30.0),
            (6.0, 23.1),
            (8.2, 22.4),
            (12.0, 28.0),
            (12.2, 32.8),
            (8.8, 34.8),
        ]
    )
    handle -= _round(pocket, 7.15, 11.0, 0, 0.7)
    handle -= prism(circle(14.95, *H), 3.4, -1.0)
    return handle


def housing_plan():
    return outline(
        [
            (53.5, 23.5),
            (56.9, 25.0),
            (57.25, 31.0),
            (54.9, 43.2),
            (49.2, 56.3),
            (41.3, 65.4),
            (34.0, 69.6),
            (24.1, 69.6),
            (16.4, 64.4),
            (13.85, 55.35),
            (16.6, 46.55),
            (24.0, 41.2),
            (33.5, 33.4),
            (44.0, 28.0),
        ]
    )


def _housing():
    base = _round(housing_plan(), 4.75, 12.83, 1.1, 1.75)
    relief = outline(
        [
            (51.5, 26.6),
            (54.0, 27.8),
            (54.9, 31.8),
            (53.3, 41.8),
            (47.8, 53.2),
            (40.2, 62.0),
            (33.4, 65.6),
            (25.2, 65.8),
            (18.8, 61.3),
            (17.8, 54.9),
            (20.2, 48.7),
            (27.2, 43.9),
            (34.9, 36.9),
            (44.2, 31.1),
        ]
    )
    base += _round(relief, 3.0, 6.3, 0.1, 1.8)
    base -= prism(circle(12.1, *C), 3.0, 1.6)
    return base


def casting_plan():
    return fit(
        outline(
            [
                (9.0, 7.0),
                (4.7, 18.0),
                (0.6, 32.0),
                (0.15, 43.0),
                (2.0, 53.0),
                (6.7, 61.0),
                (10.25, 65.6),
                (15.2, 67.9),
                (23.0, 68.5),
                (30.7, 67.3),
                (39.9, 62.0),
                (43.9, 55.0),
                (44.1, 47.0),
                (42.25, 37.5),
                (37.1, 28.6),
                (32.0, 22.1),
                (31.4, 16.0),
                (29.7, 10.35),
                (23.3, 5.8),
                (14.3, 4.4),
            ],
            200,
        ),
        0.7,
        5.55,
        44.0,
        63.0,
    )


def _casting():
    plan = outline(
        [
            (5.0, 34.0),
            (4.05, 42.7),
            (5.4, 52.8),
            (10.8, 61.6),
            (14.0, 64.0),
            (17.0, 66.9),
            (22.0, 66.85),
            (30.0, 64.0),
            (39.95, 60.0),
            (42.0, 53.3),
            (40.0, 43.1),
            (35.6, 36.0),
            (29.75, 31.6),
            (20.8, 30.0),
            (11.0, 30.9),
        ]
    )
    body = _round(casting_plan(), 15.3, 29.15, 1.75, 1.55)

    # A broad concavity catches the reflected highlight between the flanges.
    def groove(v):
        x, y, z = v.T
        depth = (
            0.12 * _ease((y - 20.0) / 16.0) * _ease((5.95 - np.abs(z - 22.2)) / 5.85)
        )
        return np.c_[x + (22.0 - x) * depth, y + (46.0 - y) * depth, z]

    body = body.refine_to_length(1.5).warp_batch(groove).simplify(0.012)
    body -= _round(plan, 27.85, 30.0, 0, 0.65)
    # The raised vee and small peened end distinguish the cast heel.
    rib = LineString(
        smooth(
            [
                (9.4, 8.8),
                (10.6, 16.6),
                (12.45, 17.55),
                (16.3, 16.0),
                (22.5, 13.8),
                (25.45, 13.7),
            ]
        )
    ).buffer(1.12)
    body += _round(rib, 28.9, 30.6, 0.35, 0)
    body -= prism(circle(6.95, *H), 3.7, 27.3)
    return body


def _hardware():
    for p, title in ((P, "Upper"), (C, "Cam")):
        yield _part(
            title + " rivet seat",
            _turned(
                p,
                [
                    (0, 27.45),
                    (3.32, 27.45),
                    (3.32, 31.58),
                    (4.59, 31.58),
                    (4.83, 31.74),
                    (4.93, 31.95),
                    (4.72, 32.1),
                    (0, 32.1),
                ],
            ),
            "#7f8187",
            "metal",
        )
        yield _part(title + " spun rivet", _head(p, 31.98, 4.85, 1.22), STEEL, "steel")
    yield _part("Handle pivot", _head(H, 1.26, 6.84, 1.26, True), STEEL, "steel")
    yield _part(
        "Handle pivot collar",
        _turned(H, [(0, 1.14), (6.8, 1.14), (7.19, 1.46), (7.28, 2.65), (0, 2.65)]),
        "#414247",
        "metal",
    )
    yield _part("Cam heel pin", _head(H, 27.6, 2.91, 0.78), SILVER, "steel")
    yield _part(
        "Heel pin seat",
        _turned(H, [(0, 27.0), (3.3, 27.0), (3.3, 27.8), (0, 27.8)]),
        "#57585b",
        "metal",
    )
    yield _part(
        "Rear pivot ring",
        _turned(
            C,
            [
                (0, 4.9),
                (5.59, 4.9),
                (5.59, 3.28),
                (5.3, 2.92),
                (4.3, 2.9),
                (4.0, 3.03),
                (0, 3.03),
            ][::-1],
        ),
        SILVER,
        "metal",
    )
    yield _part("Rear pivot cap", _head(C, 3.38, 3.74, 1.0, True), STEEL, "steel")
    yield _part("Upper rear rivet", _head(P, 12.68, 3.12, 0.97, True), SILVER, "steel")
    accent = (29.0, 94.85)
    yield _part(
        "Stamp dimple",
        _turned(
            accent,
            [
                (0, 31.82),
                (1.72, 31.82),
                (1.74, 31.97),
                (1.52, 32.1),
                (1.31, 32.12),
                (1.19, 32.02),
                (1.1, 31.97),
                (0, 31.97),
            ],
        ),
        "#037fad",
        "anodized",
    )
    pin = (52.4, 29.2)
    screw = _head(pin, 3.41, 2.63, 0.86, True)
    slot = LineString([(-1.4, 0), (1.4, 0)]).buffer(0.26)
    cross = translate(rotate(slot | rotate(slot, 90), -20), *pin)
    screw -= prism(cross, 1.7, 1.52)
    yield _part("Fairing screw", screw, "#212429", "metal")


def _solid(geometry):
    if not isinstance(geometry, tm.Trimesh):
        return geometry
    return md.Manifold(
        md.Mesh(geometry.vertices.astype("f4"), geometry.faces.astype("u4"))
    )


def _stamp(body, shape, z_at, reverse=False, depth=0.14):
    """Follow the stamping, even where the rope graphic crosses a die radius."""
    sign = -1 if reverse else 1

    def mapped(low, high):
        def lift(v):
            x, y, z = v.T
            return np.c_[x, y, z + z_at(x, y)]

        s = prism(shape, high - low, low if sign > 0 else -high)
        return s.refine_to_length(0.75).warp_batch(lift)

    cut = mapped(-depth, 0.4)
    pigment = mapped(-depth - 0.02, -depth * 0.59)
    return _solid(body) - cut, pigment


def _caption(text, width, height, rotation, center):
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    path = TextPath((0, 0), text, size=40, prop=FontProperties(family="DejaVu Sans"))
    shape = shapely.symmetric_difference_all(
        [Polygon(coords).buffer(0) for coords in path.to_polygons()]
    )
    shape = fit(shape, -width / 2, -height / 2, width, height)
    return translate(rotate(shape, rotation, origin=(0, 0)), *center)


def _reverse(shape, center, angle=0.0):
    mirrored = scale(shape, -1, 1, origin=(0, 0))
    return translate(rotate(mirrored, angle, origin=(0, 0)), *center)


def _rear_ink():
    """Pictograms on the dark side plate. No conformity or serial markings."""
    baseline = LineString([(-9.0, 0), (9.0, 0)]).buffer(0.115)
    for x in (-9.0, -5.3, 4.4, 9.0):
        baseline |= LineString([(x, -0.36), (x, 0.79)]).buffer(0.11)
    for x in (-8.1, -6.35, -2.9, -0.65, 1.65, 5.85, 7.8):
        angles = np.linspace(np.pi / 2, 2.5 * np.pi, 10, endpoint=False)
        pts = np.c_[np.cos(angles), np.sin(angles)] * np.tile([0.66, 0.29], 5)[:, None]
        baseline |= Polygon(pts + [x, 1.34])
    scale_mark = baseline | _caption(
        "Ø 8.5    8.9     10.5   11mm", 21.75, 1.51, 0, (0.0, -1.89)
    )
    scale_mark = _reverse(scale_mark, (33.8, 79.55), 15.7)
    left = Polygon(
        [
            (-3.46, 2.27),
            (-1.33, 2.27),
            (0, 1.94),
            (0, -2.42),
            (-1.49, -2.06),
            (-3.46, -2.06),
        ]
    )
    pages = left.exterior.buffer(0.15) | scale(
        left.exterior.buffer(0.15), -1, 1, origin=(0, 0)
    )
    pages |= (
        box(1.45, -1.44, 1.97, 0.23)
        | circle(0.65, 1.71, 1.01)
        | box(1.1, -1.46, 2.28, -1.17)
    )
    book = _reverse(pages, (47.3, 66.8), 16.0)
    info = _reverse(_caption("FOR ROPE", 10.2, 1.65, 0, (0, 0)), (53.45, 57.9), 106.0)
    return scale_mark | book | info


def _grip_text():
    # Wrap the maker's country legend along the inside of the crescent grip.
    shape = _caption("Made in France", 19.2, 2.18, 0, (0, 0))

    def bend(xy):
        v = xy[:, 0]
        return np.c_[
            22.93 - 0.585 * v + 0.003 * v * v - 0.808 * xy[:, 1],
            87.85 - 0.808 * v - 0.002 * v * v + 0.585 * xy[:, 1],
        ]

    return shapely.transform(shape, bend)


@lru_cache(None)
def parts():
    """Return independent visual meshes, in millimetres with +Z facing forward."""
    art = markings.artwork("reference")
    # The rolled edge sits forward of the main sheet. Allow a small gap for
    # the parallax of the upper hand and lettering in the three-quarter view.
    hand = translate(scale(art["hand"], 0.93, 0.965, origin=(34, 76)), 0.18, -0.3)
    picture = hand | art["climber"] | art["rope"] | art["name"]
    cover, etch = _stamp(_plate(), picture, _front)
    text = translate(
        scale(markings.warning(), 0.95, 1.0, origin=(33.4, 65)), 0.3, -0.38
    )
    cover, warning = _stamp(cover, text, _front, depth=0.085)
    cammark = translate(markings.cam("reference"), 0.28, 0) | _caption(
        "Name", 7.9, 1.77, 90, (7.8, 46.3)
    )
    casting, relief = _stamp(_casting(), cammark, lambda x, y: 27.85, depth=0.13)
    fairing, emblem = _stamp(
        _housing(), markings.rear("reference"), lambda x, y: 3.0, True
    )
    legible = prism(_rear_ink(), 0.068, -T - 0.054).refine_to_length(1.2)

    def rear_face(v):
        x, y, z = v.T
        return np.c_[x, y, z + _back(x, y)]

    grip, origin = _stamp(_lever(), _grip_text(), lambda x, y: 2.05, True, 0.1)
    result = [
        _part(
            "Rear scale and booklet", legible.warp_batch(rear_face), "#c9c8c4", "ink"
        ),
        _part("Molded handle legend", origin, "#42454b", "plastic"),
        _part(
            "Lever shoulder",
            _turned(
                H,
                [
                    (0, 9.0),
                    (7.0, 9.0),
                    (7.0, 11.0),
                    (5.4, 12.0),
                    (5.4, 16.0),
                    (0, 16.0),
                ],
            ),
            BLACK,
            "plastic",
        ),
        _part("Blue moving plate", cover, BLUE, "anodized"),
        _part("Folded rope lip", _rolled_lip(), BLUE, "anodized"),
        _part("Rope engraving and GRIGRI", etch, BLUE_INK, "ink"),
        _part("Brake hand warning", warning, "#106286", "ink"),
        _part("Cam stamp", relief, "#88898c", "metal"),
        _part("Rear embossed logo", emblem, "#111315", "plastic"),
        _part("Fixed side plate", _rear_plate(), "#202228", "metal"),
        _part("Molded spine", _spine(), BLACK, "plastic"),
        _part("Release handle", grip, GRAPHITE, "plastic"),
        _part("Rear fairing", fairing, "#37383b", "plastic"),
        _part("Cast cam", casting, SILVER, "metal"),
        _part(
            "Upper friction plate",
            _round(
                outline(
                    [
                        (14.0, 81.0),
                        (19.3, 89.0),
                        (28.0, 95.0),
                        (36.0, 92.0),
                        (39.0, 86.0),
                        (37.0, 80.0),
                        (33.0, 76.6),
                        (26.0, 76.4),
                        (21.0, 78.3),
                    ]
                ),
                14.82,
                29.5,
                1.12,
                1.15,
            ),
            SILVER,
            "metal",
        ),
        *_hardware(),
    ]
    return result
