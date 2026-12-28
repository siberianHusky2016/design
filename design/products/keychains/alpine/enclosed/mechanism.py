"""Alpine Enclosed. Positive Z faces the grips. All dimensions in mm."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import LineString, Point, Polygon, box
from shapely.affinity import scale

from design.core.geometry import circle, post, prism
from design.products.keychains.poppy_square import pivot
from design.products.toytem.parts.geometry import rot
from design.products.toytem.parts.spring import sector

from ..compact import mechanism as compact
from ..pull import fan
from ..squeeze import mechanism as prev
from . import spiral

HERE = Path(__file__).resolve().parent
LIMIT, EYE_Y, KEY_OPEN = spiral.MAX, compact.EYE_Y, compact.KEY_OPEN
INNER, OUTER, GX, GY = prev.INNER, prev.OUTER, prev.GX, prev.GY
PEG, PEG_LENGTH, FREE_END = prev.PEG, prev.PEG_LENGTH, prev.FREE_END
pad, mirror = prev.pad, prev.mirror
P = np.array([12.80, -10.50])
POST_R, STOP_R = 1.80, 1.50
PAD_BACK, SPRING_Z = 2.05, 2.16
PLATE_R, STEP_R, LIP_R = 14.0, 12.15, 12.50
WALL_R, CUP_R = 11.15, 13.55
PLATE_Z, STEP_Z = 1.0, 2.0
# The lip and wall end on whole layers measured from the outer print face.
LIP_Z, WALL_Z = INNER + pivot.FAN - 6.2, INNER + pivot.FAN - 5.2
WIDTH = 2 * pad().bounds[2]


@lru_cache(None)
def core():
    # Load nuts through +Y before installing the keyed plate and spring hubs.
    footprint = circle(11.9) & box(-5.30, -5.65, 5.30, 7)
    return compact.head() ^ prism(footprint, 2 * pivot.HALF, -pivot.HALF)


@lru_cache(None)
def frame_outline():
    eye = circle(10, 0, EYE_Y)
    plan = circle(2 * PLATE_R) | box(-1.95, EYE_Y, 1.95, -11) | eye
    plan = plan.buffer(0.8).buffer(-0.8)
    for angle, direction in [(0, -1), (LIMIT, 1)]:
        p = rot(-angle) @ P
        radial = p / np.linalg.norm(p)
        tangent = rot(-90) @ radial
        start = p + direction * tangent * (POST_R + STOP_R)
        ear = LineString([start, start - 5 * radial]).buffer(STOP_R, quad_segs=32)
        plan |= ear | mirror(ear)
    return plan - circle(KEY_OPEN, 0, EYE_Y) - spiral.socket()


@lru_cache(None)
def plate():
    # Print a pair flat side down. The raised step runs inside the moving lip.
    plan = frame_outline()
    raised = circle(2 * STEP_R) - spiral.socket()
    return prism(plan, PLATE_Z) + prism(raised, STEP_Z)


@lru_cache(None)
def frame():
    return plate() + plate().mirror((0, 0, 1))


@lru_cache(None)
def crown():
    # Keep the climbing-cam tread and scale the four lightening windows.
    # Replace the old follower arm so the new post passes outside the drum.
    source = fan.profile()
    factor = 1.24

    def grow(p):
        return scale(p, factor, factor, origin=(0, 0))

    face = grow(Polygon(source.exterior.coords) & box(-20, -5.53, 20, 20))
    face |= LineString([(4.1, -3.40), (8.4, -6.64), P]).buffer(2.02)
    face |= circle(5.62, *P)
    face = face.buffer(0.60).buffer(-0.60)
    for loop in source.interiors:
        window = Polygon(loop)
        if not (window.contains(Point(0, 0)) or window.contains(Point(fan.FOLLOWER))):
            face -= grow(window)
    return face.simplify(0.004) - circle(pivot.HUB)


@lru_cache(None)
def face(inner, front):
    plan = crown()
    if inner:
        plan |= circle(2 * CUP_R) - circle(pivot.HUB)
    if front:
        plan |= LineString([P, (13.78, -13.70), (GX + 0.12, GY)]).buffer(1.68) | pad()
    if inner:
        plan -= circle(fan.PORT, *P)
    return plan


@lru_cache(None)
def wall():
    # The drive socket is blind. It stops short of both the lip and the OD.
    notch = sector(10.5, 12.05, 37.0, 61.0)
    return circle(2 * CUP_R) - circle(2 * WALL_R) - notch


@lru_cache(None)
def lobe(inner, front):
    """Model each lobe facing +X on the +Z side before installation."""
    z = INNER if inner else OUTER
    part = prism(face(inner, front), pivot.FAN, z)
    if front:
        part += prism(pad(), z - PAD_BACK + 0.1, PAD_BACK)
    if inner:
        part += prism(wall(), z - WALL_Z + 0.1, WALL_Z)
        part += post(2 * CUP_R, WALL_Z - LIP_Z + 0.1, LIP_Z, 2 * LIP_R)
    else:
        # Each outer lobe drives the opposite inner cup via a single post.
        bottom = -INNER + FREE_END
        shaft = post(2 * POST_R, z - bottom + 0.1, bottom)
        shaft += post(PEG, PEG_LENGTH + FREE_END + 0.1, -INNER - PEG_LENGTH)
        part += shaft.translate((*P, 0))
    return part


@lru_cache(maxsize=128)
def moving(sign, angle):
    """Right grip +1, left grip -1. Negative angles allow spring installation."""

    def mount(part, side):
        return part.scale((sign, 1, side)).rotate((0, 0, -sign * angle))

    inner = mount(lobe(True, sign == 1), sign)
    outer = mount(lobe(False, sign == -1), -sign)
    spring = spiral.spring(angle, SPRING_Z).scale((sign, 1, sign))
    return inner, outer, spring


@lru_cache(None)
def fixed():
    return {
        "Frame": frame(),
        "Core": core(),
        **{
            k: p.rotate((0, 0, 90)) if k.startswith("Nut") else p
            for k, p in pivot.hardware().items()
        },
    }


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    result = dict(fixed())
    for side, opposite, sign, deg in [("R", "L", 1, right), ("L", "R", -1, left)]:
        cup, driver, spring = moving(sign, float(deg))
        result["Inner " + side] = cup
        result["Outer " + opposite] = driver
        result["Spring " + side] = spring
    return result


def printable():
    a = assembly()
    return {
        "01 Nut core": core().rotate((90, 0, 0)),
        "02 Front separator": plate(),
        "03 Rear separator": plate(),
        "04 Front spring": spiral.printable(),
        "05 Rear spring": spiral.printable(),
        "06 Front inner cup - right grip": a["Inner R"].rotate((0, 180, 0)),
        "07 Rear inner cup": a["Inner L"],
        "08 Front outer lobe - left grip": a["Outer R"].rotate((0, 180, 0)),
        "09 Rear outer lobe": a["Outer L"],
        "10 Front sleeve": a["Sleeve R"].rotate((0, 180, 0)),
        "11 Rear sleeve": a["Sleeve L"],
    }
