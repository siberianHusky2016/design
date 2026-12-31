"""One-piece GRIGRI keychain based on the red-orange D014BA01.

Trace the outlines in the full-size XY frame. Set the Z heights, relief
widths and edge radii in printed mm for a 0.4 mm nozzle. The raised grip rests
on the bed. A solid core replaces the rope path and all moving joints.
"""

import numpy as np
from shapely import LineString, Point, Polygon, box
from shapely.affinity import rotate, scale, translate
from shapely.geometry.polygon import orient

from design.core.geometry import prism, turn
from design.products.toytem.parts.geometry import loft, smooth

from . import model as m
from . import rear, reference

BASE, SEAT, FACE = 3.8, 6.2, 8.2
BRIDGE, RIM = 10.6, 13.4
RING_CENTER = 4.6

# The swept left edge and cast heel are visible even with the lever folded.
PLATE = m.fit(
    m.outline(
        [
            (31, 98.6),
            (38.6, 94.8),
            (45.1, 84.2),
            (50.2, 77.0),
            (56, 65.6),
            (59.1, 52.2),
            (60, 38.2),
            (59.7, 27.3),
            (57.4, 15.6),
            (53.8, 8.5),
            (49.3, 4),
            (42.5, 1.75),
            (32.4, 1.85),
            (21.4, 4.2),
            (14.3, 7.25),
            (11.7, 10),
            (9.8, 16),
            (7.9, 25),
            (5.6, 35),
            (4.1, 45),
            (4.3, 55),
            (5.9, 65),
            (9.6, 75),
            (14.9, 85),
            (21.2, 93),
        ],
        300,
    ),
    4,
    1.15,
    56,
    97.6,
)
CAST = m.outline(
    [
        (11, 4.3),
        (5.5, 6.0),
        (3.0, 12.9),
        (1.6, 22.7),
        (0.4, 34),
        (0.0, 42.5),
        (1.5, 53),
        (4.3, 60.6),
        (9.2, 65.8),
        (14.6, 68.3),
        (23.8, 68.1),
        (32, 65.6),
        (39.5, 59),
        (41, 50.1),
        (36, 39),
        (29, 29),
        (25.6, 19.5),
        (23, 9.35),
        (18.8, 5.0),
    ]
)
CAST = m.fit(CAST, 0.1, 3.6, 41.1, 65.0)
# The long upper window follows the orange model's arched stem. Widen it
# slightly near the lettering to leave room for the last two strokes.
WINDOW = m.outline(
    [
        (14.75, 46),
        (14.25, 50),
        (14.45, 55),
        (15.8, 60),
        (16.7, 62.5),
        (18.3, 63.4),
        (19.9, 62.1),
        (20.05, 54),
        (20.9, 49.5),
        (24.1, 45.7),
        (24.6, 43.5),
        (24.1, 38.5),
        (22.5, 36.5),
        (19.3, 36.5),
        (16.5, 38),
        (15.5, 41),
    ],
    144,
)

# Keep the dark lever visible above the lip. Round off the hooked tip and
# blend its heel into the chassis under the silver casting.
HANDLE = m.fit(
    m.outline(
        [
            (33.4, 102.6),
            (26, 100),
            (17.2, 92.7),
            (8.3, 80.6),
            (2.4, 66.6),
            (0.15, 55.4),
            (0.0, 42),
            (1.0, 26),
            (2.4, 15),
            (5.1, 8.6),
            (10.8, 5.2),
            (19.3, 5.4),
            (26.8, 12.5),
            (29.1, 20.2),
            (25.3, 31),
            (15, 46),
            (15.9, 62),
            (24.6, 79),
            (35, 94),
            (37.7, 99.7),
        ]
    ),
    0,
    4.9,
    37.4,
    98.1,
)

# A modest enlargement retains a 6.6 mm round gauge inside the triangular bore.
EYE = scale(m.small(reference.EYE), 1.055, 1.055, origin=tuple(m.E * m.S))


def _eye_sections(stations):
    xy = np.array(orient(EYE).exterior.coords)[:-1]
    tangent = np.roll(xy, -1, axis=0) - np.roll(xy, 1, axis=0)
    normal = tangent[:, ::-1] * [1, -1] / np.linalg.norm(tangent, axis=1)[:, None]
    return loft(
        [np.c_[xy + offset * normal, np.full(len(xy), z)] for z, offset in stations]
    )


def _collar():
    return _eye_sections(
        [
            (7.95, 2.0),
            (8.2, 2.0),
            (8.24, 1.73),
            (8.36, 1.49),
            (8.58, 1.26),
            (8.89, 0.99),
            (9.04, 0.82),
            (9.17, 0.64),
            (9.2, 0.55),
        ]
    )


def _bore():
    return _eye_sections(
        [
            (-0.2, 0.38),
            (0, 0.38),
            (0.40, 0),
            (8.7, 0),
            (8.92, 0.10),
            (9.11, 0.26),
            (9.2, 0.42),
            (9.6, 0.42),
        ]
    )


def _rim():
    """Sweep the curled edge into the nose. Flare its return near the heel."""
    rings = []
    for y in np.linspace(14.4, 93.5, 132):
        left = (PLATE & LineString([(-2, y), (61, y)])).bounds[0] + 0.24
        high = reference._ease((93.5 - y) / 18.5)
        toe = reference._ease((y - 14.4) / 3.8)
        flare = reference._ease((39 - y) / 6.5)
        w = (1.48 + 1.04 * high + 0.82 * flare) * (0.65 + 0.35 * toe)
        h = 0.02 + (RIM - FACE - 0.02) * high * (0.84 + 0.16 * toe)
        # The return overhang grows gradually above a nozzle-wide root.
        # As the sweep flattens, close the undercut before it becomes a shelf.
        lean = 0.39 * high
        profile = [
            (0, -0.52),
            (0, 0),
            (0.014, 0.36),
            (0.04, 0.57),
            (0.074, 0.69),
            (0.135, 0.79),
            (0.22, 0.87),
            (0.33, 0.928),
            (0.46, 0.97),
            (0.61, 0.993),
            (0.75, 1),
            (0.86, 0.995),
            (0.94, 0.98),
            (0.986, 0.947),
            (1, 0.904),
            (0.988, 0.856),
            (0.95, 0.821),
            (0.89, 0.788),
            (0.85 - lean * 0.42, 0.65),
            (0.83 - lean * 0.86, 0.49),
            (0.82 - lean, 0.36),
            (0.82 - lean, 0.22),
            (0.84 - lean, 0.12),
            (0.87 - lean, 0.06),
            (0.92 - lean, 0.02),
            (1 - lean, 0),
            (1 - lean, -0.52),
        ]
        # Loft in X,-Z with Y as the sweep axis.
        rings.append(
            [
                (left * m.S + a * w, -(FACE + (h * b if b >= 0 else b)), y * m.S)
                for a, b in profile
            ]
        )
    return loft(rings).rotate((-90, 0, 0))


def _bridge():
    # Project the two ramps along the same diagonal as the word. Widen the
    # land toward the slot to accommodate six individually printable letters.
    y = np.linspace(39, 72, 96)
    z = (
        FACE
        - 0.02
        + (BRIDGE - FACE + 0.02)
        * reference._ease((y - 39) / 9)
        * reference._ease((72 - y) / 9.3)
    )
    section = [(39, FACE - 0.5), *zip(y, z), (72, FACE - 0.5)]
    ramp = prism(Polygon([(-h, t * m.S) for t, h in section]), 28).rotate((0, 90, 0))
    ramp = ramp.transform(
        [[1, 0, 0, 0], [0.385, 1, 0, -0.385 * 36 * m.S], [0, 0, 1, 0]]
    )
    edge = LineString(np.c_[reference._cut(y) - 2.19, y])
    plan = Polygon([*edge.coords, (32, 83), (65, 83), (65, 36), (35, 36)])
    land = m.slab(m.small(plan & PLATE.buffer(-0.14)), FACE - 0.46, BRIDGE, 0.38)
    opening = LineString([m.C, (38, 55)]).buffer(4.4, quad_segs=32) - plan
    # The bridge has a visible cut edge all the way to the ends of the slot.
    slot = m.slab(m.small(opening | WINDOW), SEAT - 0.2, BRIDGE + 0.2)
    seam_edge = LineString([p for p in edge.coords if p[1] <= 70])
    seam = m.slab(
        m.small(seam_edge).buffer(0.46) - m.small(plan), FACE - 0.5, FACE + 0.02
    )
    return land ^ ramp, slot + seam


def _cover():
    bridge, slot = _bridge()
    cover = m.slab(m.small(PLATE), SEAT, FACE, 0.28, 0.52)
    cover += _rim() + bridge + _collar()
    cover -= slot
    cover -= m.cylinder(np.array([28.7, 94.3]) * m.S, 1.62, FACE - 0.4, FACE + 0.1)
    return m.engrave(cover, "mini")


def badge():
    """Condensed PRETZL engraving in printed mm. Join adjacent letter strokes."""
    top = box(0, 0.73, 0.73, 2.08) | Point(0.73, 1.405).buffer(0.675)
    # A 0.70 mm opening keeps a printable island inside both P and R.
    counter = box(0.35, 1.055, 0.744, 1.755) | Point(0.744, 1.405).buffer(0.35)
    p = (top | box(0, -0.19, 0.39, 2.08)) - counter
    leg = Polygon([(0.35, 1), (0.82, 1), (1.31, 0), (0.86, 0)])
    r = translate((top | box(0, 0, 0.39, 2.08) | leg) - counter, 1.19)
    e = box(2.43, 0, 2.82, 2.08) | box(2.43, 0, 3.50, 0.39) | box(2.43, 0.85, 3.4, 1.24)
    t = box(3.89, 0, 4.29, 2.08) | box(2.43, 1.69, 5.88, 2.08)
    z = Polygon(
        [
            (4.67, 2.08),
            (5.9, 2.08),
            (5.9, 1.69),
            (5.1, 0.39),
            (5.9, 0.39),
            (5.9, 0),
            (4.63, 0),
            (4.63, 0.39),
            (5.43, 1.69),
            (4.67, 1.69),
        ]
    )
    ell = box(5.9, 0, 6.29, 2.08) | box(5.9, 0, 7.02, 0.39)
    word = translate(p | r | e | t | z | ell, -3.51, -1.04)
    return translate(rotate(word, 105, origin=(0, 0)), 8.01, 19.7).simplify(0.005)


def _core(projecting):
    # Carry the face right to the edge on a black spine. Only the metal cam
    # and the short strip beneath the upper pivot should show in silver.
    middle = m.small(PLATE | CAST).buffer(0.9).buffer(-0.9)
    # Draw the two edges in at the top so that the hook folds over the nose.
    rear_plate = m.BACK & m.outline(
        [
            (26, 100),
            (34, 100.3),
            (40, 93.4),
            (48, 80),
            (59, 66),
            (64, 31),
            (62, 1),
            (35, -3),
            (12, 6),
            (3, 41),
            (10, 77),
        ]
    )
    plan = (middle | m.small(rear_plate | HANDLE)).buffer(1.05).buffer(-1.05)
    plan = m.fit(plan, 0, 0, 60 * m.S, 103 * m.S)
    base = rear.detail(m.slab(plan, 0, BASE, 0.38, 0.65), projecting)
    mid = m.slab(middle, BASE, SEAT, 0.24, 0.54)
    strip = LineString(smooth([(26, 58), (29, 76), (31, 88)])).buffer(4.8)
    silver = m.small(CAST.buffer(3.4) | strip)
    # Expose the dark backing in the far end of the cam slot.
    silver -= m.small(Polygon([(34.85, 48), (32.8, 61), (48, 61), (48, 48)]))
    metal = mid ^ m.slab(silver, BASE - 0.1, SEAT + 0.1)
    back = base + (mid - metal)
    # Stop the flute before it goes under the first orange perimeter.
    flute = LineString(
        smooth([(5.15, 32), (2.8, 36.6), (2.55, 42.7), (2.86, 48), (3.22, 51.0)])
    )
    metal -= m.slab(m.small(flute).buffer(0.33), SEAT - 0.52, SEAT + 0.1)
    rib = LineString(smooth([(7.9, 9.5), (7.35, 12.2), (7.4, 14.3), (8.0, 15.1)]))
    metal += m.slab(m.small(rib).buffer(0.47), SEAT - 0.2, SEAT + 0.6, 0.29)
    metal -= m.slab(badge(), SEAT - 0.4, SEAT + 0.1)
    # Two layers of silver follow the rear face of each pivot.
    # The groove around each one is present in the monochrome mesh as well.
    pins = rear.pivots(back, projecting)
    return back - pins, metal + pins


def _rivet(p):
    cap = turn(
        [
            (0, SEAT),
            (2.10, SEAT),
            (2.10, FACE + 0.08),
            (2.075, FACE + 0.21),
            (2.00, FACE + 0.34),
            (1.86, FACE + 0.46),
            (1.67, FACE + 0.52),
            (1.32, FACE + 0.57),
            (0.8, FACE + 0.60),
            (0, FACE + 0.61),
        ]
    )
    return cap.translate((*p * m.S, 0))


def parts(*, projecting=False):
    back, metal = _core(projecting)
    cover = _cover()
    hole = _bore()
    back -= hole
    cover -= hole
    for p in (m.P, m.C):
        rivet = _rivet(p)
        cover -= rivet
        metal += rivet
    return [
        m.Part("Back and handle", back, m.DARK, "mini"),
        m.Part("Cam and rivets", metal, m.ALLOY, "mini"),
        m.Part("Orange shell", cover, m.ORANGE, "mini"),
    ]
