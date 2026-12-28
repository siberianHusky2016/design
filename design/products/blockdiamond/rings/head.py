"""Independent 11 × 1 mm O-ring returns for the B4 double-axle head.

+Y points to the head. +Z points to the screw heads. Both halves share the
same assembly order from the bridge outward. The stud faces away from the
cable lane. The nut side is a mirror of the screw side.
"""

from functools import lru_cache
from math import asin, atan2, hypot, pi, sqrt

import manifold3d as md
import numpy as np
from shapely.geometry import LineString

from design.components.hardware import wire
from design.core.geometry import circle, hexagon, post, prism, turn

from .. import assembly as a
from .. import model as m

THICK = 3.40
PLANE = 13.60
PLAY = 0.15
BRIDGE = 4.80
CAP = 21.55
LAYERS = {-1: (8.50, PLANE), 1: (15.30, PLANE)}
RING_ID = 11.0
RING_D = 1.0
STUD_ARM = 13.0
ANGLE = -48.0
STUD_D = 3.8
LIP_D = 4.80
STUD_H = 2.50
GROOVE_D = 5.40
SEAT = 1.20
GROOVES = {-1: LAYERS[-1][0] - SEAT, 1: LAYERS[1][0] + THICK + SEAT}
INNER_END = LAYERS[-1][0] + THICK + PLAY
OUTER_START = LAYERS[1][0] - PLAY
RING_COLOR = "#873822"
RING_NAME = "19_return"
CENTER_LENGTH = pi * (RING_ID + RING_D)


def stud(t):
    """Stud center for the right-hand lobe in the assembly's XY plane."""
    return m.polar(STUD_ARM, ANGLE - m.SWEEP * t) - [m.HALF, 0]


@lru_cache(None)
def outline():
    """Carry the stud on a rounded tab rather than the prior narrow roller heel."""
    x, y = stud(0)
    web = LineString([(x, y), (x - 1.0, -2.4)]).buffer(3.30, quad_segs=22)
    rim = m.outline()
    # Keep the release stop, windows and crown ports from the original B4.
    blank = m.Polygon(rim.exterior)
    shape = (blank | web).buffer(1.20, quad_segs=20).buffer(-1.20, quad_segs=20)
    for hole in rim.interiors:
        shape -= m.Polygon(hole)
    assert shape.is_valid and len(shape.interiors) == len(rim.interiors)
    return shape


@lru_cache(None)
def lobe():
    """Local base at z=0. Stud and lip point up. Wire enters from below."""
    x, y = m.cable_eye(0)
    c, s = m.polar(1, m.START)
    groove = wire.ports(m.CROWN_DEPTH).transform(
        wire.axes_matrix([c, s, 0], [-s, c, 0], [0, 0, 1], [x, y, 0])[:3]
    )
    pin = turn(
        [
            (0, -0.06),
            (2.28, -0.06),
            (2.20, 0),
            (STUD_D / 2, 0.30),
            (STUD_D / 2, 1.80),
            (LIP_D / 2, 2.30),
            (LIP_D / 2, STUD_H),
            (0, STUD_H),
        ]
    )
    return (prism(outline(), THICK) - groove) + pin.translate([*stud(0), THICK])


@lru_cache(None)
def bushing(sign):
    """Print both bushing types with the broad shoulder on the plate."""
    extent, flange = (
        (INNER_END - BRIDGE, LAYERS[-1][0] - PLAY - BRIDGE)
        if sign == -1
        else (CAP - OUTER_START, CAP - LAYERS[1][0] - THICK - PLAY)
    )
    center = flange - (SEAT - PLAY)
    ri = m.BORE / 2
    # Two 0.1 mm-slice-friendly ramps locate the ring on the smooth shaft.
    profile = [
        (ri, 0),
        (3.50, 0),
        (3.50, center - 1.00),
        (GROOVE_D / 2, center - 0.36),
        (GROOVE_D / 2, center + 0.36),
        (3.50, center + 1.00),
        (3.50, flange),
        (m.AXLE_R, flange),
        (m.AXLE_R, extent),
        (ri, extent),
    ]
    return turn(profile)


@lru_cache(None)
def shield():
    sweep = LineString([stud(t) for t in np.linspace(0, 1, 47)]).buffer(
        3.35, quad_segs=20
    )
    shield = (sweep | circle(8.8, m.HALF, 0)).convex_hull
    return shield


@lru_cache(None)
def cap(nut):
    """Recess both ends. A thin, flat extension hides the entire outer ring."""
    lip = 4.15 if nut else 3.1
    land = m.HEAD_SEAT - CAP
    main = m.bar([(-m.HALF, 0), (m.HALF, 0)], 5.9)
    # The outer return is a simple loop. The convex hull of its two contact
    # arcs encloses both straight segments for every angle between the stops.
    g = prism(main, land + lip) + prism(shield(), 1.3)
    g = m.main_holes(g)
    for side in m.SIDES:
        pocket = (
            hexagon(8.36, lip + 1, land).rotate((0, 0, 30))
            if nut
            else post(7.6, lip + 1, land)
        )
        g -= pocket.translate((side * m.HALF, 0, 0))
    return g


@lru_cache(None)
def designs():
    return {
        "06_right": m.Part(lobe(), 2, "blue"),
        "07_left": m.Part(lobe().mirror([1, 0, 0]), 2, "blue"),
        "08_inner_bush": m.Part(bushing(-1), 4, "white"),
        "09_axle_spacer": m.Part(
            post(7.0, OUTER_START - INNER_END, hole=m.BORE), 4, "white"
        ),
        "10_outer_bush": m.Part(bushing(1), 4, "white"),
        "11_head_cap": m.Part(cap(False), 1, "black"),
        "12_nut_cap": m.Part(cap(True).mirror([1, 0, 0]), 1, "black"),
    }


def path_length(t):
    """Exact neutral-axis length for a taut belt around circular seats."""
    a0 = (STUD_D + RING_D) / 2
    a1 = (GROOVE_D + RING_D) / 2
    x, y = stud(t)
    d = hypot(m.HALF - x, y)
    e = a1 - a0
    return 2 * sqrt(d * d - e * e) + pi * (a0 + a1) + 2 * e * asin(e / d)


@lru_cache(maxsize=64)
def _arcs(t):
    r0, r1 = (STUD_D + RING_D) / 2, (GROOVE_D + RING_D) / 2
    a0 = stud(t)
    a1 = np.array([m.HALF, 0.0])
    dx, dy = a1 - a0
    initial = atan2(dy, dx)
    half = np.arccos((r0 - r1) / hypot(dx, dy))
    points = []
    normals = []
    for center, r, lo, hi in ((a0, r0, half, 2 * pi - half), (a1, r1, -half, half)):
        a = np.linspace(initial + lo, initial + hi, 85)
        n = np.stack([np.cos(a), np.sin(a)], axis=1)
        points.append(center + n * r)
        normals.append(n)
    return np.vstack(points), np.vstack(normals)


def ring_path(t, side, sign):
    """Closed centerline, 171 points, with first point repeated at the end."""
    p, _ = _arcs(t)
    xyz = np.column_stack(
        [sign * p[:, 0], p[:, 1], np.full(len(p), side * GROOVES[sign])]
    )
    return np.vstack([xyz, xyz[0]])


@lru_cache(maxsize=64)
def _ring(t):
    """Watertight swept tube with the specified undeformed 1 mm section.

    The 0.001 mm tessellation allowance keeps the inscribed chords off the
    studs and grooves. Path dimensions use the analytic tangents above.
    """
    path, normals = _arcs(t)
    n = 12
    theta = np.arange(n) * 2 * pi / n
    r = RING_D / 2
    xyz = np.zeros((len(path), n, 3))
    xyz[:, :, :2] = (
        path[:, None, :]
        + normals[:, None, :] * (r * np.cos(theta) + 0.001)[None, :, None]
    )
    xyz[:, :, 2] = r * np.sin(theta)
    a0 = np.arange(n * len(path)).reshape((-1, n))
    b0 = np.roll(a0, -1, axis=1)
    a1, b1 = np.roll(a0, -1, axis=0), np.roll(b0, -1, axis=0)
    f = np.vstack(
        [np.stack(t, axis=-1).reshape(-1, 3) for t in [(a0, a1, b1), (a0, b1, b0)]]
    )
    ring = md.Manifold(md.Mesh(xyz.reshape(-1, 3).astype("f4"), f.astype("u4")))
    assert ring.status() == md.Error.NoError and ring.volume() > 0
    return ring


def ring(t, side, sign):
    return m.reflect(_ring(t), 0, sign).translate((0, 0, side * GROOVES[sign]))


def build(t, play=0.0):
    """All head solids except the fixed bridge. Play is outward from center."""
    parts = []
    D = designs()
    for side in m.SIDES:
        for sign, (z, _) in LAYERS.items():
            shift = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            # The two pin-up prints on each side are identical. Turn one
            # over so its stud points away from the central wire lane.
            key = "06_right" if side == 1 else "07_left"
            blank = D[key].solid
            if side * sign < 0:
                blank = blank.rotate((0, 180, 0))
            pivot = -sign * m.HALF
            plane = side * (z + shift + (THICK if sign == -1 else 0))
            mounted = (
                blank.translate((-pivot, 0, 0))
                .rotate((0, 0, -sign * m.SWEEP * t))
                .translate((pivot, 0, plane))
            )
            parts.append(a.Item(key, mounted, m.BLUE, "fan", side, sign))
            parts.append(
                a.Item(RING_NAME, ring(t, side, sign), RING_COLOR, "ring", side, sign)
            )
        for x in (-m.HALF, m.HALF):
            for n, z in [
                ("08_inner_bush", BRIDGE),
                ("09_axle_spacer", INNER_END),
                ("10_outer_bush", CAP),
            ]:
                solid = D[n].solid
                if (n == "10_outer_bush") != (side < 0):
                    solid = solid.rotate((0, 180, 0))
                parts.append(
                    a.Item(n, solid.translate((x, 0, side * z)), m.WHITE, "fixed", side)
                )
        cap_key = "11_head_cap" if side == 1 else "12_nut_cap"
        cover = D[cap_key].solid
        if side < 0:
            cover = cover.rotate((0, 180, 0))
        parts.append(
            a.Item(cap_key, cover.translate((0, 0, side * CAP)), m.BLACK, "fixed", side)
        )
    for x in (-m.HALF, m.HALF):
        for label, solid in zip(
            ("14_axle_screw", "15_axle_nut"), a.lateral_screw(), strict=True
        ):
            parts.append(a.Item(label, solid.translate((x, 0, 0)), m.STEEL))
    return parts
