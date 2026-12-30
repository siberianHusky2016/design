"""Single-piece GRIGRI keychain. Dimensions are in mm, with +Z toward the front."""

import itertools
from dataclasses import dataclass
from functools import lru_cache
from math import pi

import manifold3d as md
import numpy as np
from scipy.interpolate import CubicSpline
from shapely import LineString, Polygon
from shapely.affinity import scale, translate

from design.core.geometry import circle, prism
from design.products.toytem.parts.geometry import post, smooth
from shared.cams.contours import rounded_plate

P = np.array([31.0, 87.0])  # Cover
C = np.array([28.0, 55.0])  # Cam
H = np.array([14.4, 20.2])  # Handle
E = np.array([42.8, 16.0])  # Keyring eye
DARK, ALLOY = "#272e38", "#b7c3ce"
ORANGE, STEEL = "#ff6927", "#d4dce3"
S = 0.43


@dataclass
class Part:
    name: str
    body: md.Manifold
    color: str
    group: str = "mini"


def slab(shape, z0, z1, top=0.0, foot=0.0):
    if top or foot:
        return rounded_plate(shape, z1 - z0, top, foot).translate((0, 0, z0))
    return prism(shape, z1 - z0, z0)


def cylinder(p, diameter, z0, z1):
    return post(diameter / 2, z0, z1, *p, sides=96)


def outline(knots, n=220):
    pts = np.array([*knots, knots[0]], dtype=float)
    t = np.r_[0, np.linalg.norm(np.diff(pts, axis=0), axis=1).cumsum()]
    spline = CubicSpline(t, pts, bc_type="periodic")
    return Polygon(spline(np.linspace(0, t[-1], n, endpoint=False)))


def fit(shape, x, y, width, height):
    a, b, c, d = shape.bounds
    return translate(
        scale(shape, width / (c - a), height / (d - b), origin=(a, b)), x - a, y - b
    )


# Hand-faired contours from front and rear views. Scale the common contours before adding keychain details.
PLATE = fit(
    outline(
        [
            (30, 99),
            (37, 97),
            (44, 87),
            (51, 75),
            (57, 60),
            (60, 43),
            (60, 26),
            (58, 13),
            (54, 6),
            (47, 2),
            (36, 1),
            (23, 4),
            (14, 10),
            (11, 20),
            (7, 39),
            (6, 55),
            (9, 71),
            (16, 84),
            (24, 95),
        ]
    ),
    5.8,
    0.8,
    54.2,
    99.0,
)
BACK = fit(
    outline(
        [
            (31, 99),
            (40, 94),
            (52, 73),
            (58, 53),
            (60, 29),
            (57, 10),
            (48, 2),
            (33, 1),
            (20, 6),
            (12, 15),
            (5, 35),
            (4, 56),
            (9, 74),
            (20, 92),
        ]
    ),
    3.0,
    0.0,
    56.8,
    101.0,
)
CAM = fit(
    outline(
        [
            (9, 91),
            (4, 83),
            (0, 68),
            (0, 55),
            (5.7, 43),
            (11, 37),
            (20, 33),
            (32, 34),
            (41, 40),
            (45, 49),
            (44, 61),
            (38, 69),
            (30, 77),
            (23, 88),
            (17, 93),
        ]
    ),
    0.0,
    10.0,
    45.7,
    62.0,
)
CAM = scale(CAM, 1, -1, origin="center")
KIDNEY = outline(
    [
        (15.8, 40),
        (15, 48),
        (16, 55),
        (18, 57),
        (20, 55),
        (21, 51),
        (24.7, 47),
        (24.4, 42),
        (22.7, 38),
        (19, 38),
    ],
    96,
)
EYE = fit(
    outline(
        [(0, 8), (6, 7), (9, 3), (6, -4), (0, -8), (-6, -6), (-9, 1), (-7, 6)], 100
    ),
    E[0] - 8.85,
    E[1] - 7.65,
    17.7,
    15.3,
)
LIP = LineString(
    smooth([(15.4, 24), (12.9, 35), (10.6, 49), (11.9, 63), (16.3, 76), (19.25, 82.75)])
).buffer(4.25, quad_segs=24)
BRIDGE = outline(
    [
        (36, 75),
        (43, 77),
        (50, 73),
        (55, 63),
        (58.7, 50),
        (57.9, 42),
        (50, 40),
        (39, 40),
        (35, 41),
        (37, 50),
        (37, 62),
    ],
    144,
)
GRIP = fit(
    outline(
        [
            (14, 8),
            (4, 13),
            (1, 29),
            (0, 46),
            (3, 62),
            (10, 79),
            (22, 95),
            (33, 102),
            (39, 102),
            (35, 97),
            (25, 87),
            (17, 75),
            (13, 64),
            (12, 55),
            (14, 47),
            (23, 37),
            (27, 28),
            (27, 16),
            (22, 10),
        ]
    ),
    0.1,
    6.2,
    38.4,
    96.8,
)
GRIP |= circle(28.0, *H)
GRIP = GRIP.buffer(1.3).buffer(-2.8).buffer(1.5)
GRIP = fit(GRIP, 0.1, 6.2, 38.4, 96.8)
SLIT = LineString([C, (40, 55)]).buffer(4.95, quad_segs=32)


def engrave(body):
    """Follow the sloped bridge and widen the rope groove over the layer steps."""
    from . import markings

    artwork = markings.plate() | markings.bridge()
    artwork = small(artwork | markings.artwork()["rope"].buffer(0.12))
    z, depth = 6.4, 0.6
    stencil = slab(artwork, z - depth - 0.01, 45)
    return body - (stencil - body.translate((0, 0, -depth)))


def crest():
    # Intersect the plan with a rounded ramp. This leaves a flat engraving land.
    yz = [
        (39, 32),
        (39, 33),
        (41, 33.5),
        (46, 36.9),
        (49, 38.1),
        (50.5, 38.2),
        (61, 38.2),
        (63, 37.9),
        (65, 37.2),
        (72, 33.2),
        (76, 32.8),
        (77, 32),
    ]
    ramp = prism(Polygon([(-z, y) for y, z in yz]), 65).rotate((0, 90, 0))
    return slab(BRIDGE, 32.3, 38.7, 1.4) ^ ramp


def small(shape):
    return scale(shape, S, S, origin=(0, 0))


@lru_cache(None)
def miniature():
    """One solid, split into three filament regions. All features build from below."""
    # Back the entire relief. The long handle becomes a narrow dark edge.
    outer = small(BACK | GRIP | PLATE | CAM).buffer(0.6).buffer(-0.6)
    middle = small(PLATE | CAM).buffer(0.5).buffer(-0.5)
    hole = cylinder(E * S, 6.6, -1, 11)
    back = slab(outer, 0, 2.4, 0, 0.62) - hole
    metal = slab(middle, 2.4, 4.6, 0.34) - hole
    face = slab(small(PLATE), 4.6, 6.4, 0.54)
    face += slab(small(LIP), 6.25, 9.8, 1.3)
    face += crest().translate((0, 0, -32.8)).scale((S, S, 0.4)).translate((0, 0, 6.4))
    face += slab(small(EYE.buffer(3.5)), 6.22, 7.4, 0.8)
    face -= hole
    face -= slab(small(KIDNEY | SLIT), 4.4, 6.6)
    face = engrave(face)
    for p, d in [(P, 4.65), (C, 4.1)]:
        rivet = slab(circle(d, *(p * S)), 4.6, 7.2, 0.66)
        face -= rivet
        metal += rivet
    return [
        Part("Back and handle", back, DARK, "mini"),
        Part("Cam and rivets", metal, ALLOY, "mini"),
        Part("Orange shell", face, ORANGE, "mini"),
    ]


def split_ring():
    """Two coils of 1.25 mm wire. The split ring is purchased hardware."""
    # The coil runs through the eye in the YZ plane. Its axis passes along X.
    a = np.linspace(0.12, 4 * pi - 0.12, 385)
    wire, r = 0.625, 9.375
    x = (a / (2 * pi) - 1) * 1.32
    path = np.c_[x + E[0] * S, E[1] * S - r + r * np.cos(a), 3.7 + r * np.sin(a)]
    normal = np.c_[np.zeros_like(a), np.cos(a), np.sin(a)]
    across = np.cross(np.gradient(path, axis=0), normal)
    across /= np.linalg.norm(across, axis=1)[:, None]
    t = np.arange(20) * pi / 10
    loops = path[:, None, :] + wire * (
        normal[:, None, :] * np.cos(t)[None, :, None]
        + across[:, None, :] * np.sin(t)[None, :, None]
    )
    rows = np.arange(loops.size // 3).reshape(len(a), -1)
    start, end = rows[:-1], rows[1:]
    start2, end2 = np.roll(start, -1, axis=1), np.roll(end, -1, axis=1)
    faces = np.stack([start, start2, end2, start, end2, end], axis=-1).reshape(-1, 3)
    for loop in [rows[0, ::-1], rows[-1]]:
        faces = np.vstack(
            [faces, [[loop[0], b, c] for b, c in itertools.pairwise(loop)]]
        )
    return md.Manifold(md.Mesh(loops.reshape(-1, 3).astype("f4"), faces.astype("u4")))
