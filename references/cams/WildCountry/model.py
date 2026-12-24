"""Wild Country Friend #2, open pose, Flow Cord generation.

Authoring source for the fixed visual reference. Run this file directly only
for an intentional reference revision. It reads no CAD or print files.
All dimensions here are millimeters. The exported glTF uses meters.
Source photos and estimates are listed in dimensions.json.
"""

from collections import defaultdict
from math import cos, pi, sin
from pathlib import Path

import numpy as np
import trimesh as tm
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient

OUT = Path(__file__).resolve().parent
meshes = defaultdict(list)
materials = {
    "Gold": ("#ffb707", 0.36, 0.34),
    "Inner lobe": ("#35363b", 0.37, 0.32),
    "Rim": ("#cdd1d4", 0.47, 0.4),
    "Machined": ("#d3d6da", 0.57, 0.28),
    "Cable": ("#a2a9b0", 0.44, 0.32),
    "Steel": ("#878b94", 0.53, 0.3),
    "Dark steel": ("#575b64", 0.52, 0.36),
    "Polymer": ("#28292e", 0.04, 0.54),
    "Grip": ("#212226", 0.03, 0.47),
    "Rubber": ("#16171b", 0.02, 0.57),
    "Ink": ("#f4f4f2", 0.03, 0.45),
    "Sleeve": ("#35353b", 0.02, 0.5),
    "Cord": ("#212226", 0.02, 0.83),
    "Braid": ("#44474c", 0.04, 0.66),
    "Thread": ("#ffbe13", 0.04, 0.62),
    "Tag": ("#1b1c22", 0.03, 0.86),
}


def put(name, mat, mesh, flip=False, body=False, back=False):
    if flip:
        mesh.apply_scale([-1, 1, 1])
    if back:
        mesh.apply_scale([1, 1, -1])
    if body:
        mesh.apply_transform(tm.transformations.rotation_matrix(pi / 2, [0, 1, 0]))
    meshes[name, mat].append(mesh)


def rounded(coords, b=1):
    return Polygon(coords).buffer(-b, quad_segs=5).buffer(b, quad_segs=5)


def dot(x, y, r):
    return Point(x, y).buffer(r, quad_segs=12)


def slot(a, b, r):
    return LineString([a, b]).buffer(r, quad_segs=10)


def spline(p, n=32, loop=False):
    pts = np.array(p, float)
    if loop:
        pts = np.vstack([pts, pts[0]])
    t = np.r_[0, np.linalg.norm(np.diff(pts, axis=0), axis=1).cumsum()]
    return CubicSpline(t, pts, bc_type="periodic" if loop else "natural")(
        np.linspace(0, t[-1], n, endpoint=not loop)
    )


def closed(p, n=65):
    return Polygon(spline(p, n, True))


def grid(rings, loop=False, cap=True):
    """Join closed cross sections with two triangles per quad."""
    vv = np.array(rings)
    n, k, _ = vv.shape
    a = np.arange((n if loop else n - 1) * k).reshape(-1, k)
    b = np.roll(a, -1, axis=1)
    c, d = (b + k) % (k * n), (a + k) % (k * n)
    faces = [np.stack(f, axis=-1).reshape(-1, 3) for f in [(a, b, c), (a, c, d)]]
    if not loop and cap:
        i = np.arange(1, k - 1)
        faces.extend(
            [
                np.c_[i * 0, i + 1, i],
                np.c_[i * 0 + k * (n - 1), i + k * (n - 1), i + k * (n - 1) + 1],
            ]
        )
    mesh = tm.Trimesh(vv.reshape(-1, 3), np.concatenate(faces), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def unit(a):
    return a / np.maximum(1e-9, np.linalg.norm(a, axis=-1, keepdims=True))


def frame(p, perp=(0, 0, 1), loop=False):
    tang = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0) if loop else np.gradient(p, axis=0))
    u = unit(np.cross(tang, np.asarray(perp)))
    return u, np.cross(tang, u)


def tube(pts, r, n=12, perp=(0, 0, 1), loop=False):
    p = np.array(pts, dtype=float)
    u, v = frame(p, perp, loop)
    a = np.arange(n)[:, None] * 2 * pi / n
    return grid(
        p[:, None, :]
        + np.broadcast_to(r, (len(p),))[:, None, None]
        * (np.cos(a) * u[:, None, :] + np.sin(a) * v[:, None, :]),
        loop,
    )


def cylinder(a, b, r, n=24):
    return tm.creation.cylinder(radius=r, segment=np.array([a, b]), sections=n)


def lathe_y(profile, n=42):
    a = np.arange(n) * 2 * pi / n
    return grid([np.c_[r * np.cos(a), np.full(n, y), r * np.sin(a)] for y, r in profile])


def ring(cx, cy, rout, rin, zmin, zmax, n=42):
    return tm.creation.annulus(
        r_min=rin, r_max=rout, height=zmax - zmin, sections=n
    ).apply_translation((cx, cy, (zmin + zmax) * 0.5))


def torus(x, y, z, R, r):
    return tm.creation.torus(R, r, major_sections=42, minor_sections=8).apply_translation([x, y, z])


def plate(poly, z0, z1, bevel=0):
    """Loft matching rings around each cutout. Reduce the bevel where webs are thin."""
    if poly.geom_type == "MultiPolygon":
        return tm.util.concatenate([plate(g, z0, z1, bevel) for g in poly.geoms])
    p = orient(poly.simplify(0.025), 1)
    if bevel <= 0:
        return tm.creation.extrude_polygon(p, z1 - z0, engine="earcut").apply_translation(
            [0, 0, z0]
        )
    edges = []
    offsets = []
    for ring_ in [p.exterior, *p.interiors]:
        q = np.array(ring_.coords)[:-1]
        u = unit(np.roll(q, -1, axis=0) - q)
        normal = np.c_[-u[:, 1], u[:, 0]]
        off = normal + np.roll(normal, 1, axis=0)
        off /= np.maximum(0.65, (off * normal).sum(axis=1, keepdims=True))
        edges.append(q)
        offsets.append(q + off * bevel)
    top = Polygon(offsets[0], offsets[1:])
    if not top.is_valid:
        return plate(p, z0, z1, bevel * 0.5 if bevel > 0.08 else 0)
    vertices, tri = tm.creation.triangulate_polygon(top, engine="earcut")
    V = []
    F = []
    for z, side in [(z0, -1), (z1, 1)]:
        F.extend((tri[:, ::side] + len(V)).tolist())
        V.extend(np.c_[vertices, np.full(len(vertices), z)])
    for q, w in zip(edges, offsets):
        rows = [
            (w, z0),
            (0.26 * w + 0.74 * q, z0 + bevel * 0.29),
            (q, z0 + bevel),
            (q, z1 - bevel),
            (0.26 * w + 0.74 * q, z1 - bevel * 0.29),
            (w, z1),
        ]
        k = len(q)
        for i, (xy, z) in enumerate(rows):
            j = len(V)
            V.extend(np.c_[xy, np.full(k, z)])
            if i:
                a = np.arange(k) + j - k
                b = np.roll(a, -1)
                F.extend(np.c_[a, b, b + k])
                F.extend(np.c_[a, b + k, a + k])
    mesh = tm.Trimesh(V, F, process=True)
    return mesh


# Released lobe silhouette and milled webs. Geometry estimated from the #2 packshot
# together with the front-on #3 photograph for otherwise occluded contours.
def lobe():
    arc = spline(
        [
            (-31.10, -7.8),
            (-30.65, -2),
            (-29.4, 4.2),
            (-27.1, 9.8),
            (-23.4, 15.8),
            (-18.8, 20.3),
            (-13.3, 24.0),
            (-7.3, 26.5),
            (-1.4, 27.7),
            (4, 27.75),
            (9.75, 26.75),
        ],
        180,
    )
    rest = spline(
        [
            (9.75, 26.75),
            (11.55, 25.9),
            (12.8, 22.5),
            (14.0, 15.0),
            (14.4, 6.3),
            (13.45, 0.15),
            (11.2, -4.3),
            (8.5, -5.55),
        ],
        60,
    )
    base = Polygon(
        np.vstack([arc, rest[1:], [-29.55, -9.4], [-30.7, -9.23], [-31.10, -8.6]])
    ).buffer(0.05)
    holes = [
        [(-27.7, -5.0), (-25.9, 3.85), (-14.0, 2.4), (-13.5, -2.5)],
        [(-25.4, 5.9), (-20.3, 14.45), (-12.1, 10.25), (-13.9, 4.75)],
        [(-19.2, 16.05), (-12.0, 21.85), (-7.35, 16.20), (-11, 12.15)],
        [(-10.55, 22.55), (-3.1, 25.05), (-1.7, 20.6), (-5.7, 17.8)],
        [(-1.15, 25.45), (6.7, 25.6), (6.68, 22.1), (1.0, 21.0)],
    ]
    for h in holes:
        base = base.difference(rounded(h, 1.22))
    void = closed(
        [
            (-10.5, 1.1),
            (-9.2, 6.8),
            (-6.15, 12.4),
            (-1, 16.7),
            (4.2, 18.8),
            (8.9, 19.2),
            (11.8, 16.2),
            (12.22, 12.36),
            (10.8, 9.15),
            (7, 6.4),
            (3.1, 3.2),
            (0.65, -0.6),
            (-2.2, -2.75),
            (-6.9, -2.75),
        ]
    )
    for shape in (void, dot(8.3, 0, 2.92), dot(11.75, 6.8, 0.79)):
        base = base.difference(shape)
    # Half-round transverse notches interrupt the polished contact pads.
    s = np.r_[0, np.linalg.norm(np.diff(arc, axis=0), axis=1).cumsum()]
    grooves = np.arange(3.45, s[-1] - 2.0, 6.5)

    def at(a):
        return np.column_stack([np.interp(a, s, v) for v in arc.T])

    for x, y in at(grooves):
        base = base.difference(dot(x, y, 0.81))
    return base, grooves, s, at


def head():
    # Axle centers straddle the origin along X and point along Z.
    base, grooves, s, at = lobe()
    for outer, center, width, material in [
        (True, 21.95, 6.7, "Gold"),
        (False, 10.0, 6.85, "Inner lobe"),
    ]:
        nm = "Outer lobe" if outer else "Inner lobe"
        z0, z1 = center - width / 2, center + width / 2
        for sign in (-1, 1):

            def ad(label, mat, mesh, nm=nm, outer=outer, sign=sign):
                put(nm + " " + label, mat, mesh, flip=not outer, back=sign < 0)

            ad("webs", material, plate(base, z0, z1, 0.24))
            for i, (a, b) in enumerate(zip([0.4, *grooves], [*grooves, s[-1] - 0.8])):
                x = at(np.linspace(a + 0.79, b - 0.79, 10))
                t = unit(np.gradient(x, axis=0))
                n = np.c_[-t[:, 1], t[:, 0]]
                strip = Polygon(np.vstack((x + 0.115 * n, (x - 0.35 * n)[::-1])))
                for z, W in (
                    [(z0 + 0.28, z1 - 0.28)]
                    if i % 2 == 0
                    else [(z0 + 0.28, center - 0.26), (center + 0.26, z1 - 0.28)]
                ):
                    ad("milled pads", "Rim", plate(strip, z, W, 0.04))
            px, py = -11.82, 10.76
            ad("wire rivets", "Steel", cylinder((px, py, z0 - 0.16), (px, py, z1 + 0.12), 0.91))
            ad("wire rivets", "Machined", cylinder((px, py, z1 + 0.10), (px, py, z1 + 0.27), 0.71))
            ad("wire rivets", "Steel", torus(px, py, z1 + 0.23, 0.63, 0.08))
    for x in [-8.3, 8.3]:
        put("Twin hollow axles", "Steel", ring(x, 0, 2.82, 1.43, -27.8, 27.8))
    shape = rounded(
        [
            (-13.62, -2.1),
            (-11, -4.87),
            (-6.2, -4.87),
            (-5.5, -4.4),
            (5.5, -4.4),
            (6.2, -4.87),
            (11, -4.87),
            (13.62, -2.1),
            (13.62, 2.1),
            (11, 4.87),
            (6.2, 4.87),
            (5.5, 4.4),
            (-5.5, 4.4),
            (-6.2, 4.87),
            (-11, 4.87),
            (-13.62, 2.1),
        ],
        0.8,
    )
    shape -= slot((-3.5, 0), (3.5, 0), 1.54)
    for x in (-8.3, 8.3):
        shape -= dot(x, 0, 2.85)
    for sign in [-1, 1]:

        def add(label, mat, mesh, sign=sign):
            put(label, mat, mesh, back=sign < 0)

        add("Slotted axle plates", "Machined", plate(shape, 25.42, 27.04, 0.18))
        for x in (-8.3, 8.3):
            add("Rolled axle shoulders", "Dark steel", ring(x, 0, 3.47, 1.56, 27.04, 27.32))
            add("Rolled axle shoulders", "Rim", torus(x, 0, 27.46, 2.26, 0.54))
            add("Rolled axle shoulders", "Cable", torus(x, 0, 27.37, 3.05, 0.22))
            for z in [6.06, 13.62, 18.07, 25.25]:
                add("Spacer washers", "Steel", ring(x, 0, 3.6, 2.86, z, z + 0.32))
            a = np.arange(0, pi * 8 + 0.04, 0.14)
            add(
                "Return springs",
                "Dark steel",
                tube(np.c_[x + 3.51 * np.cos(a), 3.51 * np.sin(a), 14.38 + 0.122 * a], 0.40, 8),
            )
        # Both spring tangs terminate under their lobe wire rivet.
        outer_tang = spline(
            [
                (-4.79, 0, 14.38),
                (-5.60, 3.5, 14.38),
                (-7.93, 8.70, 14.38),
                (-11.0, 10.45, 14.68),
                (-11.82, 10.76, 15.30),
                (-11.82, 10.76, 18.88),
            ],
            32,
        )
        add("Outer spring tang", "Dark steel", tube(outer_tang, 0.36, 9, (1, 0, 0)))
        inner_tang = spline(
            [
                (11.81, 0, 17.44),
                (12.4, 8.0, 17.56),
                (11.82, 10.76, 17.2),
                (11.82, 10.76, 16.12),
                (11.82, 10.76, 13.18),
            ],
            32,
        )
        add("Inner spring tang", "Dark steel", tube(inner_tang, 0.36, 9, (1, 0, 0)))
    yoke = rounded(
        [(-12.5, 4.6), (12.5, 4.6), (12.7, -2.2), (5.0, -7.3), (-5, -7.3), (-12.7, -2.2)], 1.6
    )
    for x in (-8.3, 8.3):
        yoke -= dot(x, 0, 2.86)
    put("Head yoke", "Steel", plate(yoke, -5.92, 5.92, 0.7))
    put(
        "Stem collar",
        "Machined",
        lathe_y([(-5, 4.75), (-7.2, 4.75), (-8.2, 4.15), (-12, 4.15), (-12.25, 3.8)], 10),
    )


def stem():
    put(
        "Stem boot",
        "Grip",
        lathe_y(
            [
                (-11.8, 3.85),
                (-12.1, 4),
                (-29, 4),
                (-31.5, 4.05),
                (-34, 4.45),
                (-38, 5.07),
                (-39.5, 5.15),
                (-44.1, 5.15),
                (-44.38, 4.95),
                (-44.44, 4.20),
            ]
        ),
    )
    put("Stem", "Polymer", lathe_y([(-43, 3.88), (-45, 3.95), (-84.5, 3.95)]))

    # Rounded trigger profile, with flared ends, scalloped saddles and a window in the central bridge.
    def both(label, mat, mesh):
        put(label, mat, mesh, body=True)

    top = spline(
        [
            (-26.5, -55.6),
            (-24.3, -54.2),
            (-21.1, -55.3),
            (-17.4, -55.5),
            (-13, -54.65),
            (-9.1, -52.8),
            (-4, -50.0),
            (0, -49.5),
            (4, -50),
            (9.1, -52.8),
            (13, -54.65),
            (17.4, -55.5),
            (21.1, -55.3),
            (24.3, -54.2),
            (26.5, -55.6),
        ],
        105,
    )
    low = spline(
        [
            (26.5, -55.6),
            (26.0, -56.8),
            (23, -58.9),
            (18.7, -60.1),
            (12, -59.9),
            (6.0, -58.94),
            (0, -58.6),
            (-6, -58.94),
            (-12, -59.9),
            (-18.7, -60.1),
            (-23, -58.9),
            (-26, -56.8),
            (-26.5, -55.6),
        ],
        105,
    )
    bridge = Polygon(np.vstack((top, low[1:])))
    hole = rounded(
        [
            (-4.6, -56.9),
            (4.6, -56.9),
            (4.3, -54.7),
            (2.75, -53.1),
            (0, -52.4),
            (-2.75, -53.1),
            (-4.3, -54.7),
        ],
        1.17,
    )
    both("Trigger saddle", "Grip", plate(bridge - hole, -6.3, 6.3, 0.58))
    for side in [-1, 1]:
        for xp in (13, 16.2, 19.4, 22.6):
            ht = np.interp(xp, top[:, 0], top[:, 1])
            for zp in (-3.95, -1.34, 1.34, 3.95):
                both(
                    "Trigger grip texture",
                    "Sleeve",
                    tm.creation.icosphere(subdivisions=1, radius=0.59)
                    .apply_scale([1, 0.64, 1])
                    .apply_translation([side * xp, ht, zp]),
                )
    # Lower stem bushing, triangular overmould and its recessed-looking badge.
    flare = spline(
        [(3.98, -84), (4.28, -89), (5.5, -94), (8.1, -100.5), (11.3, -107.1), (15, -114.6)], 48
    )
    foot = spline(
        [
            (15, -114.6),
            (15.2, -115.5),
            (14.2, -116.2),
            (8.05, -118.27),
            (7.34, -118.18),
            (4.0, -115.4),
            (0, -114.96),
        ],
        35,
    )
    edge = np.vstack([flare, foot[1:]])
    grip = Polygon(np.vstack([edge, edge[-2::-1] * [-1, 1]])).intersection(
        box(-20, -120, 20, -92.1)
    )
    # Blend from the round cable sheath into the near-rectangular overmould.
    rings = []
    angles = np.arange(64) * 2 * pi / 64
    for d in np.linspace(0, 1, 15):
        y = -84.2 - d * 8.45
        rx = np.interp(-y, -flare[:, 1], flare[:, 0])
        blend = d * d * (3 - 2 * d)
        exponent = 1 - 0.80 * blend

        def power(a, exponent=exponent):
            return np.sign(a) * np.abs(a) ** exponent

        rings.append(
            np.c_[
                rx * power(np.cos(angles)),
                np.full(64, y),
                (3.95 + 0.19 * blend) * power(np.sin(angles)),
            ]
        )
    both("Stem flare", "Polymer", grid(rings))
    badge = rounded(
        [
            (-1.45, -94.8),
            (1.45, -94.8),
            (6.14, -106.85),
            (4.0, -111.75),
            (-4, -111.75),
            (-6.14, -106.85),
        ],
        1.02,
    )
    both("Thumb fork", "Polymer", plate(grip - badge, -4.14, 4.14, 0.75))
    both("Thumb fork recess", "Rubber", plate(badge.buffer(0.02), -3.48, 3.48))
    both("Size medallion", "Grip", plate(badge.buffer(-0.15), -3.71, 3.71, 0.16))
    for side in [-1, 1]:
        path = spline(
            [
                (side * 5.8, -96, 0),
                (side * 7.7, -100.5, 0),
                (side * 11.6, -108, 0),
                (side * 14.95, -114.9, 0),
            ],
            30,
        )
        for z in [-1.9, 1.9]:
            both("Thumb fork ribs", "Sleeve", tube(path + [0, 0, z], 0.7, 12))

    def print_mark(value, w, h, cy, z, ang):
        path = TextPath(
            (0, 0), value, size=1, prop=FontProperties(family="DejaVu Sans", weight="bold")
        )
        bb = path.get_extents()
        transform = np.array([[cos(ang), -sin(ang)], [sin(ang), cos(ang)]])
        result = Polygon()
        for ring_ in path.to_polygons():
            pts = (ring_ - (bb.min + bb.max) * 0.5) * [w / bb.width, h / bb.height] @ transform.T
            result = result.symmetric_difference(Polygon(pts + [0, cy]).buffer(0))
        for back in (False, True):
            mark = plate(result, z, z + 0.055)
            if back:
                mark.apply_transform(tm.transformations.rotation_matrix(pi, [0, 1, 0]))
            both("Stem lettering", "Ink", mark)

    print_mark("2", 1.96, 3.08, -105.25, 3.72, 0)
    print_mark("WILDCOUNTRY", 19.7, 1.62, -72.15, 3.98, pi / 2)


def leads():
    for outer, az, bz, x in [(True, 18.0, 11.2, -1), (False, 14.0, 8.0, 1)]:
        for sg in [-1, 1]:

            def feed(name, mat, m, sg=sg):
                put(name, mat, m, back=sg < 0)

            stem = [x * 11.82, 10.76, 18.83 if outer else 13.16]
            mid = [x * 9.48, -22, (az + bz) * 0.5]
            end = [x * 1.8, -54.1, bz]
            start = spline(
                [stem, [x * 12.4, 9.8, az], [x * 13.1, 6.85, az], [x * 12.85, -4.1, az - 0.4], mid],
                32,
            )
            feed("Trigger wire hooks", "Machined", tube(start, 0.45, 10))
            feed("Swaged leads", "Cable", cylinder(mid, end, 0.54, 12))
            t = np.linspace(0, 1, 95)
            p = np.array(mid) + t[:, None] * (np.array(end) - mid)
            u, v = frame(p)
            for a in [0, pi]:
                theta = (t * 109 + a)[:, None]
                path = p + 0.50 * (np.cos(theta) * u + np.sin(theta) * v)
                feed("Lead strands", "Steel", tube(path, 0.088, 5))
            direction = unit(np.array(end) - mid)
            d = np.array([-3.65, -3.32, -2.97, -2.5, 2.5, 2.97, 3.32, 3.65])
            feed(
                "Crimps",
                "Rim",
                tube(
                    np.array(mid) + d[:, None] * direction,
                    [0.68, 0.77, 1.08, 1.27, 1.27, 1.08, 0.77, 0.68],
                    16,
                ),
            )
            for j in [-2.52, 2.52]:
                loc = np.array(mid) + direction * j
                feed(
                    "Crimp edges",
                    "Cable",
                    cylinder(loc - 0.12 * direction, loc + 0.12 * direction, 1.278, 18),
                )


def thumb():
    p = spline(
        [
            [-10.9, -115.3, 0],
            [-13.0, -122, 0],
            [-14.6, -131.5, 0],
            [-14.85, -140.7, 0],
            [-13.25, -151, 0],
            [-9.9, -157.9, 0],
            [-4.5, -162, 0],
            [0, -162.78, 0],
            [4.5, -162, 0],
            [9.9, -157.9, 0],
            [13.25, -151, 0],
            [14.85, -140.7, 0],
            [14.6, -131.5, 0],
            [13, -122, 0],
            [10.9, -115.3, 0],
        ],
        126,
    )
    put("Thumb loop core", "Steel", tube(p, 2.45, 24), body=True)
    for side in [-1, 1]:
        path = np.array(
            [[10.8 * side, -115, 0], [11.3 * side, -116.3, 0], [11.7 * side, -117.7, 0]]
        )
        put("Loop sockets", "Rubber", tube(path, [3.79, 3.77, 2.78], 20), body=True)
    # Strands on the coated loop follow the changing local tangent.
    p = spline(p, 220)
    dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    u, v = frame(p)
    for i in range(9):
        a = (i * 2 * pi / 9 + dist * 0.37)[:, None]
        path = p + 1.99 * (u * np.cos(a) + v * np.sin(a))
        put("Thumb cable strands", "Cable" if i % 3 else "Steel", tube(path, 0.65, 8), body=True)


def cord():
    # Two turns of a single dark rope wrap the bottom of the cable eye.
    for turn in [-1, 1]:
        offset = turn * 3.24
        pts = np.array(
            [
                [0, -156.7, 0],
                [1.3, -158.2, 4.8],
                [4.8, -164, 7.8],
                [6.0, -175, 8.3],
                [6.1, -205, 8.7],
                [6, -232, 8.7],
                [4.2, -242, 7.2],
                [1.3, -246.2, 3.6],
                [-1.3, -246.5, -2.4],
                [-4.2, -242, -6.4],
                [-6.1, -233, -8.4],
                [-6, -202, -8.8],
                [-6, -174, -8],
                [-4.8, -164, -7.8],
                [-1.3, -158.2, -4.8],
            ],
            float,
        )
        # Keep both turns separated and slightly stagger the doubled sling.
        pts[:, 0] += offset
        pts[:, 1] -= (turn + 1) * 0.4
        pts[:, 2] += turn * 0.62
        # Orient the cross-section with the plane of the hanging loop.
        p = spline(pts, 142, True)
        put("Sling cord", "Cord", tube(p, 3.05, 20, (1, 0, 0), True), body=True)
        p = spline(pts, 133, True)
        u, v = frame(p, (1, 0, 0), True)
        # Each dash spans the surface of the cylindrical braid. Geometry avoids
        # having to ship or fetch a fabric texture in the comparison viewer.
        vertices, faces = [], []
        for i in range(len(p)):
            for j in range(10):
                angle = 2 * pi * (j + 0.50 * (i % 2)) / 10
                perp = u[i] * cos(angle) + v[i] * sin(angle)
                tangent = v[i] * cos(angle) - u[i] * sin(angle)
                parallel = unit(p[(i + 1) % len(p)] - p[i - 1])
                gold = j % 2 == (i // 2) % 2
                if gold:
                    b = 0.46 * parallel + 0.31 * tangent
                    a = 0.30 * tangent - 0.24 * parallel
                else:
                    b = 0.5 * parallel - 0.33 * tangent
                    a = 0.35 * tangent + 0.22 * parallel
                q = p[i] + perp * 3.02
                vertices.append([q - a, q + b, q + a, q - b, q + perp * 0.19])
                faces.append(gold)
        for f in (True, False):
            vtx = np.asarray(vertices)[np.array(faces) == f].reshape(-1, 3)
            idx = np.arange(0, len(vtx), 5)[:, None, None] + np.array(
                [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]
            )
            stitch = tm.Trimesh(vtx, idx.reshape(-1, 3), process=False)
            if (np.cross(vtx[1] - vtx[0], vtx[4] - vtx[0]) @ (vtx[4] - vtx[:4].mean(0))) < 0:
                stitch.invert()
            put(
                "Sling gold flecks" if f else "Sling weave",
                "Thread" if f else "Braid",
                stitch,
                body=True,
            )
    put(
        "Sling keeper",
        "Tag",
        tube(
            [
                (-9.13, -184, -8.4),
                (-9.25, -184.5, -8.4),
                (-9.24, -203, -8.55),
                (-9.1, -203.5, -8.55),
            ],
            [3.05, 3.36, 3.36, 3.05],
            18,
        ),
        body=True,
    )
    put(
        "Sling tag",
        "Rubber",
        plate(rounded([(-12, -196), (-15, -176), (-9, -175), (-7.5, -196)], 0.6), -8.9, -8.55, 0.1),
        body=True,
    )


def export():
    scene = tm.Scene()
    for (part, mat), geoms in meshes.items():
        mesh = tm.util.concatenate(geoms)
        if any(
            w in part
            for w in (
                "webs",
                "pads",
                "plates",
                "collar",
                "yoke",
                "saddle",
                "fork",
                "medallion",
                "lettering",
                "washers",
                "hollow axles",
            )
        ):
            mesh = tm.graph.smooth_shade(mesh, angle=0.68, facet_minarea=25)
        mesh.metadata.clear()
        mesh.apply_scale(0.001)
        srgb, metallic, roughness = materials[mat]
        color = np.asarray(list(bytes.fromhex(srgb[1:]))) / 255.0
        linear = np.where(color <= 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4)
        rgba = np.append(np.round(255 * linear).astype(np.uint8), 255)
        pbr = tm.visual.material.PBRMaterial(
            name=mat, baseColorFactor=rgba, metallicFactor=metallic, roughnessFactor=roughness
        )
        mesh.visual = tm.visual.TextureVisuals(material=pbr)
        name = part + " - " + mat
        scene.add_geometry(mesh, node_name=name, geom_name=name)
    # Guard the fixed display scale and catch corrupt geometry before writing.
    for mesh in scene.geometry.values():
        if not (np.isfinite(mesh.vertices).all() and np.isfinite(mesh.vertex_normals).all()):
            raise ValueError("Non-finite vertex or normal in Friend reference")
    np.testing.assert_allclose(scene.extents[[0, 2]] * 1000, [62.3, 56], atol=0.02)
    print("bounds (mm)", scene.bounds * 1000)
    print(
        "without cord",
        np.array([m.bounds for n, m in scene.geometry.items() if not n.startswith("Sling")])[
            :, 0, :
        ].min(axis=0)
        * 1000,
    )
    print("triangles", sum(len(m.faces) for m in scene.geometry.values()))
    out = OUT / "Friend-2.glb"
    scene.export(out, include_normals=True)
    print(out, out.stat().st_size)


if __name__ == "__main__":
    head()
    stem()
    leads()
    thumb()
    cord()
    export()
