"""Alpine O-ring B. The front grip side is +Z. Dimensions in mm."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import LineString, box

from design.core.geometry import circle, post, prism
from design.products.toytem.parts.geometry import hex_post

from ..oring import mechanism as original
from . import band

HERE = Path(__file__).resolve().parent
LIMIT, FAN = original.LIMIT, original.FAN
P, POST_R, STOP_R = original.P, original.POST_R, original.STOP_R
EYE_Y, KEY_OPEN, WIDTH = original.EYE_Y, original.KEY_OPEN, original.WIDTH
GX, GY, pad, mirror = original.GX, original.GY, original.pad, original.mirror
HALF, FLANGE, D, HUB = original.HALF, original.FLANGE, original.D, original.HUB
FLANGE_D, BORE, PORT = original.FLANGE_D, original.BORE, original.PORT
HEAD, NUT_SEAT, TIP = original.HEAD, original.NUT_SEAT, original.TIP
OUTER_L, FRAME_Z, INNER_L = original.OUTER_L, original.FRAME_Z, original.INNER_L
INNER_R, OUTER_R = original.INNER_R, original.OUTER_R
PAD_BACK, POST_END = original.PAD_BACK, original.POST_END
JOINT = original.JOINT
PEG_H, LIP_R, LAND_H = original.PEG_H, original.LIP_R, original.LAND_H
crown, frame, rail, peg = original.crown, original.frame, original.rail, original.peg
shared = band.ring


@lru_cache(None)
def inner_support():
    # Flat bearing face behind the opposite stud tip throughout its sweep.
    phi = np.deg2rad(np.linspace(90 + band.CLOCK, 90 + band.CLOCK + 2 * LIMIT, 85))
    track = LineString(band.ARM * band.unit(phi)).buffer(LIP_R + 0.23)
    land = circle(17.8) | track | circle(3.65, *band.peg(1, 0))
    return land - circle(HUB)


@lru_cache(None)
def face(inner, front):
    plan = crown()
    if inner:
        plan |= inner_support()
    if front:
        plan |= LineString([P, (13.78, -13.70), (GX + 0.12, GY)]).buffer(1.68) | pad()
    if inner:
        plan -= circle(PORT, *P)
    return plan


@lru_cache(None)
def lobe(inner, front):
    if not inner:
        return original.lobe(False, front)
    z, sign = (INNER_R, 1) if front else (INNER_L, -1)
    body = prism(face(inner, front), FAN, z)
    if front:
        body += prism(pad(), z - PAD_BACK + 0.1, PAD_BACK)
    features = prism(rail(), LAND_H + 0.1, -0.1)
    features += peg().translate((*band.peg(1, 0), 0))
    features = features.scale((1, 1, -1 if front else 1))
    body += features.translate((0, 0, z if front else z + FAN))
    return body.scale((sign, 1, 1))


@lru_cache(None)
def sleeve(front):
    # One continuous groove with 45-degree shoulders. The pilot joint is
    # above the rubber contact surface. Print each flange on the bed.
    if front:
        return original.sleeve(True)
    r, g, z = D / 2, band.AXLE_R, band.Z
    floor_half = band.CORD / 2
    # The longer rear taper keeps the 45 degree slope at the smaller
    # groove radius. Stop the front taper exactly at the sleeve joint.
    part = original.revolved(
        [
            (0, -HALF),
            (FLANGE_D / 2, -HALF),
            (FLANGE_D / 2, -HALF + FLANGE),
            (r, -HALF + FLANGE),
            (r, z - floor_half - (r - g)),
            (g, z - floor_half),
            (g, z + floor_half),
            (g + (JOINT - z - floor_half), JOINT),
            (0, JOINT),
        ]
    )
    part -= hex_post(8.36, -HALF - 0.10, -NUT_SEAT)
    part -= post(7.0, 1.10, JOINT - 1.0)
    r = BORE / 2
    for half_width, depth in [(4.20, 0.20), (r, 0.40)]:
        part -= prism(
            box(-half_width, -r, half_width, r), depth + 0.01, -NUT_SEAT - 0.01
        )
    return part - post(BORE, 2 * HALF + 2, -HALF - 1)


@lru_cache(None)
def fixed():
    return {**original.fixed(), "Sleeve L": sleeve(False)}


@lru_cache(maxsize=256)
def moving(sign, angle):
    return tuple(
        lobe(inner, (sign == 1) == inner).rotate((0, 0, -sign * angle))
        for inner in (True, False)
    )


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    result = dict(fixed())
    result["Inner R"], result["Outer L"] = moving(1, right)
    result["Inner L"], result["Outer R"] = moving(-1, left)
    result["O-ring"] = shared(left, right)
    return result


def printable():
    a = assembly()
    return {
        "01 Rear sleeve - groove and nut recess": a["Sleeve L"],
        "02 Rear outer lobe - right post": a["Outer L"],
        "03 Frame and ring eye": frame(),
        "04 Rear inner lobe - left peg": a["Inner L"],
        "05 Front inner lobe - right grip": a["Inner R"].rotate((0, 180, 0)),
        "06 Front outer lobe - left grip": a["Outer R"].rotate((0, 180, 0)),
        "07 Front sleeve - pilot and screw recess": a["Sleeve R"].rotate((0, 180, 0)),
    }
