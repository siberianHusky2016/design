"""Independent visual study of the 1.50 Totem Cam, in its open catalogue pose.

Run this script only when revising the reference. No print geometry, kit code,
or mechanism solver is used. See dimensions.json for the source photographs.
All construction coordinates are mm. The exported glTF uses metres.
"""

from math import pi
from pathlib import Path

import mapbox_earcut
import numpy as np
import trimesh as tm
from PIL import Image
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from trimesh.visual.material import PBRMaterial

ROOT = Path(__file__).resolve().parent
scene = tm.Scene()


def material(name, color, metal=0, rough=0.5, **kwargs):
    return PBRMaterial(
        name=name,
        baseColorFactor=[*bytes.fromhex(color), 255],
        metallicFactor=metal,
        roughnessFactor=rough,
        **kwargs,
    )


alloy = material("Brushed alloy", "c5c5c2", 0.58, 0.46)
edge = material("Polished edges", "dededb", 0.66, 0.34)
wire = material("Wire rope", "a29f9c", 0.55, 0.43)
steel = material("Hardened steel", "676669", 0.68, 0.33)
polymer = material("Moulded grip", "28262a", 0.02, 0.63)
boot = material("Rubber boots", "1b191e", 0, 0.59)
jacket = material("Cable jackets", "1e1c21", 0.06, 0.34)
red = material("Red trigger sheaths", "c62229", 0.04, 0.37)
ink = material("Screen print", "e7e7e6", 0, 0.68)


def add(name, pieces, mat, uv=None):
    mesh = tm.util.concatenate(pieces) if isinstance(pieces, list) else pieces
    mesh.apply_scale(0.001)
    mesh.visual = tm.visual.TextureVisuals(uv=uv, material=mat)
    # Export explicit normals so GLB viewers agree on the bevels and facets.
    assert np.isfinite(mesh.vertex_normals).all()
    scene.add_geometry(mesh, node_name=name, geom_name=name)


def curve(points, count, closed=False):
    points = np.array(points, dtype=float)
    if closed:
        points = np.vstack([points, points[0]])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    f = CubicSpline(d, points, bc_type="periodic" if closed else "natural")
    return f(np.linspace(0, d[-1], count, endpoint=not closed))


def normalize(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-9)


def strip(m, n, closed=True):
    # Counterclockwise ring, then next ring in the positive axial direction.
    a = np.arange(m * n).reshape(m, n)[:-1]
    b = np.roll(a, -1, axis=1)
    if not closed:
        a, b = a[:, :-1], b[:, :-1]
    return np.vstack(
        [np.stack([a, b, a + n], axis=2).reshape(-1, 3), np.stack([b, b + n, a + n], axis=2).reshape(-1, 3)]
    )


def loft(rings, caps=False):
    m, n = rings.shape[:2]
    mesh = tm.Trimesh(rings.reshape(-1, 3), strip(m, n), process=False)
    if not caps:
        return mesh
    faces = np.array([[0, i, i + 1] for i in range(1, n - 1)])
    return tm.util.concatenate(
        [
            mesh,
            tm.Trimesh(rings[0], faces[:, ::-1], process=False),
            tm.Trimesh(rings[-1], faces, process=False),
        ]
    )


def tube(path, radius, sides=12, ref=None):
    pts = np.array(path, dtype=float)
    t = normalize(np.gradient(pts, axis=0))
    if ref is None:
        ref = np.eye(3)[np.abs(t).max(axis=0).argmin()]
    u = normalize(np.cross(t, ref))
    v = np.cross(t, u)
    a = np.arange(sides) * 2 * pi / sides
    rings = u[:, None] * np.cos(a)[None, :, None] + v[:, None] * np.sin(a)[None, :, None]
    return loft(pts[:, None] + rings * np.asarray(radius).reshape(-1, 1, 1), caps=True)


def button(x, y, z, r, h, axis="z"):
    t = np.arange(36) * pi / 18
    rings = []
    for k, f in [(-0.5, 0.85), (-0.42, 1), (0.3, 1), (0.48, 0.92), (0.5, 0.8)]:
        p = np.c_[np.cos(t) * r * f, np.sin(t) * r * f, np.full(len(t), k * h)]
        rings.append(p if axis == "z" else p[:, [2, 0, 1]])
    return loft(np.array(rings) + [x, y, z], caps=True)


def plate(shape, thick, bevel, center, axis="z"):
    """Extrude a rounded die cut, with the same edge treatment in each bore."""
    shape = orient(shape, 1)
    rims = [np.array(ring.coords[:-1]) for ring in [shape.exterior, *shape.interiors]]
    facets, top = [], []
    for p in rims:
        dt = normalize(np.roll(p, -1, axis=0) - p)
        normal = normalize(dt + np.roll(dt, 1, axis=0))[:, [1, 0]] * [-1, 1]
        rings = []
        for z, offset in [
            (-thick / 2, bevel),
            (-thick / 2 + 0.293 * bevel, 0.293 * bevel),
            (-thick / 2 + bevel, 0),
            (thick / 2 - bevel, 0),
            (thick / 2 - 0.293 * bevel, 0.293 * bevel),
            (thick / 2, bevel),
        ]:
            rings.append(np.c_[p + normal * offset, np.full(len(p), z)])
        facets.append(loft(np.array(rings)))
        top.append(rings[-1])
    vv = np.vstack(top)
    ends = np.cumsum([len(r) for r in rims], dtype=np.uint32)
    ff = mapbox_earcut.triangulate_float64(np.ascontiguousarray(vv[:, :2]), ends).reshape(-1, 3)
    facets += [tm.Trimesh(vv, ff, process=False), tm.Trimesh(vv * [1, 1, -1], ff[:, ::-1], process=False)]
    mesh = tm.util.concatenate(facets)
    if axis == "y":  # Drawing coordinates are X and -Z.
        mesh.vertices = mesh.vertices[:, [0, 2, 1]] * [1, 1, -1]
    if axis == "x":  # Drawing coordinates are -Z and Y.
        mesh.vertices = mesh.vertices[:, [2, 1, 0]] * [1, 1, -1]
    mesh.apply_translation(center)
    return mesh


def disk(x, y, r):
    return Point(x, y).buffer(r, quad_segs=10)


def lobe():
    # Profile landmarks and window positions taken from the near-axial view.
    # Closely spaced transverse V grooves interrupt only the working arc.
    arc = curve(
        [
            (-26.1, -10.35),
            (-25.72, -6.2),
            (-24.38, -1.48),
            (-21.85, 3.3),
            (-18.24, 7.55),
            (-13.04, 11.43),
            (-7.52, 13.72),
            (-2.5, 14.15),
            (1.65, 13.3),
        ],
        40 * 4 + 1,
    )
    recess = normalize(np.gradient(arc, axis=0))[:, [1, 0]] * [1, -1]
    arc[2::4] += recess[2::4] * 0.31
    arc[1::4] += recess[1::4] * 0.02
    arc[3::4] += recess[3::4] * 0.02
    tail = curve(
        [
            (1.65, 13.3),
            (7, 11.8),
            (12.6, 10.1),
            (14.3, 8.8),
            (15.6, 6.25),
            (17, 1.2),
            (16.95, -4.65),
            (14.5, -8.23),
            (9.65, -11),
            (4.4, -12.15),
            (-1.3, -10.6),
            (-9, -10.6),
            (-22.4, -11.6),
            (-25.25, -11.5),
            (-26.1, -10.35),
        ],
        94,
    )
    shape = Polygon(np.vstack([arc, tail[1:-1]]))
    for x, y, r in [(-14.7, -3.1, 3.55), (-7.55, 6.4, 3.25), (8.8, -3.5, 2.02), (0, 0, 3.34)]:
        hole = disk(x, y, r)
        if x < -10:
            hole = LineString([(x - 0.75, y), (x + 0.75, y)]).buffer(r, quad_segs=10)
        shape = shape.difference(hole)
    return shape


def head():
    base = lobe()
    for side in (-1, 1):
        for outer in (True, False):
            z = side * (16.6 if outer else 7.8)
            s = 1 if outer else -1
            side_name = "Front" if side > 0 else "Back"
            name = f"{side_name} {'outer' if outer else 'inner'} lobe"
            # A deep channel in the upper edge receives the steel cable.
            relief = Polygon(
                [(1, 7), (6.5, 6), (10, 3.9), (15, -4), (25, -7), (25, 22), (-10, 22), (-10, 11), (-5, 10)]
            )
            slices = [plate(base, 2.58, 0.04, (0, 0, z + d)) for d in (-2.57, 2.57)]
            slices.append(plate(base.difference(relief), 2.58, 0.04, (0, 0, z)))
            metal = tm.util.concatenate(slices)
            if s < 0:
                metal.apply_transform(np.diag([-1.0, 1.0, 1.0, 1.0]))
            add(name, metal, alloy)
            add(
                name + " hardware",
                [button(x * s, y, z, r, 9.35) for x, y, r in [(-18.35, 5.4, 1.05), (9.85, 5.65, 1.8)]],
                edge,
            )
    add("Single axle", tube([(0, 0, -22.1), (0, 0, 22.1)], 3.18, 36), steel)
    for side in (-1, 1):
        add(
            f"Axle cap {side}",
            [button(0, 0, side * 21.42, 4.48, 1.88), button(0, 0, side * 12.2, 4.91, 1.0)],
            edge,
        )
        add(f"Axle recess {side}", button(0, 0, side * 22.38, 3.05, 0.15), wire)
    neck = curve(
        [
            (-5.25, 0),
            (-3.9, -9.6),
            (-3.2, -29),
            (-3.2, -35),
            (3.2, -35),
            (3.2, -29),
            (3.9, -9.6),
            (5.25, 0),
            (3.8, 4),
            (0, 5.3),
            (-3.8, 4),
        ],
        84,
        True,
    )
    add("Axle carrier", plate(Polygon(neck), 7.6, 1.15, (0, 0, 0)), alloy)


def rope(path, radius=0.94):
    p = curve(path, 45)
    t = normalize(np.gradient(p, axis=0))
    u = normalize(np.cross(t, [0, 0, 1]))
    v = np.cross(t, u)
    phase = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))] * 0.58
    strands = [tube(p, radius * 0.67, 8)]
    for shift in np.arange(6) * pi / 3:
        a = (phase + shift)[:, None]
        strands.append(
            tube(p + radius * 0.64 * (u * np.cos(a) + v * np.sin(a)), radius * 0.37, 6, ref=[0, 0, 1])
        )
    return tm.util.concatenate(strands)


def bridge_and_wires():
    outline = curve(
        [
            (-7.55, -16.9),
            (-7.38, -8.35),
            (-5.7, 0),
            (-7.38, 8.35),
            (-7.55, 16.9),
            (-6.4, 19.8),
            (0, 20.6),
            (6.4, 19.8),
            (7.55, 16.9),
            (7.38, 8.35),
            (5.7, 0),
            (7.38, -8.35),
            (7.55, -16.9),
            (6.4, -19.8),
            (0, -20.6),
            (-6.4, -19.8),
        ],
        116,
        True,
    )
    guide = Polygon(outline)
    for side in (-1, 1):
        for s in (-1, 1):
            z = side * (15.8 if s == 1 else 9.2)
            guide = guide.difference(disk(s * 2, z, 2.22))
            guide = guide.difference(disk(-s * 4.82, z, 1.71))
            label = f"{'Front' if side > 0 else 'Rear'} {'outer' if s > 0 else 'inner'}"
            load = [
                (-3 * s, 10.4, z + side * 0.75),
                (3.3 * s, 9.2, z + side * 0.75),
                (8.8 * s, 7.25, z + side * 0.75),
                (12 * s, 3.5, z + side * 0.75),
                (11.7 * s, -3, z + side * 0.75),
                (7.7 * s, -16.5, z + side * 0.35),
                (2 * s, -34, z),
                (2 * s, -36, z),
            ]
            add(label + " load wire", rope(load, 1.13), wire)
            follower = [
                (-18.45 * s, 5.3, z - side * 4.15),
                (-17.32 * s, 1.9, z - side * 4.25),
                (-12.8 * s, -11.5, z - side * 3.0),
                (-7.5 * s, -24, z - side * 0.72),
                (-4.82 * s, -34, z),
            ]
            add(label + " trigger wire", rope(follower, 0.84), wire)
            add(
                label + " ferrules",
                [
                    tube([(-4.82 * s, -34, z), (-4.82 * s, -45.8, z)], 1.46),
                    tube([(2 * s, -35, z), (2 * s, -65.1, z)], 1.01),
                    tube([(2 * s, -64, z), (2 * s, -64.5, z), (2 * s, -83, z)], [1.98, 2.24, 2.35], 20),
                ],
                alloy,
            )
            a = np.linspace(0, 42 * pi, 21 * 14 + 1)
            helix = np.c_[2 * s + 1.76 * np.cos(a), np.linspace(-36.75, -64.22, len(a)), z + 1.76 * np.sin(a)]
            add(label + " spring", tube(helix, 0.218, 7, [0, 1, 0]), steel)
            sleeve = [
                (-4.82 * s, -45.65, z),
                (-5.2 * s, -61, z),
                (-5.76 * s, -75, z),
                (-5.9 * s, -86, z),
                (-4 * s, -90.0, z),
                (0, -91.7, z),
            ]
            add(label + " red sheath", tube(curve(sleeve, 33), 1.54, 16, [0, 0, 1]), red)
    add("Wire guide", plate(guide, 6.1, 0.48, (0, -34.25, 0), "y"), polymer)


def trigger():
    # Across the axle rather than across the working faces, with a hollow waist.
    half = [
        (0, -77.25),
        (4.05, -78.42),
        (8.47, -82.03),
        (13.69, -85.1),
        (19.23, -85.42),
        (24.15, -83.38),
        (27.49, -81.75),
        (29, -82.6),
        (28.53, -85.7),
        (25.36, -90.35),
        (19.65, -94.73),
        (13.88, -95.09),
        (7.67, -92.5),
        (0, -91.94),
    ]
    p = Polygon(curve(half + [(-x, y) for x, y in half[-2:0:-1]], 180, True))
    outer = [plate(p, 2.32, 0.75, (s * 7.46, 0, 0), "x") for s in [-1, 1]]
    wings = []
    for s in [-1, 1]:
        wing = p.intersection(
            Polygon([(s * 5, -87), (s * 20, -80), (s * 32, -77), (s * 32, -100), (s * 5, -100)])
        )
        wings.append(plate(wing, 13.05, 0.56, (0, 0, 0), "x"))
    spine = plate(
        p.intersection(Polygon([(-12, -98), (12, -98), (12, -75), (-12, -75)])), 1.6, 0.37, (0, 0, 0), "x"
    )
    add("Winged trigger", [*outer, *wings, spine], polymer)
    dots = []
    for side in (-1, 1):
        for z in np.arange(19.8, 26.01, 1.95):
            top = p.intersection(LineString([(z, -100), (z, -70)])).bounds[3]
            for x in np.arange(-4.4, 4.6, 2.2):
                dot = tm.creation.icosphere(subdivisions=1, radius=0.47)
                dots.append(dot.apply_translation((x, top + 0.13, z * side)))
    add("Finger texture", dots, boot)
    # Two curved strokes and a circular dot of the Totem mark.
    symbol = []
    for face in [-1, 1]:
        for pts in [
            [(-3.7, 2.8), (-1.4, 2.73), (0.35, 2.05), (1.25, 1.07), (1.8, 0.19)],
            [(3.5, -2.8), (1.0, -2.76), (-0.8, -2.16), (-1.58, -1.12), (-1.82, -0.45)],
        ]:
            symbol.append(
                tube(
                    curve([(face * 8.66, 1.19 * y - 84.36, -x * face * 1.04) for x, y in pts], 20),
                    0.26,
                    8,
                    [1, 0, 0],
                )
            )
        symbol.append(button(face * 8.66, -84.36, 0, 0.59, 0.12, "x"))
    add("Trigger insignia", symbol, ink)


def lower():
    for side in (-1, 1):
        legs = []
        sleeves = []
        for s in [-1, 1]:
            path = [
                (2 * s, -82, side * (12.5 + 3.3 * s)),
                (2.35 * s, -93.8, side * (9 + 1.5 * s)),
                (3.2 * s, -108, side * (9.8 + 1.2 * s)),
                (4.2 * s, -125, side * (12.8 + 0.94 * s)),
                (5.1 * s, -144, side * (18.0 + 0.6 * s)),
                (5.9 * s, -154, side * 20.5),
            ]
            legs.append(tube(curve(path, 32), 2.3, 16))
            sleeves.append(
                tube(
                    [
                        (4.94 * s, -143.1, side * (17.8 + 0.7 * s)),
                        (5.14 * s, -144.4, side * (18.3 + 0.6 * s)),
                        (5.29 * s, -148.4, side * 19.1),
                        (5.4 * s, -149.7, side * 19.35),
                    ],
                    [2.6, 3.05, 3.65, 3.65],
                    18,
                )
            )
        loop = [
            (-5.9, -153.5, side * 20.4),
            (-6.3, -161, side * 22.14),
            (-5.55, -167.7, side * 23.56),
            (-3.25, -171.12, side * 24.1),
            (0, -172.3, side * 24.2),
            (3.25, -171.12, side * 24.1),
            (5.55, -167.7, side * 23.56),
            (6.3, -161, side * 22.14),
            (5.9, -153.5, side * 20.4),
        ]
        add(f"Jacketed stem {side}", legs, jacket)
        add(f"Lower eye {side}", tube(curve(loop, 48), 2.65, 18, [0, 0, 1]), jacket)
        add(f"Eye ferrules {side}", sleeves, boot)
        landing = LineString([(-5.25, 0), (5.25, 0)]).buffer(4.15, quad_segs=10)
        add(f"Eye keeper {side}", plate(landing, 4.09, 0.61, (0, -151.2, side * 19.93), "y"), polymer)
    arch = curve(
        [
            (0, -151.25, -19.9),
            (0, -148.8, -13.4),
            (0, -145.7, -7),
            (0, -144.7, 0),
            (0, -145.7, 7),
            (0, -148.8, 13.4),
            (0, -151.25, 19.9),
        ],
        55,
    )
    pad = tube(arch, 2.1, 18, [1, 0, 0])
    pad.vertices[:, 0] *= 1.7
    add("Thumb bridge", pad, polymer)


def sling():
    # A folded continuous webbing loop, seen edge-on where it wraps both eyes.
    # The last three coordinates are section width directions at each station.
    half = [
        (-47, -74, 0, 0.35, 0.85, 0),
        (-46, -79, 10, 0.68, 0.67, 0),
        (-41, -94, 17, 0.85, 0.54, 0.1),
        (-30, -118, 21, 0.8, 0.5, 0.18),
        (-18, -147, 22.7, 0.78, 0.58, 0.18),
        (-11, -159.5, 23.5, 0.42, 1, 0),
        (-8, -161.8, 26.2, 0, 1, 0),
        (-4, -162.4, 26.5, 0, 1, 0),
        (-2.45, -162.35, 23.45, 0, 1, 0),
        (-3.1, -161.4, 20, 0.25, 1, 0),
        (-9.7, -157.5, 17.2, 0.42, 1, -0.2),
        (-20, -141.2, 16.6, 0.66, 0.85, -0.3),
        (-30, -117, 13, 0.7, 0.8, -0.1),
        (-32.5, -111.4, 7, 0.5, 0.9, 0),
        (-33.5, -109.9, 0, 0.5, 0.9, 0),
    ]
    stations = np.array(half + [(x, y, -z, a, b, -c) for x, y, z, a, b, c in half[-2:0:-1]])
    closed = np.vstack([stations, stations[0]])
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed[:, :3], axis=0), axis=1))]
    f = CubicSpline(length, closed, bc_type="periodic")
    dist = np.linspace(0, length[-1], 370)
    pts = f(dist)
    t = normalize(f(dist, 1)[:, :3])
    v = normalize(np.cross(t, pts[:, 3:]))
    u = np.cross(v, t)
    # Outer perimeter of a gently rounded 10 mm by 1.24 mm ribbon section.
    profile = np.array(
        [
            (-4.75, -0.62),
            (4.75, -0.62),
            (5, -0.36),
            (5, 0.36),
            (4.75, 0.62),
            (-4.75, 0.62),
            (-5, 0.36),
            (-5, -0.36),
            (-4.75, -0.62),
        ]
    )
    rings = pts[:, None, :3] + profile[None, :, 0:1] * u[:, None] + profile[None, :, 1:2] * v[:, None]
    geom = tm.Trimesh(rings.reshape(-1, 3), strip(len(rings), len(profile), False), process=False)
    uv = np.stack(np.meshgrid((profile[:, 0] + 5) / 10, dist / length[-1]), axis=-1).reshape(-1, 2)
    # Warp and weft are generated here. The catalogue images are not embedded.
    y, x = np.mgrid[0:2048, 0:128]
    q = x / 128 * 10
    p = y / 2048 * 314 + 0.52 * (q % 1)
    rows = (np.floor(p) + np.floor(q)) % 2 == 0
    raised = 0.76 + 0.24 * np.sin((q % 1) * pi) ** 0.4
    thread = 0.74 + 0.26 * np.sin((p % 1) * pi) ** 0.46
    lines = y / 2048
    bartack = (abs(lines - 0.5) < 0.087) & ((lines * 135 % 1) < 0.42)
    bright = ((q >= 1) & (q < 9) & rows) | bartack
    fabric = np.where(bright[:, :, None], [220, 212, 208], [143, 6, 45])
    texture = Image.fromarray((fabric * (thread * raised)[:, :, None]).astype(np.uint8))
    add(
        "Sling woven loop",
        geom,
        material("Garnet webbing", "ffffff", 0, 0.91, baseColorTexture=texture, doubleSided=True),
        uv,
    )
    # Folded woven label at the overlap, with a small pale maker's mark.
    label = [(-3.8, 0), (3.8, 0), (3.8, 14), (-3.8, 14)]
    tag = plate(Polygon(label), 0.48, 0.12, (0, 0, 0))
    mark = []
    for path in [
        [(-2.6, 10.4), (-1, 10.35), (0.24, 9.81), (1.21, 8.4)],
        [(2.6, 6.6), (1, 6.65), (-0.24, 7.19), (-1.21, 8.6)],
    ]:
        mark.append(tube(curve([(x, y, 0.27) for x, y in path], 12), 0.18, 7, [0, 0, 1]))
    mark.append(button(0, 8.5, 0.31, 0.36, 0.15))
    print_mark = tm.util.concatenate(mark)
    for mesh in [tag, print_mark]:
        mesh.apply_transform(tm.transformations.rotation_matrix(-0.23, [0, 1, 0]))
        mesh.apply_transform(tm.transformations.rotation_matrix(0.38, [1, 0, 0]))
        mesh.apply_translation((-30.2, -117, 13))
    add("Sling label", tag, boot)
    add("Sling label ink", print_mark, ink)


def linear_colors(tree):
    # Trimesh stores material factors as bytes. glTF expects linear values.
    for item in tree["materials"]:
        pbr = item["pbrMetallicRoughness"]
        rgb = np.array(pbr["baseColorFactor"][:3])
        pbr["baseColorFactor"][:3] = np.where(
            rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4
        ).tolist()


def build():
    head()
    bridge_and_wires()
    trigger()
    lower()
    sling()
    scene.export(ROOT / "Totem-1.50.glb", include_normals=True, tree_postprocessor=linear_colors)


if __name__ == "__main__":
    build()
