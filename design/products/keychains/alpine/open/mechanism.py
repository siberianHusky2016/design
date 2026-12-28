"""Alpine Open. Units are mm. +Z is the side with both squeeze grips."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import LineString, box

from design.core.geometry import circle, post, prism
from design.products.keychains.poppy_square import pivot
from design.products.toytem.interfaces import TRIGGER_SCREW
from design.products.toytem.parts.geometry import rot
from design.products.toytem.parts.spring import sector

from ..enclosed import mechanism as closed
from ..enclosed import spiral
from ..pull import fan

HERE = Path(__file__).resolve().parent
LIMIT, EYE_Y, KEY_OPEN = spiral.MAX, closed.EYE_Y, closed.KEY_OPEN
P, POST_R, STOP_R = closed.P, closed.POST_R, closed.STOP_R
GX, GY, WIDTH = closed.GX, closed.GY, closed.WIDTH
core, pad, mirror, crown = closed.core, closed.pad, closed.mirror, closed.crown
SPRING_Z, FRAME_Z, PAD_BACK = closed.SPRING_Z, 1.90, 2.70
FAN, FLANGE = 1.60, 1.00
BARREL = 2 * FAN + pivot.PLAY
HEAD = pivot.HALF + BARREL + FLANGE
TIP = HEAD - TRIGGER_SCREW
INNER, OUTER = closed.INNER, closed.INNER + FAN + pivot.PLAY / 3
PEG, PEG_LENGTH, FREE_END = closed.PEG, 1.30, closed.FREE_END
FORK_Z = INNER + FAN - 4.8
START, END = 29, 69


@lru_cache(None)
def frame_outline():
    # One flat, open frame. Four small stop arms end tangent to the post
    # paths. The two outer arms connect directly to the keyed hub.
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
    return plan - spiral.socket() - circle(KEY_OPEN, 0, EYE_Y)


@lru_cache(None)
def frame():
    return prism(frame_outline(), 2 * FRAME_Z, -FRAME_Z)


def pad_back(inner):
    # Terminate each grip on a whole 0.20 mm layer measured from its bed face.
    face_z = (INNER if inner else OUTER) + FAN
    return face_z - 0.2 * round((face_z - PAD_BACK) / 0.2)


@lru_cache(None)
def landing():
    return sector(10.75, 13.18, START, END).buffer(-0.48).buffer(0.48)


@lru_cache(None)
def fork():
    # Leave 320 degrees of the circumference open. The short bridge and
    # two prongs retain just the drive tab. The strip can expand freely.
    land = landing() - circle(22.30)
    return land - sector(10.5, 12.05, 37, 61)


@lru_cache(None)
def face(inner, front):
    plan = crown()
    if inner:
        # Local backing for the fork. Keep all four through windows.
        plan |= landing()
    if front:
        plan |= LineString([P, (13.78, -13.70), (GX + 0.12, GY)]).buffer(1.68) | pad()
    if inner:
        plan -= circle(fan.PORT, *P)
    return plan


@lru_cache(None)
def lobe(inner, front):
    z = INNER if inner else OUTER
    part = prism(face(inner, front), FAN, z)
    if front:
        back = pad_back(inner)
        part += prism(pad(), z - back + 0.1, back)
    if inner:
        part += prism(fork(), z - FORK_Z + 0.1, FORK_Z)
    else:
        bottom = -INNER + FREE_END
        shaft = post(2 * POST_R, z - bottom + 0.1, bottom)
        shaft += post(PEG, PEG_LENGTH + FREE_END + 0.1, -INNER - PEG_LENGTH)
        part += shaft.translate((*P, 0))
    return part


@lru_cache(maxsize=128)
def moving(sign, angle):
    """Each grip turns the inner lobe on one side and the opposite outer lobe."""

    def mount(part, side):
        return part.scale((sign, 1, side)).rotate((0, 0, -sign * angle))

    inner = mount(lobe(True, sign == 1), sign)
    outer = mount(lobe(False, sign == -1), -sign)
    spring = spiral.spring(angle, SPRING_Z).scale((sign, 1, sign))
    return inner, outer, spring


@lru_cache(None)
def fixed():
    # Reuse the existing hardware. Shorten the two sleeve barrels and
    # flanges to match the thinner lobe stack. The nut seats stay fixed.
    parts = dict(closed.fixed())
    parts["Frame"] = frame()
    sleeve = post(pivot.D, BARREL + 0.1, pivot.HALF, pivot.BORE)
    sleeve += post(10, FLANGE, HEAD - FLANGE, pivot.BORE)
    for side, sign in [("R", 1), ("L", -1)]:
        parts["Sleeve " + side] = sleeve.scale((1, 1, sign))
        bolt = parts["Screw " + side]
        parts["Screw " + side] = bolt.translate((0, 0, sign * (HEAD - pivot.HEAD)))
    return parts


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    result = dict(fixed())
    for side, opposite, sign, deg in [("R", "L", 1, right), ("L", "R", -1, left)]:
        inner, outer, spring = moving(sign, float(deg))
        result["Inner " + side] = inner
        result["Outer " + opposite] = outer
        result["Spring " + side] = spring
    return result


def printable():
    a = assembly()
    return {
        "01 Nut core": core().rotate((90, 0, 0)),
        "02 Open frame": frame(),
        "03 Front spring": spiral.printable(),
        "04 Rear spring": spiral.printable(),
        "05 Front inner lobe - right grip": a["Inner R"].rotate((0, 180, 0)),
        "06 Rear inner lobe": a["Inner L"],
        "07 Front outer lobe - left grip": a["Outer R"].rotate((0, 180, 0)),
        "08 Rear outer lobe": a["Outer L"],
        "09 Front sleeve": a["Sleeve R"].rotate((0, 180, 0)),
        "10 Rear sleeve": a["Sleeve L"],
    }
