"""Needle thumb loop, trigger outline, lettering and paint wells."""

from math import cos, pi, sin

import numpy as np
from shapely import affinity as af
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from shared.cams.contours import (
    GRIP_Y,
    INNER,
    OUTER,
    THUMB_Y,
    bezier,
    legend,
    symmetric,
)

GRIP_X = 30.7


def opening():
    return af.scale(Point(0, THUMB_Y).buffer(1, quad_segs=48), *INNER, origin=(0, THUMB_Y))


def stem_outline(split):
    """Blend the spine tangentially into the thumb loop, with no label tab."""
    w = 9.8 if split else 7.2
    right = [(8 * sin(t), 8 * cos(t)) for t in np.linspace(0, pi / 2, 32)]
    right.extend(bezier(right[-1], (8, -12), (w, -23), (w, -39)))
    right.append((w, -100))
    t0 = 0.81
    rx, ry = OUTER
    xy = (rx * sin(t0), THUMB_Y + ry * cos(t0))
    tangent = (xy[0] - 0.26 * rx * cos(t0), xy[1] + 0.26 * ry * sin(t0))
    right.extend(bezier(right[-1], (w, -108.2), tangent, xy))
    right.extend((rx * sin(t), THUMB_Y + ry * cos(t)) for t in np.linspace(t0, pi, 91)[1:])
    return symmetric(right) - opening()


def thumb_core():
    return stem_outline(False) & box(-24, -165, 24, -108.6)


def trigger_outline():
    """Rising ends catch the fingers. The low point keeps the original stroke."""
    p = [(0, 6.6)]
    p.extend(bezier(p[-1], (6, 6.6), (10, 6.2), (14.5, 6.2)))
    p.extend(bezier(p[-1], (20, 6.2), (24.8, GRIP_Y), (GRIP_X - 0.8, GRIP_Y)))
    p.append((GRIP_X + 0.8, GRIP_Y))
    p.extend(bezier(p[-1], (35.4, GRIP_Y), (38.4, 8.4), (41.8, 8.4)))
    p.extend(bezier(p[-1], (46.9, 8.4), (46.5, 1.1), (43, -1.3)))
    p.extend(bezier(p[-1], (38, -4.8), (25, -3.4), (15, -6.2)))
    p.extend(bezier(p[-1], (8.6, -8), (6.3, -11.6), (6.3, -15.6)))
    p.extend(bezier(p[-1], (6.3, -19.3), (3.6, -21.6), (0, -21.6)))
    return symmetric(p)


def finger_pad():
    edge = trigger_outline() & box(20.2, -9, 47, 10)
    # Round off only the inboard seam. The rest follows the finger saddle.
    return edge.buffer(-2.45, quad_segs=16).buffer(2.45, quad_segs=16)


def lettering(split=True, rear=False):
    word = "TOYTEM" if split else "MILDCOUNTRY" if rear else "NEEDLE"
    letters = (
        legend(word, 4.92, 2.72, 3.35, 0.86)
        if len(word) == 6
        else legend(word, 3.85, 2.08, 3.25, 0.75)
    )
    return unary_union([legend("DEMO", 4.15, 2.45, 3.1, 0.83, False), letters])


def trim():
    # A short and a long curved paint well at each side of the thumb.
    return unary_union(
        [
            LineString(
                [(side * 19.2 * sin(t), THUMB_Y - 23.9 * cos(t)) for t in np.linspace(a, b, 42)]
            ).buffer(0.81)
            for side in (-1, 1)
            for a, b in ((1.31, 1.48), (1.60, 2.34))
        ]
    )
