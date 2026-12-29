"""Alpine Pull. PETG bench mechanism with opposed #6-32 x 3/8 in pivots.

Y points up the stem to the head, Z along the screws, dimensions in mm.
The relaxed leaves print in the same plane as the back face of the frame.
"""

from functools import lru_cache
from math import cos, radians, sin
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely import LineString, Polygon, box
from shapely.affinity import scale

from design.core.geometry import mesh_of, post, prism
from design.products.keychains.alpine.shared import pivot

from . import fan, leaf

HERE = Path(__file__).resolve().parent
BACK = -pivot.HALF
RAIL = 1.23
FRONT = BACK + leaf.WIDTH
Z0, Z1 = FRONT + 0.3, 3.10
CENTRE_IN = pivot.HALF + pivot.PLAY / 3
CENTRE_OUT = CENTRE_IN + pivot.FAN + pivot.PLAY / 3
STROKE = leaf.PY - leaf.solve(leaf.MAX).pad[1]
SLOT_R = leaf.R + 0.22
SLOT_Y = leaf.PY - 0.22
TOP, BOTTOM = -15.2, -26.4
EYE = -53.1
SIDES = (-1, 1)


def rounded(poly, r):
    return poly.buffer(-r, join_style="mitre").buffer(r, quad_segs=7)


def strip_shape(deg=None, foot=False):
    pts = leaf.free_profile() if deg is None else leaf.profile(deg)
    if foot:
        a = radians(leaf.ANGLE)
        pts = np.vstack((leaf.ROOT - 1.45 * np.array([sin(a), cos(a)]), pts))
    return LineString(pts).buffer(
        leaf.THICK / 2, cap_style="flat", join_style="round", quad_segs=8
    )


@lru_cache(None)
def frame():
    head = pivot.center().trim_by_plane((0, 1, 0), -5.90)
    # Leaves put the broad rear face on the bed. Bridge each nut pocket
    # with a first layer of straight strands, then a shorter crossing layer
    # before the normal screw opening. Both roofs start on 0.20 mm layers.
    for roof in (-pivot.WEB / 2, pivot.SEAT):
        head -= prism(box(-2.12, -4.2, 2.62, 4.2), 0.21, roof - 0.01)
        head -= prism(box(-2.12, -2.12, 2.62, 2.12), 0.41, roof - 0.01)
    stem = box(-1.30, -44.0, 1.30, -5.0)
    root = rounded(box(-3.15, -46.6, 3.15, -42.80), 0.65)
    half = [
        (0, -43.2),
        (2.55, -43.45),
        (5.20, -49.6),
        (5.55, -54.8),
        (4.50, -57.3),
        (2.7, -58.95),
        (0, -59.5),
    ]
    loop = rounded(Polygon(half + [(-x, y) for x, y in half[-2:0:-1]]), 1.5)
    opening = LineString([(0, -51.65), (0, -54.35)]).buffer(3.05, quad_segs=20)
    body = prism((stem | root | loop) - opening, leaf.WIDTH, BACK)
    guide = prism(
        rounded(box(-RAIL, BOTTOM, RAIL, TOP - STROKE), 0.48),
        Z1 - FRONT + 0.15,
        FRONT - 0.15,
    )
    return head + body + guide


def print_frame():
    relaxed = strip_shape(None, True)
    fork = relaxed | scale(relaxed, xfact=-1, origin=(0, 0))
    return frame() + prism(fork, leaf.WIDTH, BACK)


@lru_cache(None)
def slider():
    # Horizontal seats receive one printed roller per pair of fans. The
    # narrow channel over the spine has two positive stops on the guide.
    right = [
        (0, -6.40),
        (12.4, -6.40),
        (14.95, -7.35),
        (15.22, -10.40),
        (14.15, -12.63),
        (12.46, -13.05),
        (4.65, -25.50),
        (7.4, -26.15),
        (12.60, -25.78),
        (13.66, -25.20),
        (13.66, -28.45),
        (10.1, -29.52),
        (6.84, -29.40),
        (3.8, -29.00),
        (0, -29.1),
    ]
    outside = rounded(Polygon(right + [(-x, y) for x, y in right[-2:0:-1]]), 0.70)
    opening = rounded(box(-RAIL - 0.25, BOTTOM, RAIL + 0.25, TOP), 0.50)
    for sign in SIDES:
        seat = LineString([(sign * 4.85, SLOT_Y), (sign * 11.88, SLOT_Y)]).buffer(
            SLOT_R, quad_segs=20
        )
        light = rounded(
            Polygon(
                [(sign * 3.08, -13.33), (sign * 10.14, -13.33), (sign * 3.08, -24.5)]
            ),
            0.59,
        )
        outside = outside - seat - light
    return prism(outside - opening, Z1 - Z0, Z0)


@lru_cache(None)
def roller(start):
    # Large front shoulder keeps the trigger on the guide. The small
    # integral round ends seat inside the two matching fans.
    extent = start - 0.18
    peg = post(2.26, 2 * (start + 1.51), -start - 1.51)
    # Print the long end down, with a 45° transition to the bearing surface.
    stem = post(3.60, 2 * extent - 0.65, -extent + 0.65)
    bevel = md.Manifold.cylinder(0.67, 1.13, 1.80, 64).translate((0, 0, -extent))
    collar = post(5.18, extent - Z1 - 0.68, Z1 + 0.68)
    # Begin the lip on a supported perimeter, then flare over two layers.
    taper = md.Manifold.cylinder(0.46, 2.16, 2.59, 64).translate((0, 0, Z1 + 0.24))
    return peg + stem + bevel + collar + taper


@lru_cache(None)
def fixed():
    return {"Frame": frame(), **pivot.hardware()}


@lru_cache(None)
def blades():
    return prism(fan.profile(), pivot.FAN)


def assembly(angle):
    assert 0 <= angle <= leaf.MAX
    result = dict(fixed())
    contact = leaf.solve(float(angle))
    result["Trigger"] = slider().translate((0, contact.pad[1] - leaf.PY, 0))
    spring = prism(strip_shape(angle, True), leaf.WIDTH, BACK)
    for side, z, sign, label in [
        ("R", CENTRE_IN, 1, "Inner"),
        ("L", CENTRE_OUT, -1, "Outer"),
    ]:
        wing = (
            blades()
            .scale((sign, 1, 1))
            .rotate((0, 0, -sign * angle))
            .translate((0, 0, z))
        )
        result[label + " R"] = wing
        result[label + " L"] = wing.mirror((0, 0, 1))
        result["Bar " + side] = roller(z).translate(
            (contact.pad[0] * sign, contact.pad[1], 0)
        )
        result["Leaf " + side] = spring.scale((sign, 1, 1))
    return result


def printable():
    hardware = fixed()
    parts = {
        "01 Frame and return leaves": print_frame(),
        "02 Pull trigger": slider(),
        "03 Long roller - outer lobes": roller(CENTRE_OUT),
        "04 Short roller - inner lobes": roller(CENTRE_IN),
    }
    for i in range(2):
        parts[f"0{i + 5} Flanged sleeve"] = hardware["Sleeve L"]
    for i in range(4):
        parts[f"{i + 7:02} Lobe"] = blades()
    return parts


if __name__ == "__main__":
    from itertools import combinations

    for name, p in printable().items():
        print(name, mesh_of(p).extents.round(3), p.volume())
    for angle in [0, 5, 15, 25, 30]:
        group = assembly(angle)
        print(
            angle,
            [
                (a, b, round((p ^ q).volume(), 4))
                for (a, p), (b, q) in combinations(group.items(), 2)
                if abs((p ^ q).volume()) > 1e-6
            ],
        )
