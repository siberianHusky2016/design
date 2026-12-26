"""Two arcs and a dot shared by Toytem covers and older kits."""

from math import pi, sin

import numpy as np
from shapely import affinity as af
from shapely.geometry import Point
from shapely.ops import unary_union as union

from shared.cams.contours import bezier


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
            sweep(
                (-2.29, -110.94), (-2.64, -113.72), (-0.66, -115.04), (2.34, -114.89)
            ),
            Point(0.04, -110.65).buffer(0.54, quad_segs=24),
        ]
    ).simplify(0.018)

    scaled = af.scale(mark, xfact=0.87, yfact=0.83, origin=(0, -111.0))
    return af.translate(af.translate(scaled, yoff=0.73), yoff=110.4)
