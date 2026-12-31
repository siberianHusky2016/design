"""Raised, fixed handle and sculpted reverse of the GRIGRI Mini.

The full grip projects from the original rear face at Z=0. The compact
version recesses the rear plate and uses the handle and three other pads
as bed contacts. The orange plate and the split ring stay in place.
"""

import numpy as np
from shapely import LineString, Polygon, box
from shapely.affinity import rotate, translate
from shapely.geometry.polygon import orient

from design.core.geometry import circle
from design.products.toytem.parts.geometry import loft, smooth

from . import model as m
from . import reference

RISE = 2.6
# The rear sheet is 12.6 mm above the handle on the full-size reference.
# Register both flat faces on 0.2 mm layers, including the silver inlays.
PROJECTION = 5.4
FAIRING_HEIGHT = PROJECTION - 1.2
PIVOTS = [(m.H, 6.9), (m.C, 5.25), (m.P, 3.4)]
GROOVE = 0.76
# The outer diameter includes the recessed border on both sides.
SCALE_PIVOTS = [
    (p, d * m.S + 2 * GROOVE) for p, d in [(m.H, 13.68), (m.C, 11.18), (m.P, 6.24)]
]


def _seats(projecting):
    levels = (-PROJECTION, -FAIRING_HEIGHT, 0) if projecting else (0, 0, 0)
    for (p, diameter), z in zip(
        SCALE_PIVOTS if projecting else PIVOTS, levels, strict=True
    ):
        yield p * m.S, diameter, z


def pivots(back, projecting=False):
    """Select the two-layer silver inlay in the face of each boss."""
    discs = [
        m.cylinder(p, d - GROOVE, z - 0.1, z + 0.4) for p, d, z in _seats(projecting)
    ]
    return back ^ m.md.Manifold.batch_boolean(discs, m.md.OpType.Add)


def _grip():
    # The inboard edge follows the waist of the folded lever. Turn the
    # narrow tip back toward the nose, leaving room for the top rivet.
    return m.small(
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
                (25.8, 11.5),
                (28.2, 19.8),
                (26, 28),
                (21.3, 35),
                (14.6, 42.8),
                (12.2, 51),
                (13.8, 62),
                (20, 77),
                (26.7, 89.5),
                (32.7, 95),
                (36.9, 99.1),
            ],
            300,
        )
    )


def _foot(plan, slope=0.93, start=0.0):
    """Expand a bed contact toward the rear plate with a sloping wall."""
    pts = np.array(orient(plan).exterior.coords)[:-1]
    v = np.roll(pts, -1, axis=0) - np.roll(pts, 1, axis=0)
    normal = v[:, ::-1] * [1, -1] / np.linalg.norm(v, axis=1)[:, None]
    rings = []
    for z in (start, RISE + 0.08):
        xy = pts + (z - start) * slope * normal
        assert Polygon(xy).is_valid, (z, plan.bounds)
        rings.append(np.c_[xy, np.full(len(xy), z)])
    return loft(rings)


def detail(body, projecting=False):
    """Keep the handle edge distinct from the sloped pads on the housing."""
    arm = m.small(reference.lever_plan()) if projecting else _grip()
    # A broad heel grows into the long, rounded grip. The center channel
    # stays shallow enough to leave a solid rib between the two rails.
    bottom = -PROJECTION if projecting else 0
    if projecting:
        # Leave a printable dark perimeter outside the heel pivot groove.
        heel = circle(9.35, *(m.H * m.S))
        arm = (arm | heel).buffer(0.8).buffer(-0.8)
        # The shallow parting line distinguishes the grip from the thin
        # rear plate while a continuous inset rib fuses the two parts.
        handle = m.slab(arm, bottom, -0.6, 0.48, 0.8)
        handle += m.slab(arm.buffer(-0.6), -1.4, 0.4)
    else:
        handle = m.slab(arm, bottom, RISE + 0.1, foot=1.08)
    well = m.small(
        LineString(
            smooth(
                [
                    (6.3, 37),
                    (5.7, 46),
                    (6.9, 56),
                    (10.3, 69),
                    (15.45, 81),
                    (21.32, 90),
                    (23.0, 92),
                ]
            )
        )
    ).buffer(0.81)
    handle -= m.slab(well, bottom - 0.2, bottom + 1.0, 0.43)
    if projecting:
        # Only the handle reaches the bed. Remove the support under the
        # plate and housing, including the thin strip in the grip channel.
        casing = m.small(reference.housing_plan())
        housing = m.slab(casing, -FAIRING_HEIGHT + 0.6, 0.35, 0.36, 0.68)
        housing += m.slab(
            casing.buffer(-0.84), -FAIRING_HEIGHT, -FAIRING_HEIGHT + 1.0, foot=0.48
        )
        body += handle + housing
    else:
        body ^= handle + _backing(arm)

    driver = LineString([(-0.88, 0), (0.88, 0)]).buffer(0.35)
    screw = translate(rotate(driver | rotate(driver, 90), -20), 48.5 * m.S, 34 * m.S)
    for center, diameter, z in _seats(projecting):
        rim = circle(diameter, *center)
        body -= m.slab(rim - rim.buffer(-GROOVE), z - 0.2, z + 0.6, 0.18)
    z = -FAIRING_HEIGHT if projecting else 0
    return body - m.slab(screw | circle(1.15, *(m.C * m.S)), z - 0.2, z + 0.4)


def _backing(arm):
    """Sloping pads fill the gaps below the plate on the support-free version."""
    # The teardrop surrounds the cam pivot and the small cross-head screw.
    fairing = m.small(
        m.outline(
            [
                (53.6, 28.3),
                (55.5, 34.8),
                (54.1, 45.5),
                (46.0, 58.4),
                (36, 65.4),
                (28, 66.3),
                (21, 62.4),
                (18.2, 55),
                (21.4, 47.5),
                (30.6, 40),
                (40.8, 33.3),
                (47.7, 30.25),
            ]
        )
    )
    nose = m.small(
        m.outline(
            [
                (30.9, 81),
                (36.4, 77.5),
                (44.5, 67.2),
                (49.8, 56.4),
                (52.8, 50.4),
                (55.75, 53.2),
                (52.9, 61.8),
                (46.5, 73.2),
                (39.2, 84.35),
                (34.3, 92.6),
                (30.0, 93.1),
                (26.7, 88.3),
            ]
        )
    )
    tail = m.outline(
        [
            (9.8, 5.1),
            (11.6, 3.35),
            (15.7, 2),
            (19, 1.97),
            (22.2, 3.5),
            (23.85, 6.9),
            (23.8, 10.15),
            (22, 11.6),
            (18, 12.2),
            (14.1, 11.1),
            (12.0, 9.3),
        ]
    )
    plate = m.slab(box(-2, -2, 29, 47), RISE, 4.5)
    pads = _foot(fairing) + _foot(nose) + _foot(tail) + _foot(arm, 0.9, 1.05)
    return plate + pads
