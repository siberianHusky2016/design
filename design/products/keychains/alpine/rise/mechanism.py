"""Alpine Rise. Two elliptical cams replace O-ring B's round pegs on parts 04 and 05."""

from functools import lru_cache
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely import Polygon, unary_union
from shapely.affinity import rotate

from design.core.geometry import circle, prism
from design.products.toytem.parts.geometry import rot
from design.products.toytem.parts.spring import sector

from ..oring_b import mechanism as old
from . import band

HERE = Path(__file__).resolve().parent
LIMIT, FAN, WIDTH = old.LIMIT, old.FAN, old.WIDTH
P, POST_R, PORT = old.P, old.POST_R, old.PORT
EYE_Y, KEY_OPEN = old.EYE_Y, old.KEY_OPEN
GX, GY, pad, mirror = old.GX, old.GY, old.pad, old.mirror
HALF, FLANGE, D, HUB = old.HALF, old.FLANGE, old.D, old.HUB
HEAD, NUT_SEAT, TIP = old.HEAD, old.NUT_SEAT, old.TIP
OUTER_L, FRAME_Z, OUTER_R = old.OUTER_L, old.FRAME_Z, old.OUTER_R
INNER_L, INNER_R = -2.28, 2.42
PAD_BACK, POST_END = -0.78, old.POST_END
LIP, PEG_H = 0.40, 3.00
crown, frame, sleeve, fixed = old.crown, old.frame, old.sleeve, old.fixed
shared = band.ring


def land_h(front):
    return 1.4 if front else 1.6


@lru_cache(None)
def rail():
    # Both ends are shortened so the descending rubber strand clears the rail.
    return sector(7.35, 8.80, 225, 315).buffer(-0.50).buffer(0.50)


def outline(offset=0):
    # True parallel curves keep the retaining lip the same width all around.
    a = np.arange(160) * np.pi / 80
    return band.contact(a) + offset * band.unit(a)


def shoe(sign=1, angle=0, offset=0):
    points = outline(offset) * [sign, 1]
    return Polygon(points @ rot(-sign * angle).T)


@lru_cache(None)
def stud():
    # Flange grows 0.4 mm in two 0.2 mm layers, then ends in a flat cap.
    layers = [(-0.10, 0.0), (2.20, 0.0), (2.60, LIP), (PEG_H, LIP)]
    n = len(outline())
    points = np.vstack(
        [np.column_stack([outline(d), np.full(n, z)]) for z, d in layers]
    )
    faces = []
    for j in range(len(layers) - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            faces += [(a, b, b + n), (b + n, a + n, a)]
    last = (len(layers) - 1) * n
    for i in range(1, n - 1):
        faces += [(0, i + 1, i), (last, last + i, last + i + 1)]
    part = md.Manifold(md.Mesh(points.astype("f4"), np.array(faces, dtype="u4")))
    assert part.status() == md.Error.NoError and part.volume() > 0
    return part


@lru_cache(None)
def backing():
    # Cover the entire travel of the opposite lip. Preserve relief around
    # the axle and leave windows where neither contact needs backing.
    left = shoe(-1, 0, LIP)
    sweep = unary_union(
        [rotate(left, a, origin=(0, 0)) for a in np.linspace(0, 2 * LIMIT, 113)]
    )
    foot = circle(17.8) | sweep.buffer(0.23) | shoe(1, 0, LIP).buffer(0.27)
    return foot.simplify(0.004) - circle(HUB)


@lru_cache(None)
def face(inner, front):
    return (old.face(True, front) | backing()) if inner else old.face(False, front)


@lru_cache(None)
def lobe(inner, front):
    if not inner:
        return old.lobe(False, front)
    z, sign = (INNER_R, 1) if front else (INNER_L, -1)
    part = prism(face(True, front), FAN, z)
    if front:
        part += prism(pad(), z - PAD_BACK + 0.1, PAD_BACK)
    contacts = prism(rail(), land_h(front) + 0.10, -0.10) + stud()
    part += contacts.scale((1, 1, -sign)).translate((0, 0, z if front else z + FAN))
    return part.scale((sign, 1, 1))


@lru_cache(maxsize=256)
def moving(sign, angle):
    return tuple(
        lobe(inner, (sign == 1) == inner).rotate((0, 0, -sign * angle))
        for inner in (True, False)
    )


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    parts = dict(fixed())
    parts["Inner R"], parts["Outer L"] = moving(1, right)
    parts["Inner L"], parts["Outer R"] = moving(-1, left)
    parts["O-ring"] = shared(left, right)
    return parts


def printable():
    parts = old.printable()
    for name in tuple(parts):
        if name.startswith("04 "):
            del parts[name]
            parts["04 Rear inner lobe - left cam"] = lobe(True, False)
        elif name.startswith("05 "):
            parts[name] = lobe(True, True).rotate((0, 180, 0))
    return dict(sorted(parts.items()))
