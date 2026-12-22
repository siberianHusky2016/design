"""Toytem twin press. Local XY outlines are in millimeters, head at the origin."""

from math import cos, pi, sin

import numpy as np
from shapely import affinity as af
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union as union

from shared.cams.contours import bezier, legend, rounded, symmetric

FINGER_X = 29.0
THUMB_Y = -147.0
PEG_X = (24.35, 32.6)


def icon():
    # Hand-drawn vector interpretation of the Totem icon. Each arc
    # tapers near the ends. The dot occupies its own paint recess.
    def sweep(a, b, c, d):
        curve = np.vstack([a, bezier(a, b, c, d)])
        return union(
            [
                Point(*xy).buffer(0.235 + 0.135 * sin(pi * t) ** 0.85, quad_segs=8)
                for t, xy in zip(np.linspace(0, 1, len(curve)), curve)
            ]
        )

    mark = union(
        [
            sweep((-1.50, -107.42), (0.30, -107.35), (2.0, -108.14), (1.93, -110.56)),
            sweep((-2.29, -110.94), (-2.64, -113.72), (-0.66, -115.04), (2.34, -114.89)),
            Point(0.04, -110.65).buffer(0.54, quad_segs=24),
        ]
    ).simplify(0.018)

    scaled = af.scale(mark, xfact=0.87, yfact=0.83, origin=(0, -111.0))
    return af.translate(af.translate(scaled, yoff=0.73), yoff=110.4)


def outer_window():
    # The posts retain a solid bridge. The axle stays surrounded by a full boss.
    path = [(0, -9.4)]
    path.extend(bezier(path[-1], (3.7, -9.4), (4.76, -11.8), (4.91, -15.4)))
    path.extend(bezier(path[-1], (5.06, -20.2), (5.70, -25.0), (5.70, -31.25)))
    path.extend(bezier(path[-1], (5.70, -34.80), (4.4, -37.0), (0, -37.0)))
    return symmetric(path)


def ribbing():
    return union(
        [
            LineString(
                [
                    (side * (x - 0.45), y)
                    for x, y in [
                        (6.94, -11.7),
                        (7.08, -16.2),
                        (7.47, -22),
                        (7.99, -30),
                        (8.20, -35.5),
                    ]
                ]
            ).buffer(0.53, quad_segs=8)
            for side in [1, -1]
        ]
    )


def short_outline():
    p = [(0, 6.6)]
    p.extend(bezier(p[-1], (6, 6.6), (10, 6.25), (14.5, 6.25)))
    p.extend(bezier(p[-1], (19.8, 6.25), (23.3, 5.4), (27.8, 5.4)))
    p.append((29.9, 5.4))
    p.extend(bezier(p[-1], (32.8, 5.4), (34.08, 7.24), (36.02, 7.24)))
    p.extend(bezier(p[-1], (40.5, 7.24), (39.8, 1.5), (36.1, -1.25)))
    p.extend(bezier(p[-1], (31.1, -5.03), (22.0, -4.25), (15.0, -6.2)))
    p.extend(bezier(p[-1], (8.6, -8), (6.3, -11.6), (6.3, -15.6)))
    p.extend(bezier(p[-1], (6.3, -19.3), (3.6, -21.6), (0, -21.6)))
    return symmetric(p)


def rail_outline():
    # Keep both guide tracks and the entire swept head unchanged.
    p = [(8 * sin(t), 8 * cos(t)) for t in np.linspace(0, pi / 2, 32)]
    p.extend(bezier(p[-1], (8, -12), (9.8, -23), (9.8, -39)))
    p.append((9.8, -94))
    return p


def arc_y(x):
    return -131.6 - 4.8 * (abs(x) / 19.1) ** 1.82


def bridge():
    # Roof of thumb recess. Printed centre block locates the end eyes.
    xs = np.linspace(-19.1, 19.1, 97)
    shape = Polygon([(x, arc_y(x)) for x in xs] + [(x, arc_y(x) + 8.3) for x in xs[::-1]])
    tabs = [
        rounded(18.3, -134.4, 21.6, -129.75, 0.62),
        rounded(-21.6, -134.4, -18.3, -129.75, 0.62),
    ]
    return union([shape, *tabs])


def press_ext():
    p = rail_outline()
    p.extend(bezier(p[-1], (9.8, -108.0), (13.65, -114.4), (18.30, -125.2)))
    p.extend(bezier(p[-1], (18.94, -126.68), (19.10, -127.05), (19.10, -128.7)))
    p.extend([(19.1, -136.4)])
    p.extend([(x, arc_y(x)) for x in np.linspace(19.1, 0.0, 49)[1:]])
    return symmetric(p)


def press_gap():
    p = [(0, -110.1)]
    p.extend(bezier(p[-1], (6.6, -110.1), (9.1, -115.6), (11.75, -121.7)))
    p.extend(bezier(p[-1], (13.5, -125.8), (12.0, -125.7), (9.0, arc_y(9) + 8.3)))
    p.extend([(x, arc_y(x) + 8.3) for x in np.linspace(9.0, 0.0, 27)[1:]])
    return symmetric(p)


def marking(rear):
    letters = "TOY" if rear else "TOYTEM"
    step, w, h, sw, y = 4.46, 2.54, 3.12, 0.81, -127.45
    group = []
    for k, ch in enumerate(letters):
        offset = (k - (len(letters) - 1) / 2) * step
        glyph = legend(ch, step, w, h, sw, False)
        theta = -np.sign(offset) * 16 * (abs(offset) / 16) ** 0.82
        glyph = af.rotate(af.translate(glyph, yoff=111.45), theta, origin=(0, 0))
        group.append(af.translate(glyph, xoff=offset, yoff=y - 4.4 * (abs(offset) / 19.1) ** 1.82))
    return union(group)


def eye_outline():
    # Print flat with the outer face on the bed and the locating pocket up.
    p = [(0, -124.8)]
    p.extend(bezier(p[-1], (8.5, -124.8), (10.4, -126.2), (10.4, -132.65)))
    p.append((10.4, -150))
    p.extend(bezier(p[-1], (10.4, -155.744), (5.744, -160.4), (0, -160.4)))
    return symmetric(p)


def side_pose(side):
    # Outside pad at x +/- 23.9. Local x is through the body thickness.
    return np.array(
        [
            [0.0, 0.0, -side, 23.9 * side],
            [0.0, 1.0, 0.0, 0.0],
            [side, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )
