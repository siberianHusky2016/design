"""Common V2 lobe, trigger and marking profiles in local bed coordinates.

The original cord kit uses the lobe blank directly. The silver-wire lobe
uses the same blank with a saddle and a pair of wire ports.
"""

from functools import lru_cache
from math import cos, exp, pi, radians, sin

import manifold3d as md
import numpy as np
from shapely import affinity as af
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union as union

from design.core.geometry import circle, post, prism
from design.products.mildcountry.specs import (  # noqa: F401
    EYE_X,
    HALF,
    SIZES,
    Design,
    polar,
)
from shared.cams.contours import GLYPHS, bezier, symmetric

AXLE = 5.6
BORE = 6.2
WIDTH = 10.4  # square rail and central bridge
LAYER = 6.0  # lobe thickness
GAP = 5.0  # separating washer
BOSS = 4.0  # integral return-side standoff
STUD = (13 * cos(pi / 4), -13 * sin(pi / 4))
TRIGGER = 8.6  # thickness of one half
SIDES = ((-1, "Left"), (1, "Right"))


def stroke(points, radius):
    return LineString(points).buffer(radius, quad_segs=10)


def soften(p, radius):
    return p.buffer(-radius, quad_segs=10).buffer(radius, quad_segs=10)


def front(x=0, y=0, flip=1):
    # Bed XY = (world Z, world Y). Positive bed Z points out of the front.
    return np.array([[0, 0, -flip, x], [0, 1, 0, y], [1, 0, 0, 0], [0, 0, 0, 1.0]])


def race(spec, a):
    return spec.radius * exp(-0.258 * radians(a))


def sector(spec, a, b, inside, inset=0):
    angles = np.linspace(a, b, max(10, int((b - a) * 2)))
    return Polygon(
        [polar(race(spec, t) - inset, t) for t in angles]
        + [polar(inside, t) for t in angles[::-1]]
    )


@lru_cache(None)
def outline(spec, *, bore=BORE, slot_radius=3.55):
    # The tab carries the return stud below the pivot line. Its own radius
    # stays fixed across the family, independent of the tread envelope.
    hub = union([circle(14.6), circle(9.2, *STUD), circle(6, 20, -2.4)]).convex_hull
    rim = sector(spec, -8, 108, 1)
    body = soften((rim | hub).buffer(1.3).buffer(-1.3), 1.1)
    for a in np.linspace(-3.8, 103.5, spec.grooves):
        body -= circle(2.05, *polar(race(spec, a) + 0.12, a))
    # Positive slot travel is expressed in the rotating lobe frame.
    relief = stroke(
        [polar(2 * HALF, a) for a in np.linspace(-3, spec.sweep + 3, 80)], slot_radius
    )
    body -= relief | circle(bore)
    cuts = [
        (0, spec.angle - 10, 20.2),
        (spec.angle + 10, 50, 20.2),
        (57, 75, 20.2),
        (83, 100, 12.0),
    ]
    if spec.size == 1:
        cuts = [(-1, 9, 20.2), (29, 45, 20.2), (75, 99, 12.4)]
    for a, b, inner in cuts:
        body -= soften(sector(spec, a, b, inner, 4.35), 1.05)
    body -= circle(1.8, *polar(spec.eye, spec.angle))
    assert body.is_valid and body.geom_type == "Polygon"
    return body


@lru_cache(None)
def lobe(spec, *, bore=BORE, boss_diameter=8.4, slot_radius=3.55):
    """Use the original cord dimensions by default or supply a snap axle fit."""
    plate = prism(outline(spec, bore=bore, slot_radius=slot_radius), LAYER)
    x, y = polar(spec.eye, spec.angle)
    # The stopper knot sits below the return face. The pull line exits
    # through a flared mouth on the opposite side, between the two lobes.
    plate -= post(4.8, 2.4, LAYER - 2.2).translate((x, y, 0))
    mouth = md.Manifold.cylinder(0.85, 1.75, 0.9, 40).translate((x, y, -0.05))
    plate -= mouth
    boss = post(boss_diameter, BOSS, LAYER, hole=bore)
    # A 45-degree retaining lip can be printed on the upward stud.
    peg = post(4.2, 2.25)
    peg += md.Manifold.cylinder(1.0, 2.1, 3.1, 48).translate((0, 0, 2.25))
    peg += post(6.2, 0.55, 3.25)
    return plate + boss + peg.translate((*STUD, LAYER))


def label(text, step, width, height, stroke_width):
    paths = []
    for i, ch in enumerate(text):
        offset = (i - (len(text) - 1) / 2) * step
        for run in GLYPHS[ch]:
            pts = [
                (offset + (int(x) / 9 - 0.5) * width, (int(y) / 9 - 0.5) * height)
                for x, y in zip(run[::2], run[1::2])
            ]
            paths.append(stroke(pts, stroke_width / 2))
    return union(paths)


def marks(spec):
    number_paths = {
        1: [[(-2.3, 2.6), (0.5, 4.7), (0.5, -4.7)], [(-2.4, -4.7), (3, -4.7)]],
        2: [
            [
                (-2.8, 2.5),
                (-2, 4),
                (-0.8, 4.6),
                (1.1, 4.6),
                (2.6, 3.5),
                (2.7, 1.5),
                (2.1, 0.2),
                (-2.9, -4.6),
                (3, -4.6),
            ]
        ],
        3: [
            [
                (-2.7, 3.8),
                (-1, 4.6),
                (1.3, 4.6),
                (2.8, 3.4),
                (2.8, 1.5),
                (1, 0),
                (-0.5, 0),
            ],
            [(1, 0), (2.9, -1.4), (2.9, -3.3), (1.3, -4.6), (-1, -4.6), (-2.9, -3.5)],
        ],
    }
    number = union([stroke(p, 1.0) for p in number_paths[spec.size]])
    number = af.translate(number, yoff=12.1 - spec.saddle)
    letters = af.rotate(label("MILDCOUNTRY", 3.0, 1.85, 4.0, 0.65), 90, origin=(0, 0))
    letters = af.translate(letters, yoff=-spec.pull(1) - 25.6)
    toy = af.translate(label("TOY", 4.3, 2.66, 3.85, 0.86), yoff=-spec.saddle - 45.9)
    return letters, number, toy


def trigger_profile():
    pts = [(0, 7.6), (5.9, 7.6)]
    pts.extend(bezier(pts[-1], (10, 7.6), (11.8, 0), (14.9, 0)))
    pts.append((21.6, 0))
    pts.extend(bezier(pts[-1], (29, 0), (31.5, 4.55), (35, 3.55)))
    pts.extend(bezier(pts[-1], (39, 2.35), (34, -6.15), (22.5, -6.15)))
    pts.extend(bezier(pts[-1], (13, -6.15), (10.8, -7), (0, -7)))
    return symmetric(pts)


def band_centres(spec, t):
    # Local coordinates with origin at the lobe pivot, opposing axle at +pitch.
    return polar(13, -45 - spec.sweep * t), (2 * HALF, 0)
