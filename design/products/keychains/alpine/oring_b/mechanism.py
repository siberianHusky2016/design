"""Alpine O-ring B. The front grip side is +Z. Dimensions in mm."""

from functools import lru_cache
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely import LineString, box

from design.core.geometry import circle, post, prism
from design.products.toytem.parts.geometry import hex_post
from design.products.toytem.parts.spring import sector

from ..single import mechanism as single
from . import band

HERE = Path(__file__).resolve().parent
LIMIT, FAN = single.LIMIT, single.FAN
P, POST_R, STOP_R = single.P, single.POST_R, single.STOP_R
EYE_Y, KEY_OPEN, WIDTH = single.EYE_Y, single.KEY_OPEN, single.WIDTH
GX, GY, pad, mirror = single.GX, single.GY, single.pad, single.mirror
HALF, FLANGE, D, HUB = single.HALF, single.FLANGE, single.D, single.HUB
FLANGE_D, BORE, PORT = single.FLANGE_D, single.BORE, single.PORT
HEAD, NUT_SEAT, TIP = single.HEAD, single.NUT_SEAT, single.TIP
OUTER_L, FRAME_Z, INNER_L = -5.68, -3.96, -2.24
INNER_R, OUTER_R = 2.36, 4.08
PAD_BACK, POST_END = -0.80, 3.60
JOINT = 2.0
PEG_H, LIP_R, LAND_H = 2.8, 1.5, 1.4
crown = single.crown
shared = band.ring


@lru_cache(None)
def frame():
    return single.frame().translate((0, 0, FRAME_Z - single.FRAME_Z))


@lru_cache(None)
def rail():
    # Matching lower bearing arcs prevent axial squeeze of the rubber.
    return sector(7.35, 8.8, 198, 342).buffer(-0.5).buffer(0.5)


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


def revolved(profile):
    return md.Manifold.revolve(md.CrossSection([np.asarray(profile)]), 128)


@lru_cache(None)
def peg():
    r = band.PEG_R
    return revolved(
        [(0, -0.1), (r, -0.1), (r, 2.2), (LIP_R, 2.6), (LIP_R, PEG_H), (0, PEG_H)]
    )


@lru_cache(None)
def lobe(inner, front):
    z = (INNER_R if inner else OUTER_R) if front else (INNER_L if inner else OUTER_L)
    sign = 1 if inner == front else -1
    body = prism(face(inner, front), FAN, z)
    if front:
        body += prism(pad(), z - PAD_BACK + 0.1, PAD_BACK)
    if inner:
        features = prism(rail(), LAND_H + 0.1, -0.1)
        features += peg().translate((*band.peg(1, 0), 0))
        features = features.scale((1, 1, -1 if front else 1))
        body += features.translate((0, 0, z if front else z + FAN))
    else:
        lo, hi = (-POST_END, z + 0.1) if front else (z + FAN - 0.1, POST_END)
        body += post(2 * POST_R, hi - lo, lo).translate((*P, 0))
    return body.scale((sign, 1, 1))


@lru_cache(None)
def sleeve(front):
    # One continuous groove with 45-degree shoulders. The pilot joint is
    # above the rubber contact surface. Print each flange on the bed.
    if front:
        part = post(D, HALF - JOINT, JOINT) + post(FLANGE_D, FLANGE, HALF - FLANGE)
        part += post(6.6, 0.9, JOINT - 0.8)
        part -= post(7.60, HALF - HEAD + 0.1, HEAD)
    else:
        r, g, z = D / 2, band.AXLE_R, band.Z
        floor_half = band.CORD / 2
        # Keep the groove shoulders at 45 degrees. The upper taper
        # ends at the sleeve joint while the lower one meets the barrel.
        part = revolved(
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
    for half_width, depth in [(3.85 if front else 4.20, 0.20), (r, 0.40)]:
        start = HEAD - depth if front else -NUT_SEAT - 0.01
        part -= prism(box(-half_width, -r, half_width, r), depth + 0.01, start)
    return part - post(BORE, 2 * HALF + 2, -HALF - 1)


@lru_cache(None)
def fixed():
    hardware = single.fixed()
    return {
        "Frame": frame(),
        "Sleeve R": sleeve(True),
        "Sleeve L": sleeve(False),
        "Screw": hardware["Screw"],
        "Nut": hardware["Nut"],
    }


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
