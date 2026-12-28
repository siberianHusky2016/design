"""Reference-facing details, in millimetres. The cap protector covers the ring sweep."""

from functools import lru_cache

import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from design.core.geometry import circle, prism

from .. import model as m
from ..direct import grip
from ..rings import head

BADGE = 31.5
BACK_MARK = 120.0
FLOOR = 7.55


def badge():
    """The split BlockDiamond symbol sits on the fixed blue guide."""
    left = Polygon([(-2.92, 0), (-0.31, 2.62), (-0.31, -2.62)])
    right = Polygon([(0.31, -2.62), (0.31, 2.62), (2.92, 0)])
    return m.fillet(left, 0.23) | m.fillet(right, 0.23)


def mark(depth):
    return prism(badge(), depth, FLOOR).rotate((0, 90, 0)).translate((0, -BADGE, 0))


def number():
    """Same outline as the existing .3 recess on the front of the thumb."""
    r = LineString(
        [
            (-0.7, 2.3),
            (0.9, 2.3),
            (1.65, 1.8),
            (1.65, 0.84),
            (0.85, 0.06),
            (1.65, -0.66),
            (1.65, -1.65),
            (0.88, -2.25),
            (-0.7, -2.25),
        ]
    ).buffer(0.43, quad_segs=9)
    return (
        r
        | LineString([(0, 0.06), (0.95, 0.06)]).buffer(0.43, quad_segs=9)
        | circle(1.20, -2.14, -2.07)
    )


def size_paint():
    return (
        prism(number(), 0.095, 4.09)
        .rotate((0, 90, 0))
        .translate((0, -grip.STOP - 20.1, 0))
    )


def back_badge():
    """Open stencil counters keep the reverse of the thumb on the bed in one piece."""
    runs = [
        [(-3.78, -2.34), (-4.35, -2.34), (-4.35, 2.34), (-3.78, 2.34)],
        [
            (-2.10, 2.34),
            (-1.54, 2.34),
            (-0.83, 1.70),
            (-0.83, 0.63),
            (-1.56, 0),
            (-0.83, -0.63),
            (-0.83, -1.7),
            (-1.54, -2.34),
            (-2.10, -2.34),
        ],
        [(-1.56, 0), (-4.35, 0)],
        [(2.65, 2.34), (0.65, -0.68), (4.14, -0.68)],
        [(3.26, 0.93), (3.26, -2.34)],
    ]
    return unary_union([LineString(s).buffer(0.43, quad_segs=10) for s in runs])


def reverse(depth):
    return (
        prism(back_badge(), depth, 5.15)
        .rotate((0, -90, 0))
        .translate((0, -BACK_MARK, 0))
    )


@lru_cache(None)
def thumb():
    return grip.thumb() - reverse(1.25)


@lru_cache(None)
def trigger_blank():
    """Smooth unlettered trigger, with the new slimmer spring land."""
    profile = [
        (0, -81),
        (8.32, -81),
        (8.69, -80.88),
        (8.99, -80.57),
        (9.13, -80.14),
        (9.18, -79.5),
        (9.18, -77.6),
        (9.12, -76),
        (9.10, -74),
        (9.08, -72.4),
        (9.04, -71.2),
        (9.00, -70.3),
        (9.0, -67.8),
        (8.05, -67.8),
        (8.05, -69),
        (0, -69),
    ]
    seat = m.md.Manifold.revolve(m.md.CrossSection([np.asarray(profile)]), 112).rotate(
        (-90, 0, 0)
    )
    return seat + grip._wing()


@lru_cache(None)
def shield():
    """A single rounded delta from both bosses to the swept stud at full travel."""
    crown = m.bar([(-m.HALF, 0), (m.HALF, 0)], 5.90)
    # The return stud swings toward the first axle. A slightly offset point
    # covers that motion without the excessive length of a centered triangle.
    nose = circle(4.8, -3.7, -17.45)
    return (crown | head.shield() | nose).convex_hull


@lru_cache(None)
def cap(nut):
    # Leave both recessed fastener seats untouched. Three shallow edge
    # bevels give the shield a continuous outer face below the two bosses.
    outer = shield()
    plate = prism(outer, 1.40)
    for i in range(1, 5):
        plate += prism(outer.buffer(-0.20 * i), 0.22, 1.39 + (i - 1) * 0.20)
    return head.cap(nut) + m.main_holes(plate) - pockets(nut)


def pockets(nut):
    land = m.HEAD_SEAT - head.CAP
    tool = (
        m.hexagon(8.36, 10, land).rotate((0, 0, 30)) if nut else m.post(7.6, 10, land)
    )
    return tool.translate((-m.HALF, 0, 0)) + tool.translate((m.HALF, 0, 0))


def caps():
    return {
        "11_head_cap": m.Part(cap(False), 1, "black"),
        "12_nut_cap": m.Part(cap(True).mirror([1, 0, 0]), 1, "black"),
    }
