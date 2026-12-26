"""Shared lobe construction. All cutters use absolute hardware dimensions."""

from functools import lru_cache

import numpy as np
from shapely import LineString, Point, Polygon

from design.products.toytem.interfaces import (
    BEARING_R,
    PITCH,
    PULL,
    THICK,
)
from design.products.toytem.parts.geometry import (
    cut,
    mirrored,
    post,
    smooth,
)

from ..specs import Size

TURN_RADIUS = 1.48


@lru_cache(None)
def lobe_profile(spec: Size):
    # A smooth toy cam with broad ribs along the photographed nose. No sharp teeth.
    arc = smooth(spec.arc, 105)
    v = np.gradient(arc, axis=0)[:, ::-1] * (1, -1)
    v /= np.linalg.norm(v, axis=1)[:, None]
    # Leave a continuous rim over the two-strand turn. Where the smaller
    # tread approaches its pocket, progressively fade the 0.32 mm grooves.
    x, y = np.abs(arc[2::4] - PULL).T
    web = np.hypot(np.maximum(x - PITCH / 2, 0), y) - TURN_RADIUS
    depth = np.clip(web - 1.10, 0, 0.32)
    arc[2::4] += depth[:, None] * v[2::4]
    tail = smooth(spec.heel)
    return Polygon(np.vstack((arc, tail[1:-1])))


@lru_cache(None)
def lobe(spec: Size, hand):
    from .spring import lobe_driver

    # Outboard face at +THICK. The cable turns in a recessed U.
    # Print the inboard face up. The lobe can be pre-threaded on the bench.
    shape = lobe_profile(spec)
    blank = cut(shape, 0, THICK)
    for aperture in windows(spec):
        blank -= cut(aperture, -1, THICK + 1)
        for plane, sign in ((0, 1), (THICK, -1)):
            # Fine chamfer around both faces of each lightening window.
            for i in range(3):
                z = plane + sign * i * 0.1
                blank -= cut(
                    aperture.buffer(0.30 - 0.10 * i),
                    min(plane, z) - 0.1,
                    max(plane, z) + 0.1,
                )
    blank -= post(BEARING_R, -1, THICK + 1)
    ends = [PULL + (s * PITCH / 2, 0) for s in (-1, 1)]
    for x, y in ends:
        blank -= post(0.92, -1, THICK + 1, x, y, 36)
    blank -= cut(LineString(ends).buffer(TURN_RADIUS), -1, 2.55)
    blank = mirrored(blank, x=hand)
    driver = lobe_driver(hand == -1)
    if spec.clock_deg:
        driver = driver.rotate((0, 0, spec.clock_deg))
    return blank - driver if hand == -1 else blank + driver


def windows(spec):
    x0, x1, y, r = spec.window
    yield LineString([(x0, y), (x1, y)]).buffer(r)
    for x, y, r in spec.holes:
        yield Point(x, y).buffer(r)
