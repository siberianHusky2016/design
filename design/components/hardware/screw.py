"""#6-32 round-head machine screw and captive hex nut, in mm."""

from functools import lru_cache

import manifold3d as md

from design.core.geometry import Item, hexagon, pose, post, turn

INCH = 25.4
THREAD = 0.138 * INCH
NUT_AF = 5 * INCH / 16
NUT_H = 2.90
SCREW_LENGTH = 2 * INCH
HEAD_DIAMETER = 7.0
HEAD_HEIGHT = 2.65


@lru_cache(None)
def fasteners(head_seat, nut_seat):
    """Full-length #6-32 screw and plain machine nut. Threads are envelopes."""
    r = HEAD_DIAMETER / 2
    h = HEAD_HEIGHT
    screw = turn(
        [
            (0, 0),
            (r - 0.12, 0),
            (r, 0.12),
            (r, 0.50),
            (r - 0.20, 1.20),
            (r - 0.75, 1.95),
            (r - 1.45, 2.42),
            (r - 2.10, h),
            (0, h),
        ]
    )
    recess = md.Manifold.cube((2.1, 2.1, 2.0), True).translate((0, 0, h - 0.5))
    screw = (screw - recess) + post(THREAD, SCREW_LENGTH + 0.05, -SCREW_LENGTH)
    nut = hexagon(NUT_AF, NUT_H, -NUT_H) - post(THREAD + 0.04, 4, -3.5)
    return tuple(
        Item(name, solid.rotate((-90, 0, 0)), pose(y=-station), "#8896A3", "fixed")
        for name, solid, station in [
            ("#6-32 × 2 in screw", screw, head_seat),
            ("#6-32 hex nut", nut, nut_seat),
        ]
    )
