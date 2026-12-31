"""Full-depth molded desk handle. Coordinates use the assembled front view."""

from functools import lru_cache

import numpy as np
from shapely.affinity import translate

from . import model as m
from . import spring

# Control points trace the long outside curve, rounded heel and inner scallop.
# The broad underside of the heel supports the integral drive pin near y=5.4.
PLAN = m.fit(
    m.outline(
        [
            (36.5, 102.8),
            (29.5, 101.5),
            (21.0, 95.0),
            (11.7, 83.0),
            (3.8, 67.5),
            (0.55, 54.8),
            (0.15, 42.5),
            (1.00, 28.2),
            (1.25, 16.0),
            (4.70, 7.45),
            (9.10, 3.62),
            (14.1, 1.67),
            (19.3, 2.78),
            (25.2, 6.45),
            (29.5, 12.5),
            (30.4, 20.4),
            (28.1, 28.9),
            (22.7, 35.4),
            (17.2, 41.8),
            (14.9, 49.7),
            (16.3, 60.2),
            (20.8, 72.1),
            (27.8, 84.0),
            (36.4, 95.1),
            (39.3, 99.9),
        ],
        300,
    ),
    0.0,
    1.60,
    39.45,
    101.4,
)


def _well():
    # Both recesses follow the crescent. The front recess stops above the
    # spring pocket so that the interface remains flat under the outer tab.
    return (
        m.outline(
            [
                (4.8, 35.2),
                (3.2, 38.3),
                (2.7, 48.3),
                (4.4, 61.8),
                (9.9, 75.0),
                (16.95, 86.1),
                (25.4, 95.35),
                (31.6, 99.0),
                (34.0, 98.7),
                (32.0, 95.3),
                (26.0, 88.5),
                (18.1, 76.7),
                (12.1, 63.0),
                (9.6, 49.2),
                (8.1, 39.4),
            ],
            180,
        )
        .buffer(-1.65)
        .buffer(1.65)
    )


def _depth(v):
    """Ease the whole rim from 7.6 at the heel to 9.8 at the tip."""
    x, y, z = v.T
    u = np.clip((y - 37.7) / 9.0, 0, 1)
    # Keep the bed-side radius intact. Above it, carry the upper edge
    # radius along the slope rather than adding a raised pad on the arm.
    offset = 2.2 * (1 - u * u * (3 - 2 * u)) * np.clip((z - 1.6) / 6.3, 0, 1)
    return np.c_[x, y, z - offset]


@lru_cache(None)
def handle():
    """One molded grip with a recessed spiral seat and the original drive pin."""
    body = m.slab(PLAN, 0, 9.8, 1.9, 1.6)
    body = body.refine_to_length(1.15).warp_batch(_depth).simplify(0.003)
    # Keep 0.6 mm below the shoulder walls and 0.5 mm around the spiral.
    body -= m.cylinder(m.H, 24.8, m.SPRING_Z, 11)
    body -= m.cylinder(m.H, 11.6, -1, 3.0)
    body -= m.cylinder(m.H, 7.5, -1, 5.0)
    body -= m.slab(
        translate(spring.tip_socket(), *m.H), m.SPRING_Z - 2.2, m.SPRING_Z + 0.1
    )
    well = _well()
    body -= m.slab(well, -1, 1.8, 0.9)
    body -= m.slab(well, 7.8, 11, foot=0.8)
    return body + m.cylinder(m.LUG, 2 * m.LUG_R, 7.0, 15.0)
