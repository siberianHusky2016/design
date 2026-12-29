"""One moving spiral links two opposing lobe pairs. Dimensions in mm, front +Z."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import LineString, Point, Polygon, box
from shapely.affinity import scale

from design.core.geometry import circle, post, prism
from design.products.toytem.interfaces import TRIGGER_SCREW
from design.products.toytem.parts.axle import fastener
from design.products.toytem.parts.geometry import hex_post, rot
from design.products.toytem.parts.spring import sector

from ..compact import mechanism as compact
from ..pull import fan
from ..shared import pivot
from . import spiral

HERE = Path(__file__).resolve().parent
LIMIT, FAN = 28, 1.60
P = np.array([12.80, -10.50])
POST_R, STOP_R = 1.80, 1.50
EYE_Y, KEY_OPEN, WIDTH = compact.EYE_Y, compact.KEY_OPEN, compact.WIDTH
GX, GY, pad, mirror = compact.GX, compact.GY, compact.pad, compact.mirror
HALF, FLANGE, D, HUB = 6.80, 1.00, 11.40, 11.80
FLANGE_D, BORE, PORT = 14.40, 4.10, 4.00
HEAD, NUT_SEAT, JOINT = 3.20, 3.00, 1.20
TIP = HEAD - TRIGGER_SCREW
OUTER_L, FRAME_Z, INNER_L = -5.60, -3.90, -2.20
SPRING_Z, INNER_R, OUTER_R = -0.40, 2.20, 4.00
DOG_H, FORK_H, PAD_BACK, POST_END = 2.20, 2.20, -0.80, 3.60
FORK_Z = INNER_R - FORK_H


@lru_cache(None)
def frame():
    # The two posts locate the stops. The entire frame can pivot on the
    # same barrel as the lobes, clear of the spring between the inner pair.
    plan = circle(15.5) | box(-1.78, EYE_Y, 1.78, -5) | circle(10, 0, EYE_Y)
    for angle, direction in [(0, -1), (LIMIT, 1)]:
        p = rot(-angle) @ P
        radial = p / np.linalg.norm(p)
        start = p + direction * (rot(-90) @ radial) * (POST_R + STOP_R)
        join = (4.8, -3.8) if not angle else (0, -11.6)
        arm = LineString([start, start - 4.6 * radial, join]).buffer(
            STOP_R, quad_segs=32
        )
        plan |= arm | mirror(arm)
    plan = plan.buffer(0.8, quad_segs=16).buffer(-0.8, quad_segs=16)
    hub, eye = circle(HUB), circle(KEY_OPEN, 0, EYE_Y)
    # Keep the original two-pass contour order. The first vertex affects
    # prism's simplification and the exact triangles in the released STL.
    outline = Polygon((plan - hub - eye).exterior)
    return prism(outline - hub - eye, FAN, FRAME_Z)


@lru_cache(None)
def crown():
    # Enlarge the tread and four windows. Replace the follower with the
    # arm that carries the post through the opposite inner lobe.
    source = fan.profile()

    def grow(p):
        return scale(p, 1.24, 1.24, origin=(0, 0))

    face = grow(Polygon(source.exterior.coords) & box(-20, -5.53, 20, 20))
    face |= LineString([(4.1, -3.40), (8.4, -6.64), P]).buffer(2.02)
    face |= circle(5.62, *P)
    face = face.buffer(0.60).buffer(-0.60)
    for loop in source.interiors:
        window = Polygon(loop)
        if not (window.contains(Point(0, 0)) or window.contains(Point(fan.FOLLOWER))):
            face -= grow(window)
    # Retain the fan's bore pass to preserve the window vertex order for
    # both lobe sets, then widen the bearing band for the recessed flange.
    plan = face.simplify(0.004) - circle(pivot.HUB)
    plan |= circle(14.90)
    plan |= circle(6.40, *P)
    return plan - circle(HUB)


@lru_cache(None)
def landing():
    a = spiral.TIP
    return sector(12.8, 15.45, a - 21, a + 19).buffer(-0.46).buffer(0.46)


@lru_cache(None)
def fork():
    a = spiral.TIP
    return landing() - circle(26.4) - sector(12.7, 14.35, a - 13, a + 11)


@lru_cache(None)
def dogs():
    # Clock the keys against the working sides of the two hub slots.
    return sector(5.95, 6.95, 79, 105) | sector(5.95, 6.95, -101, -75)


@lru_cache(None)
def face(inner, front):
    # The right-hand inner lobe and both outer lobes keep the same tread.
    plan = crown()
    if inner and front:
        plan |= landing()
    if front:
        plan |= LineString([P, (13.78, -13.70), (GX + 0.12, GY)]).buffer(1.68) | pad()
    if inner:
        plan -= circle(PORT, *P)
    return plan


@lru_cache(None)
def lobe(inner, front):
    """Return each part in its installed orientation at the released stops."""
    z = (INNER_R if inner else OUTER_R) if front else (INNER_L if inner else OUTER_L)
    sign = 1 if inner == front else -1
    body = prism(face(inner, front), FAN, z)
    if front:
        body += prism(pad(), z - PAD_BACK + 0.1, PAD_BACK)
    if inner and front:
        body += prism(fork(), FORK_H + 0.1, FORK_Z)
    if not inner:
        # The front post passes through the rear inner bearing all the way
        # to the frame. Both stop faces see the full post diameter.
        lo, hi = (-POST_END, z + 0.10) if front else (z + FAN - 0.1, POST_END)
        body += post(2 * POST_R, hi - lo, lo).translate((*P, 0))
    body = body.scale((sign, 1, 1))
    if inner and not front:
        body += prism(dogs(), DOG_H + 0.1, z + FAN - 0.1)
    return body


@lru_cache(None)
def sleeve(front):
    """Counterbores face the bed. The stepped bore starts with two short bridges."""
    lo, hi = (JOINT, HALF) if front else (-HALF, JOINT)
    part = post(D, hi - lo, lo)
    part += post(FLANGE_D, FLANGE, HALF - FLANGE if front else -HALF)
    if front:
        part -= post(7.60, HALF - HEAD + 0.1, HEAD)
        part -= post(8.00, 1.10, JOINT - 0.1)
    else:
        part -= hex_post(8.36, -HALF - 0.10, -NUT_SEAT)
        part += post(7.60, 0.90, JOINT - 0.10)
    r = BORE / 2
    # Inward from the hardware seat. The matching tongue centers the
    # two barrel halves without transmitting screw preload to the lobes.
    for half_width, depth in [(3.85 if front else 4.20, 0.20), (r, 0.40)]:
        start = HEAD - depth if front else -NUT_SEAT - 0.01
        part -= prism(box(-half_width, -r, half_width, r), depth + 0.01, start)
    return part - post(BORE, 2 * HALF + 2, -HALF - 1)


@lru_cache(None)
def fixed():
    screw, nut = fastener(TRIGGER_SCREW, HEAD, NUT_SEAT)
    return {
        "Frame": frame(),
        "Sleeve R": sleeve(True),
        "Sleeve L": sleeve(False),
        "Screw": screw,
        "Nut": nut,
    }


@lru_cache(maxsize=256)
def moving(sign, angle):
    return tuple(
        lobe(inner, (sign == 1) == inner).rotate((0, 0, -sign * angle))
        for inner in (True, False)
    )


@lru_cache(maxsize=160)
def spring_local(total):
    return spiral.spring(total, SPRING_Z)


def shared(left, right):
    # The spring's reference frame follows the left-hand lobe. The other
    # end turns clockwise by the sum of both squeezes in this local frame.
    return spring_local(left + right).rotate((0, 0, left))


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    result = dict(fixed())
    result["Inner R"], result["Outer L"] = moving(1, right)
    result["Inner L"], result["Outer R"] = moving(-1, left)
    result["Spring"] = shared(left, right)
    return result


def printable():
    a = assembly()
    return {
        "01 Rear sleeve - nut recess": a["Sleeve L"],
        "02 Rear outer lobe - right post": a["Outer L"],
        "03 Frame and ring eye": frame(),
        "04 Rear inner lobe - two keys": a["Inner L"],
        "05 Shared spring": spiral.printable(),
        "06 Front inner lobe - right grip": a["Inner R"].rotate((0, 180, 0)),
        "07 Front outer lobe - left grip": a["Outer R"].rotate((0, 180, 0)),
        "08 Front sleeve - screw recess": a["Sleeve R"].rotate((0, 180, 0)),
    }
