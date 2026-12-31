"""Fixed upper saddle and rounded lower end for the PRETZL desk model."""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import box

from . import model as m

# The two unequal shoulders locate the cosmetic part without another fastener.
STOP = m.xy(m.P, 9.25, -180)
LANDS = ((m.P, 12.2), (STOP, 5.0))
SEAT = 15.6
SADDLE = m.outline(
    [
        (13.9, 81.0),
        (15.5, 85.25),
        (20.3, 91.90),
        (26.4, 95.05),
        (31.95, 95.27),
        (37.13, 92.51),
        (39.62, 87.65),
        (39.24, 82.89),
        (36.60, 78.45),
        (33.20, 76.36),
        (29.38, 76.28),
        (23.00, 77.05),
        (17.58, 78.32),
    ]
)


@lru_cache(None)
def cap():
    """Fit the flat side over the pivot and stop, then install the cover."""

    # Round the two end faces and gently barrel the exposed rim in between.
    def crown(points):
        u = (points[:, 2] - 22.2) / 6.6
        rim = points[:, :2] - (27, 86)
        return np.c_[
            points[:, :2] - rim * (0.045 * u**2 * (2 - u**2))[:, None], points[:, 2]
        ]

    shell = m.slab(SADDLE, SEAT, 28.8, 1.05, 1.05)
    body = shell.refine_to_length(1.4).warp_batch(crown).simplify(0.010)

    # Refit the end planes after mesh simplification so the part seats flat.
    def end_planes(points):
        z = points[:, 2]
        return np.c_[
            points[:, :2],
            np.where(z < SEAT + 0.012, SEAT, np.where(z > 28.788, 28.8, z)),
        ]

    body = body.warp_batch(end_planes)
    for center, diameter in LANDS:
        body -= m.cylinder(center, diameter + 0.44, SEAT - 0.2, 29)
    return m.Part("12 Upper saddle", body, "#ffffff", lift=46)


def _tail():
    # Continue the spine around the outside of the triangular eye. Keep the
    # bore and its two flares unchanged for the removable display clip.
    plan = m.outline(
        [
            (27.01, 4.87),
            (31.88, 2.16),
            (38.35, 1.32),
            (44.71, 2.02),
            (50.5, 4.94),
            (55.38, 11.05),
            (57.71, 19.14),
            (58.56, 30.82),
            (58.25, 39.92),
            (56.85, 48.8),
            (54.44, 55.54),
            (52.27, 59.16),
            (50.42, 59.69),
            (49.65, 51.69),
            (48.82, 42.89),
            (45.12, 35.24),
            (38.46, 31.36),
            (33.56, 27.01),
            (30.03, 21.22),
            (29.13, 14.62),
            (28.27, 10.11),
        ]
    )
    return m.slab(plan, SEAT, 28.6, 0.91, 1.25) - m.eye_tool(11.8, 28.6)


@lru_cache(None)
def chassis():
    """Keep the web, both mechanical stops and the original nut pockets."""
    body = m.base()
    # Keep the blocking web on the spine side. Trim the tapering sliver
    # along the opposite cheek so the rolled saddle stays visible end to end.
    cutout = SADDLE.buffer(0.37) | box(11, 70, 30, 91)
    body -= m.slab(cutout, SEAT, 34)
    for center, diameter in LANDS:
        body += m.cylinder(center, diameter, SEAT, 29.2)
    body += m.cylinder(m.P, 9.2, 29, 33.2)
    body += m.cylinder(STOP, 3.2, 29, 31)
    body -= m.cylinder(m.P, 3.55, 15.4, 34)
    body += _tail()
    # A 45-degree lead-in supports the rim where the handle sweeps past it.
    overhang = box(28, 11, 33, 25) - m.frame_plan()
    body -= m.slab(overhang, 15.20, SEAT)
    taper = md.Manifold.cylinder(3.25, 17.75, 14.5, 128)
    body -= taper.translate((*m.H, SEAT))
    return body
