"""Two GRIGRI souvenirs in mm. Front view, +Y up and +Z toward the viewer.

All parts are modeled in their assembled positions. The handle turns on
the cam. Its pin meets the chassis only near full extension. The two eyes take a display clip. A solid web blocks the rope channel.
"""

import itertools
from dataclasses import dataclass
from functools import lru_cache
from math import acos, atan2, cos, degrees, pi, radians, sin

import manifold3d as md
import numpy as np
from scipy.interpolate import CubicSpline
from shapely import LineString, Polygon, box
from shapely.affinity import rotate, scale, translate
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from design.core.geometry import circle, hexagon, prism, turn
from design.products.keychains.alpine.oring_b import band
from design.products.toytem.parts.geometry import loft, post, smooth
from design.products.toytem.parts.spring import sector
from shared.cams.contours import rounded_plate

P = np.array([31.0, 87.0])  # Cover
C = np.array([28.0, 55.0])  # Cam
H = np.array([14.4, 20.2])  # Handle
E = np.array([42.8, 16.0])  # Common center of the two clip eyes
SWING, THROW, UNFOLD = 135.0, 40.0, 174.0
CH = float(np.linalg.norm(H - C))
OUTWARD = degrees(atan2(*(H - C)[::-1]))
LUG_R, LUG_OFFSET, LUG_PHASE = 2.1, 14.8, 20.0
SHOULDER_R, SHOULDER_OFFSET, SHOULDER_PHASE = 4.25, 21.0, 38.0
SPRING_Z = 4.4
PIN_RADIUS, PIN_D = 14.0, 4.4
PIN_ANGLE = -15.0
RING_Z = 16.5
GUIDE = C + band.peg(1, 0)
GUIDE_BORE = 2.85
PIVOTS = {"cover": [*P, -SWING], "rotor": [*C, -THROW], "handle": [*H, UNFOLD]}
BLUE, DARK, ALLOY = "#008eca", "#272e38", "#b7c3ce"
ORANGE, STEEL = "#ff6927", "#d4dce3"
S = 0.43
CAM_INK = "#6a6e74"


@dataclass
class Part:
    name: str
    body: md.Manifold
    color: str
    group: str = "fixed"
    lift: float = 0
    flip: bool = False
    inside: bool = False


def xy(center, radius, angle):
    a = radians(angle)
    return center + radius * np.array([cos(a), sin(a)])


LUG = xy(H, LUG_OFFSET, OUTWARD + LUG_PHASE)
SHOULDER = xy(C, SHOULDER_OFFSET, OUTWARD - SHOULDER_PHASE)


def cam_limit(angle):
    """Greatest cam deflection reachable from rest at this handle angle.

    Relative to C, the pin runs on a circle of radius rho as the cam turns.
    Its first contact with the round frame shoulder limits the cam. Once the
    handle hits its own end wall, the two move as a rigid pair toward zero.
    """
    assert 0 <= angle <= UNFOLD
    a = radians(angle + LUG_PHASE)
    x, y = CH + LUG_OFFSET * cos(a), LUG_OFFSET * sin(a)
    rho = float(np.hypot(x, y))
    d = SHOULDER_R + LUG_R
    if rho >= SHOULDER_OFFSET + d:
        return THROW
    delta = acos((rho**2 + SHOULDER_OFFSET**2 - d**2) / (2 * rho * SHOULDER_OFFSET))
    return min(THROW, SHOULDER_PHASE + degrees(atan2(y, x) - delta))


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


def arc_slot(center, radius, start, end, pin, play=0.25):
    """Radial running clearance. Ends tangent to the nominal pin at the stops."""
    pad = np.degrees(2 * np.arcsin((play - 0.006) / (2 * radius))) * np.sign(
        end - start
    )
    path = [xy(center, radius, a) for a in np.linspace(start + pad, end - pad, 129)]
    return LineString(path).buffer(pin / 2 + play, quad_segs=24)


# Hand-faired contours from front and rear views. Both souvenirs share these curves.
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


def engrave(body, variant):
    """Cut a constant vertical depth into the plate and sloped thumb rest."""
    from . import markings

    artwork = markings.plate(variant) | markings.bridge(variant)
    if variant == "mini":
        # A slightly wider groove keeps the line visible over the layer
        # steps where the rope path crosses the sloped bridge.
        artwork = small(artwork | markings.artwork("mini")["rope"].buffer(0.12))
        z, depth = 6.4, 0.6
    else:
        z, depth = 32.8, 0.6
    # The stencil stays above the bearing surfaces and internal cavities.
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


def eye_tool(bottom, top):
    """Shared triangular bore with short flares at each printed face."""
    xy = np.asarray(orient(EYE).exterior.coords)[:-1]
    rings = []
    for z, factor in [
        (bottom - 0.2, 1.095),
        (bottom, 1.095),
        (bottom + 0.8, 1),
        (top - 0.8, 1),
        (top, 1.095),
        (top + 0.2, 1.095),
    ]:
        rings.append(np.column_stack((E + (xy - E) * factor, np.full(len(xy), z))))
    return loft(rings)


def front():
    body = slab(PLATE, 29.2, 32.8, 1.35, 0.6)
    body += slab(LIP, 32.35, 44, 3.25)
    body += crest()
    body += slab(EYE.buffer(3.4), 32.25, 34.8, 1.9)
    body -= eye_tool(29.2, 34.8)
    body -= slab(KIDNEY | SLIT, 28, 34)
    body = engrave(body, "full")
    body -= cylinder(P, 9.7, 28, 36)
    body -= slab(arc_slot(P, 9.25, -180, -180 + SWING, 3.2), 28.9, 31.4)
    return body


def frame_plan():
    """Open edge cutout for the moving handle axle and the pin at its heel.

    Remove the envelope for every independent pin position, then restore the
    round shoulder that limits the actual stroke. Leave clearance everywhere
    else. The area around the lower eye stays clear of the moving handle.
    """

    def sweep(start, end):
        return np.array([xy(C, CH, OUTWARD - a) for a in np.linspace(start, end, 81)])

    axle = LineString(sweep(0, THROW)).buffer(7.35, quad_segs=32)
    extremes = []
    for a in np.linspace(0, THROW, 81):
        center = xy(C, CH, OUTWARD - a)
        extremes.append(
            [
                xy(center, LUG_OFFSET, OUTWARD + LUG_PHASE + b - a)
                for b in np.linspace(0, UNFOLD, 90)
            ]
        )
    # A union of filled strips avoids a folded envelope at the inner turn.
    edges = np.array(extremes)
    swept = unary_union(
        [
            Polygon(np.vstack([x, y[::-1]])).buffer(0)
            for x, y in itertools.pairwise(edges)
        ]
    )
    window = swept.buffer(LUG_R + 0.55, quad_segs=32) | axle
    frame = BACK - window
    frame = max(getattr(frame, "geoms", [frame]), key=lambda p: p.area)
    frame = Polygon(frame.exterior).buffer(-1.25).buffer(1.25)
    return frame | circle(2 * SHOULDER_R, *SHOULDER)


def base():
    body = slab(frame_plan(), 11.8, 15.6)
    # Keep the closed end of the former rope channel solid. This baffle
    # follows the swept cam while the lower display clip is installed.
    sweep = unary_union(
        [rotate(CAM, -a, origin=tuple(C)) for a in np.linspace(0, THROW, 81)]
    )
    web = (box(13, 66, 46, 89) & BACK.buffer(-1.4)) - sweep.buffer(1.2)
    web = web.buffer(-1.0).buffer(1.0)
    body += slab(web, 15.3, 28.35)

    crown = (
        (circle(13.0, *P) | LineString([P, xy(P, 9.25, -180)]).buffer(3.4))
        .buffer(1.0)
        .buffer(-1.0)
    )
    body += slab(crown, 15.25, 29.2, 0.9)
    body += cylinder(P, 9.2, 29, 33.2)
    body += cylinder(xy(P, 9.25, -180), 3.2, 29, 31)
    tail = EYE.buffer(4.5)
    body += slab(tail, 15.3, 28.6, 1.6)
    spine = outline(
        [
            (50, 66),
            (54, 62),
            (58, 47),
            (58.5, 30),
            (56, 20),
            (50, 15),
            (47.8, 24),
            (48.8, 44),
        ],
        108,
    )
    body += slab(spine, 15.2, 28.5, 0.85)
    body -= eye_tool(11.8, 28.6)
    # The rotating cam bears on a thin land outside the rubber cavity.
    body += cylinder(C, 9.2, 15.4, 25.6)
    body += cylinder(C + band.peg(-1, 0), 2.2, 15.4, 17.0)
    body += slab(circle(24.4, *C) - circle(22.1, *C), 15.5, 17.2)
    body -= slab(
        arc_slot(C, PIN_RADIUS, PIN_ANGLE, PIN_ANGLE - THROW, PIN_D), 11.5, 17.4
    )
    for p in (P, C):
        body -= cylinder(p, 3.55, 11.0, 34)
        body -= hexagon(5.95, 3.0, 11.4).translate((*p, 0))
    return body - cylinder(GUIDE, GUIDE_BORE, 11.0, 16.0)


def drive_key():
    # Only one orientation seats with the flat toward the axle. The broad
    # shoulder, not the nut, sets the spacing of the handle and cam.
    x, y = H
    return circle(10.6, *H) & box(x - 6, y - 6, x + 6, y + 2.65)


def cam_letters():
    """Optional flush gray fill for the joined PRETZL mark on part 06."""
    from .markings import pretzl

    return Part("06 PRETZL", slab(pretzl(), 24.8, 25.4), CAM_INK, "rotor", 24)


def cam():
    from .markings import pretzl

    # Face down on the bed, with the stops, ring peg and handle axle upward.
    body = slab(CAM, 17.4, 25.4, 1.0, 1.5)
    body -= cylinder(C, 9.7, 17, 26)
    body += cylinder(C + band.peg(1, 0), 2.2, 16.0, 17.6)
    body += cylinder(xy(C, PIN_RADIUS, PIN_ANGLE), PIN_D, 13.0, 17.6)
    body += cylinder(H, 13.4, 11.4, 17.6)
    body += slab(drive_key(), 9.8, 11.6)
    body -= cylinder(H, 3.55, 9.0, 26.0)
    body -= hexagon(5.95, 3.0, 22.8).translate((*H, 0))
    body -= slab(pretzl(), 24.8, 25.6)
    outline_groove = CAM.buffer(-2.7) - CAM.buffer(-3.8)
    body -= slab(outline_groove, 24.8, 26)
    body -= slab(LineString([(7.1, 23), (8.1, 18.8), (14, 17)]).buffer(1.3), 24.5, 26)
    return body


def carrier():
    """The pin swings between these two radial walls on the moving cam."""
    from . import spring

    folded = OUTWARD + LUG_PHASE
    gap = degrees(np.arcsin((LUG_R + 0.008) / LUG_OFFSET))
    lo, hi = folded - gap, folded + UNFOLD + gap
    plan = circle(24.0, *H)
    for start, end in ((lo - 22, lo), (hi, hi + 22)):
        plan |= translate(sector(9.0, 17.1, start, end), *H)
    body = slab(plan, 8.2, 11.4)
    body -= slab(drive_key().buffer(0.22), 9.6, 12.0)
    body -= cylinder(H, 3.55, 7.8, 12.0)
    body += spring.hub_key().translate((*H, SPRING_Z))
    return body


def handle():
    from . import spring

    # The lower end of the grip grows into a single integral bearing pin.
    heel = LineString([H, LUG]).buffer(3.8, quad_segs=24)
    plan = (GRIP | heel).buffer(1.8).buffer(-1.8)
    body = slab(plan, 0, SPRING_Z, 0.45, 0.9)
    body += cylinder(LUG, 2 * LUG_R, SPRING_Z - 0.2, 15.0)
    body -= cylinder(H, 11.6, -1, 3.0)
    body -= cylinder(H, 7.5, -1, 5.0)
    body -= slab(translate(spring.tip_socket(), *H), SPRING_Z - 2.2, SPRING_Z + 0.1)
    groove = LineString(
        smooth([(8, 36), (6, 51), (10, 69), (17, 82), (27, 94)])
    ).buffer(2.3)
    body -= slab(groove, -1, 1.5)
    for x, y in [(18, 87), (21.3, 90.5), (24.6, 94), (28.1, 97.3)]:
        body -= slab(LineString([(x - 2, y), (x + 1, y - 3)]).buffer(0.55), -1, 0.8)
    return body


def sleeve():
    body = cylinder(H, 11.0, 0.0, 2.8) + cylinder(H, 7.0, 2.6, 8.2)
    return body - cylinder(H, 3.55, -0.1, 8.5) - cylinder(H, 6.6, -0.1, 1.8)


def washer(p, z, top):
    return slab(circle(14, *p), z, top, 0.65) - cylinder(p, 3.55, z - 0.2, top + 0.2)


@lru_cache(None)
def kit():
    from . import spring

    return [
        Part("01 Chassis", base(), DARK, inside=True),
        Part("02 Handle", handle(), DARK, "handle", -54),
        Part("03 Handle sleeve", sleeve(), ALLOY, "rotor", -69),
        Part("04 Hub plate", carrier(), ALLOY, "rotor", -19, True),
        Part(
            "05 Handle spring",
            spring.solid(0).translate((*H, SPRING_Z)),
            BLUE,
            "spring",
            -36,
        ),
        Part("06 Cam", cam(), ALLOY, "rotor", 24, True),
        Part("07 Cam washer", washer(C, 25.6, 27), ALLOY, lift=34),
        Part("08 Cover", front(), BLUE, "cover", 60),
        Part("09 Cover washer", washer(P, 33.2, 35.2), ALLOY, lift=74),
    ]


def guide_pin():
    """Temporary peg, inserted from the back. The cam peg pushes it out."""
    pin = cylinder(GUIDE, 8.0, 10.2, 11.8) + cylinder(GUIDE, 2.4, 11.6, 18.0)
    return Part("10 O-ring fitting pin - remove after assembly", pin, BLUE)


def hardware():
    """M3 button head screws and plain nuts. Threads shown at major diameter."""
    for name, p, seat, length, sign, nut_z, lift in [
        ("Cover", P, 35.2, 25, 1, 12.0, 86),
        ("Cam", C, 27.0, 16, 1, 12.0, 47),
        ("Handle", H, 1.8, 25, -1, 22.8, -84),
    ]:
        head = turn(
            [
                (0.0, -0.1),
                (2.85, -0.1),
                (2.85, 0.35),
                (2.72, 0.7),
                (2.36, 1.1),
                (1.80, 1.48),
                (1.38, 1.65),
                (0.0, 1.65),
            ]
        )
        head -= hexagon(2.0, 1.4, 0.62)
        head = head.scale((1, 1, sign)).translate((*p, seat + 0.1 * sign))
        bolt = head + cylinder(p, 3, *sorted([seat - sign * length, seat + sign * 0.1]))
        nut = hexagon(5.5, 2.4, nut_z) - cylinder(
            (0, 0), 3.12, nut_z - 0.1, nut_z + 2.5
        )
        group = "rotor" if name == "Handle" else "fixed"
        yield Part(name + " screw", bolt, STEEL, group, lift=lift)
        yield Part(
            name + " nut",
            nut.translate((*p, 0)),
            STEEL,
            group,
            lift=38 if name == "Handle" else -12,
        )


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
    face = engrave(face, "mini")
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
