"""BlockDiamond B4 draft. +Y toward the head, Z along the two axles. All lengths in mm."""

from dataclasses import dataclass
from functools import lru_cache
from math import asin, cos, degrees, exp, hypot, radians, sin, sqrt

import manifold3d as md
import numpy as np
from shapely import affinity as af
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from design.components.hardware import screw, wire
from design.components.joints.keyed import along_y
from design.core.geometry import circle, hexagon, post, prism

from . import spring

M = md.Manifold
HALF = 6.60
RADIUS = 29.0
EYE = 20.7
START = 19.0
SWEEP = 46.0
PIN = 5.0
PIN_R = 1.05
TIP_WIDTH = 1.88
FINGER_X = 1.70
SLIDE_GAP = 0.285
THICK = 4.0
AXLE_R = 3.0
BORE = 4.1
CROWN_DEPTH = 2.35
GRIP = 73.0
PORT_X = 10.8
LEVEL = 13.7
TOP = 15.6
SEAT = 54.0
HEAD_SEAT = 23.55
NUT = TOP + screw.SCREW_LENGTH - screw.NUT_H - 0.8
COLLAR = SEAT - spring.INSTALLED
BLACK = "#252932"
BLUE = "#1555B4"
WHITE = "#E9EDF3"
STEEL = "#939FA9"
COLORS = {"black": BLACK, "blue": BLUE, "white": WHITE}
SIDES = (-1, 1)
# Position measured from the center plane along each half axle.
LAYERS = {-1: (5.6, 11.55), 1: (13.5, 20.05)}


def polar(r, a):
    return np.array([r * cos(radians(a)), r * sin(radians(a))])


def cable_eye(t):
    return polar(EYE, START - t * SWEEP) - [HALF, 0]


def pin(t):
    return polar(PIN, SWEEP * (0.5 - t)) - [HALF, 0]


def compression(t):
    return float(pin(0)[1] - pin(t)[1])


def travel(t):
    x, y = cable_eye(t)
    x0, y0 = cable_eye(0)
    return sqrt(hypot(x0 - PORT_X, y0 + GRIP) ** 2 - (x - PORT_X) ** 2) - y - GRIP


def fillet(p, r):
    return p.buffer(-r, quad_segs=12).buffer(r, quad_segs=12)


def rr(w, d, r):
    return fillet(box(-w / 2, -d / 2, w / 2, d / 2), r)


def bar(points, r):
    return LineString(points).buffer(r, quad_segs=14)


def xy(g, d, z):
    return prism(g, d, z)


def rail(p, top, bottom):
    return along_y(p, -top, -bottom, 0)


def core(w=0):
    return rr(6.6 + 2 * w, 6.2 + 2 * w, 1.9 + w)


def handle(w=0):
    return rr(11.6 + 2 * w, 10.8 + 2 * w, 1.8 + w)


def vertical_bore(d, start, end):
    return rail(circle(d), start, end)


def post_at(d, h, x, y, z):
    return post(d, h, z).translate([x, y, 0])


def reflect(s, axis, sign):
    if sign == 1:
        return s
    return s.mirror(np.eye(3)[axis].tolist())


def main_holes(g):
    for sign in SIDES:
        g -= post_at(BORE, 60, sign * HALF, 0, -30)
    return g


def center_bridge():
    plate = bar([(-HALF, 0), (HALF, 0)], 4.8) | fillet(box(-5.45, -17.6, 5.45, 1), 1.45)
    g = main_holes(xy(plate, 9.6, -4.8))
    g += rail(core(), 16, 60.6)
    g -= vertical_bore(7.6, -6, TOP)
    # As on the Toytem axle, bridge in two directions before the round bore.
    r = BORE / 2
    g -= rail(circle(7.6) & box(-4, -r, 4, r), TOP - 0.1, TOP + 0.20)
    g -= rail(box(-r, -r, r, r), TOP + 0.15, TOP + 0.40)
    return g - vertical_bore(BORE, TOP - 0.1, 62)


def saddle():
    # Small pilot centers the bottom coil without a tight snap fit.
    return rail(circle(19.2) - core(0.24), SEAT, 56.6) + rail(
        circle(8.9) - core(0.24), SEAT - 0.8, SEAT + 0.1
    )


def grip_limit():
    return GRIP + 12.3 + travel(1) + 0.55


def thumb():
    stop = grip_limit()
    stem = rail(handle(), 56.6, stop + 16)
    # A through side slot admits the square-drive screw's standard plain hex nut.
    half = 4.18
    tip = half * 2 / sqrt(3)
    slot = Polygon(
        [(-half, -7), (-half, tip / 2), (0, tip), (half, tip / 2), (half, -7)]
    )
    stem -= rail(core(0.20), 55, 60.6)
    stem -= vertical_bore(BORE, 60.3, NUT + 6.2)
    stem -= rail(slot, NUT, NUT + 3.28)
    # The broad shoulder doubles as a secondary limit for the trigger.
    b = fillet(
        Polygon(
            [
                (-7.2, -stop),
                (7.2, -stop),
                (7.2, -stop - 9),
                (16.9, -stop - 28),
                (13, -stop - 30),
                (-13, -stop - 30),
                (-16.9, -stop - 28),
                (-7.2, -stop - 9),
            ]
        ),
        1.7,
    )
    arc = [
        (-13, -26),
        (-16, -33),
        (-18, -42),
        (-17.6, -50),
        (-15.8, -56),
        (-12, -60.2),
        (-7, -63.2),
        (0, -64.2),
        (7, -63.2),
        (12, -60.2),
        (15.8, -56),
        (17.6, -50),
        (18, -42),
        (16, -33),
        (13, -26),
    ]
    loop = bar([(x, y - stop) for x, y in arc], 3.1)
    cap = xy((b | loop).buffer(0.5).buffer(-0.5), 11.6, -5.8).rotate((0, 90, 0))
    # Keep a single flat print face. Cut back the opposite face for a lighter loop.
    cap -= M.cube((6, 51, 50)).translate((1.45, -stop - 81, -25))
    # A recessed block diamond on each face remains visible with a single material.
    diamond = Polygon([(-6, 0), (0, 8), (6, 0), (0, -8)])
    cut = (
        xy(diamond - diamond.buffer(-1.3, join_style="mitre"), 1.4, 5.2)
        .rotate((0, 90, 0))
        .translate((0, -stop - 19, 0))
    )
    number = (
        circle(1.12, -2.18, -1.7)
        | bar([(-0.72, 2.25), (1.68, 2.25), (1.68, -2.25), (-0.72, -2.25)], 0.41)
        | bar([(-0.28, 0), (1.76, 0)], 0.41)
    )
    badge = xy(number, 1.4, 5.2).rotate((0, 90, 0)).translate([0, -stop - 19, 0])
    return (stem + cap) - cut - cut.mirror((1, 0, 0)) - badge


def pusher():
    # Four separately accessible posts. Their top faces are in contact in nominal CAD.
    footprint = circle(18.2) | rr(9.0, 41.0, 2.2)
    g = rail(footprint - core(SLIDE_GAP), COLLAR - 5.4, COLLAR)
    # Extend bearing length from 5.4 to 8.8 mm to reduce cocking of the shared collar.
    g += rail(rr(10.0, 9.4, 2.25) - core(SLIDE_GAP), COLLAR - 8.8, COLLAR - 5.2)
    for side in SIDES:
        for sign, (z, _) in LAYERS.items():
            x = -sign * FINGER_X
            mid = side * (z + THICK + 1.85)
            p = af.translate(rr(TIP_WIDTH, 2.5, 0.25), x, mid)
            g += rail(p, PIN_R - pin(0)[1], COLLAR - 5.0)
            g += rail(af.translate(rr(3.3, 2.8, 0.45), x, mid), 6, COLLAR - 5.0)
    return g


def grip():
    # Curved finger faces. One piece slides onto the rail before the spring seat.
    half = [
        (0, 4.1),
        (8, 4.1),
        (15, 3.9),
        (20, 3.45),
        (24, 2.5),
        (28, 2.6),
        (32, 4.1),
        (34, 4.8),
        (35, 3.0),
        (34, -1.9),
        (31, -3.0),
        (27, -3.6),
        (23, -3.3),
        (18, -2.75),
        (10, -3.1),
        (7.6, -4.7),
        (0, -5.2),
    ]
    arch = fillet(Polygon(half + [(-x, y) for x, y in half[-2:0:-1]]), 0.8)
    wing = xy(arch, 13.2, -6.6).rotate((0, 90, 0)).translate((0, -GRIP - 5, 0))
    hub = rail(rr(15.5, 16, 2.6), GRIP - 3.4, GRIP + 12.3)
    g = wing + hub
    for side in SIDES:
        for sign in SIDES:
            x = sign * PORT_X
            z = side * LEVEL
            # Each return loop turns over its own rounded saddle.
            q = bar(
                [
                    (sign * 4.3, side * 5.2),
                    (x, z - wire.PAIR * side),
                    (x, z + wire.PAIR * side),
                ],
                2.85,
            )
            g += rail(q, GRIP, GRIP + 6.7)
            cutter = wire.ports(wire.WING_TURN).transform(
                wire.axes_matrix(
                    [0, 0, -side], [sign, 0, 0], [0, -1, 0], [x, -GRIP, z]
                )[:3]
            )
            g -= cutter
    # Recessed TOY remains visible on a single-filament print.
    label = unary_union(
        [
            bar([(-4.72, 1.8), (-2.22, 1.8)], 0.425),
            bar([(-3.47, 1.8), (-3.47, -1.95)], 0.425),
            rr(3.0, 4.58, 1.24) - rr(1.34, 2.92, 0.48),
            bar([(2.2, 1.85), (3.42, 0), (4.67, 1.85)], 0.43),
            bar([(3.42, 0), (3.42, -1.93)], 0.43),
        ]
    )
    name = xy(label, 1.25, 7.15).rotate((0, 90, 0)).translate((0, -GRIP - 4, 0))
    return g - rail(handle(0.335), GRIP - 5, GRIP + 14) - name


@lru_cache(None)
def outline():
    def rim(a):
        return RADIUS * exp(-0.245 * radians(a))

    def strip(inner, a, b, inset):
        angles = np.linspace(a, b, 100)
        return Polygon(
            [polar(rim(u) - inset, u) for u in angles]
            + [polar(inner, u) for u in angles[::-1]]
        )

    hub = unary_union(
        [circle(11.6), circle(6.2, 17, -2), circle(6, 10, -1.8)]
    ).convex_hull
    g = fillet((strip(1, -9, 103, 0) | hub).buffer(0.9).buffer(-0.9), 0.92)
    for a in np.linspace(-5.7, 99.5, 16):
        g -= circle(1.62, *polar(rim(a) + 0.18, a))
    r = AXLE_R + 0.28
    end = degrees(2 * asin((r - AXLE_R) / (4 * HALF))) - 0.03
    slot = LineString(
        [polar(2 * HALF, a) for a in np.linspace(end, SWEEP - end, 146)]
    ).buffer(r + 0.00014, quad_segs=124)
    g -= slot | circle(2 * AXLE_R + 0.46)
    for a, b, inner in [(-1, 9, 18.05), (29, 51, 18.05), (61, 92, 9.4)]:
        g -= fillet(strip(inner, a, b, 3.25), 0.87)
    assert g.is_valid and g.geom_type == "Polygon" and len(g.interiors) == 5
    return af.translate(g, xoff=-HALF)


@lru_cache(None)
def lobe():
    g = xy(outline(), THICK, 0)
    x, y = cable_eye(0)
    # Entry is on the pin side. The U-turn is on the opposite face.
    c, s = polar(1, START)
    tool = wire.ports(CROWN_DEPTH).transform(
        wire.axes_matrix([c, s, 0], [s, -c, 0], [0, 0, -1], [x, y, THICK])[:3]
    )
    return (g - tool) + post_at(2 * PIN_R, 3.45, *pin(0), THICK - 0.05)


def bush(d, h):
    return (post(6, d) + post(7.0, h)) - post(BORE, d + 1, -0.5)


def endplate(nut):
    z = 21.4
    lip = 4.15 if nut else 3.1
    p = bar([(-HALF, 0), (HALF, 0)], 5.9)
    g = main_holes(xy(p, HEAD_SEAT - z + lip, z))
    for sign in SIDES:
        c = (
            hexagon(8.36, lip + 1, HEAD_SEAT).rotate((0, 0, 30))
            if nut
            else post(7.6, lip + 1, HEAD_SEAT)
        )
        g -= c.translate((sign * HALF, 0, 0))
    return g


@dataclass(frozen=True)
class Part:
    solid: md.Manifold
    qty: int
    color: str
    bed: tuple = (0, 0, 0)


@lru_cache(None)
def designs():
    return {
        "01_bridge": Part(center_bridge(), 1, "white", (-90, 0, 0)),
        "02_thumb": Part(thumb(), 1, "black", (0, -90, 0)),
        "03_collar": Part(pusher(), 1, "blue", (90, 0, 0)),
        "04_seat": Part(saddle(), 1, "white", (90, 0, 0)),
        "05_trigger": Part(grip(), 1, "black", (90, 0, 0)),
        "06_right": Part(lobe(), 2, "blue"),
        "07_left": Part(lobe().mirror([1, 0, 0]), 2, "blue"),
        "08_inner_bush": Part(bush(5, 0.6), 4, "white"),
        "09_outer_bush": Part(bush(7.9, 3.5), 4, "white"),
        "10_spacer": Part(post(7.0, 3.7, hole=BORE), 4, "white"),
        "11_head_cap": Part(endplate(False), 1, "black"),
        "12_nut_cap": Part(endplate(True), 1, "black"),
    }
