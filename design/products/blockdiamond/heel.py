"""B4 concealed return. All dimensions in mm, +Y headward, +Z along the axles.

The heel is part of the lobe. Its center is the old pin's axis. Rolling
contact replaces the long, exposed pusher at each of the four lobes.
"""

from functools import lru_cache
from math import atan2, degrees, sqrt

import manifold3d as md
import numpy as np
from shapely.affinity import rotate
from shapely.geometry import Point, Polygon

from design.core.geometry import circle, mesh_of, post, prism

from . import model as m

RADIUS = 15.5
WHEEL_R = 3.0
WHEEL_W = 3.4
WHEEL_X = 1.8
PIN_D = 1.8
JOURNAL = 2.15
CARRIER_BORE = 2.00
HEAD_D = 3.5
HEAD_H = 0.6
# Under compression the wheel bears on the headward side of its pin.
BEARING_RISE = (JOURNAL - PIN_D) / 2
CHEEK_IN = 10.0
CHEEK_OUT = 13.1
CHEEK_DEPTH = CHEEK_OUT - CHEEK_IN
GUIDE_BORE = 10.10
FRONT = 20.2
BACK = 24.5


def center(t):
    """Right lobe roller center. Left lobes mirror the X coordinate."""
    x, y = m.pin(t)
    return -WHEEL_X, float(y - sqrt((RADIUS + WHEEL_R) ** 2 - (x + WHEEL_X) ** 2))


def stroke(t):
    return center(0)[1] - center(t)[1]


@lru_cache(None)
def _heel_web():
    """The extra arc at either end keeps contact away from the heel corners."""
    origin = m.pin(0)
    path = [origin + m.polar(RADIUS, a) for a in np.linspace(-96, -38, 233)]
    return Polygon([(path[0][0], -4.36), *path, (path[-1][0], -4.36)])


@lru_cache(None)
def outline():
    shape = m.outline() | _heel_web()
    assert shape.is_valid and shape.geom_type == "Polygon"
    assert len(shape.interiors) == len(m.outline().interiors)
    return shape


@lru_cache(None)
def lobe():
    """Same through ports and lobe thickness as the original B4, without pins."""
    # Keep the existing port solid exactly. The additional web is clear of it.
    face = m.lobe() ^ md.Manifold.cube([80, 80, m.THICK]).translate([-40, -40, 0])
    return face + prism(_heel_web(), m.THICK)


@lru_cache(None)
def wheel():
    """A wheel is free to spin and is centered at the local origin."""
    return post(2 * WHEEL_R, WHEEL_W, -WHEEL_W / 2, JOURNAL)


def journal_z(sign):
    return m.LAYERS[sign][0] + m.THICK / 2


@lru_cache(None)
def spindle(sign):
    """Short, headed stub. Flange lies on the side away from its middle cheek.

    Fix only the hub end to the cheek. The nominal pin is a slip fit, so
    retention must be checked separately before use.
    """
    z = journal_z(sign)
    face = z + sign * (WHEEL_W / 2 + 0.10)
    tip = CHEEK_IN + 0.15 if sign > 0 else CHEEK_OUT - 0.15
    stem = post(
        PIN_D, abs(face - tip) + 0.08, min(face, tip) - (0.08 if sign < 0 else 0)
    )
    head = post(HEAD_D, HEAD_H, face - (HEAD_H if sign < 0 else 0))
    return stem + head


@lru_cache(None)
def carriage():
    """Single moving saddle. Add the seat/manifold at the -Y face."""
    section = m.rr(8.4, 37.0, 1.15)
    # Keep the narrow rails clear of the upper bridge on both sides.
    rails = section - m.box(-6, -5.25, 6, 5.25)
    body = m.rail(rails, FRONT, BACK)
    ring = (circle(11.6) | m.rr(8.4, 16.0, 1.3)) - circle(GUIDE_BORE)
    body += m.rail(ring, 22.9, BACK)
    y = center(0)[1] + BEARING_RISE
    cheek = m.bar([(-WHEEL_X, y), (WHEEL_X, y)], 1.99) | m.box(
        -3.79, -FRONT - 0.45, 3.79, y
    )
    for sign in m.SIDES:
        cheek -= circle(CARRIER_BORE, -sign * WHEEL_X, y)
    support = prism(cheek, CHEEK_DEPTH, CHEEK_IN)
    # The raised bearing lands leave .20 mm at the cheek and .10 at the cap.
    for sign in m.SIDES:
        z0 = CHEEK_IN - 0.50 if sign < 0 else CHEEK_OUT - 0.05
        support += post(3.50, 0.55, z0, CARRIER_BORE).translate((-sign * WHEEL_X, y, 0))
    for side in m.SIDES:
        body += m.reflect(support, 2, side)
    return body


def rollers(t):
    """Four independent wheels and four stubs in assembly coordinates."""
    _, y = center(t)
    items = []
    for side in m.SIDES:
        for sign in m.SIDES:
            tag = ("front" if side > 0 else "back") + (
                "_outer" if sign > 0 else "_inner"
            )
            x = -sign * WHEEL_X
            items.append(
                ("roller_" + tag, wheel().translate((x, y, side * journal_z(sign))))
            )
            items.append(
                (
                    "pivot_" + tag,
                    m.reflect(spindle(sign), 2, side).translate(
                        (x, y + BEARING_RISE, 0)
                    ),
                )
            )
    return items


def verify():
    """Nominal interferences and a positive-contact probe, isolated from wiring."""
    from design.core.validation import overlaps_box

    from .assembly import mount

    # Measure contact on the continuous planar motion as well as the faceted parts.
    gaps = []
    angles = []
    for t in np.linspace(0, 1, 185):
        rotor = rotate(outline(), -m.SWEEP * t, origin=(-m.HALF, 0))
        xy = center(t)
        dx, dy = np.subtract(xy, m.pin(t))
        gaps.append(Point(xy).distance(rotor) - WHEEL_R)
        angles.append(degrees(atan2(dy, dx)) + m.SWEEP * t)
    assert max(map(abs, gaps)) < 0.0001
    assert min(angles) > -96 and max(angles) < -38

    parts = [("shoe", carriage()), *rollers(0)]
    fixed = [("guide", post(9.2, 35.6).rotate((-90, 0, 0)).translate((0, -35.6, 0)))]
    for i, (name, g) in enumerate(parts):
        mesh_of(g)
        for other, obj in parts[:i] + fixed:
            if overlaps_box(g, obj):
                assert (g ^ obj).volume() < 1.0e-6, (name, other)
    mesh_of(lobe())
    hits = []
    for t in np.linspace(0, 1, 47):
        # The rear half is a mirror in Z; check both independently.
        for side in m.SIDES:
            for sign in m.SIDES:
                for delta in (-0.2, 0, 0.2):
                    fan = mount(lobe(), side, sign, t, m.LAYERS[sign][0] + delta)
                    for name, obj in parts:
                        solid = obj.translate((0, -stroke(t), 0))
                        if overlaps_box(solid, fan):
                            assert (solid ^ fan).volume() < 1.0e-6, (
                                t,
                                side,
                                sign,
                                delta,
                                name,
                            )
                        if (
                            name.startswith("roller")
                            and ("front" in name) == (side > 0)
                            and ("outer" in name) == (sign > 0)
                        ):
                            hits.append((solid.translate((0, 0.01, 0)) ^ fan).volume())
    assert len(hits) == 564 and min(hits) > 1.0e-6
    return {
        "planar_samples": len(gaps),
        "max_planar_gap_mm": max(map(abs, gaps)),
        "seat_stroke_mm": stroke(1),
        "contact_probes": len(hits),
        "min_probe_overlap_mm3": min(hits),
        "heel_contact_arc_deg": [min(angles), max(angles)],
    }


if __name__ == "__main__":
    print(verify())
