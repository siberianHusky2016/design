"""Gold #2 tabletop cam head. Millimetres. Never use for climbing or loads.

Local Z runs along the axles. Plate Z=0 is the outside of the two protective
rims, Z=8 is the lobe-facing surface. The axles start at the head midplane.
The stationary pads limit tilt. Only the round bosses turn in bearing seats.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import LineString
from shapely.affinity import scale, translate

import mechanism as a

m = a.m
GOLD = m.SIZES[2]
HALF = m.HALF
PLATE = 8.0
FACE = 29.6
SEAT = 1.2
SPACER = 4.0
PAD_HEIGHT = 3.8
PAD_WIDTH = 1.8
PAD_ARC_RADIUS = 5.6
PAD_HALF_ANGLE = 22
FAR_RADIUS = 2 * HALF + PAD_ARC_RADIUS
STUD_D = 3.8
LIP_D = 5.8
STUD_HEIGHT = 3.8
RING_D = 1.0


def backing(radius):
    """Lengthen just the round ends to give both pad roots a flat base."""
    end = scale(a.circle(2 * radius), xfact=7.85 / radius, origin=(0, 0))
    return (translate(end, xoff=-HALF) | translate(end, xoff=HALF)).convex_hull


def pad_profile(pivot, far):
    """Wrap each mirrored pad around its adjacent axle like a parenthesis."""
    assert pivot in (-1, 1)
    t = np.deg2rad(np.linspace(-PAD_HALF_ANGLE, PAD_HALF_ANGLE, 49))
    direction = -pivot if far else pivot
    axis = np.c_[
        direction * (HALF + PAD_ARC_RADIUS * np.cos(t)), PAD_ARC_RADIUS * np.sin(t)
    ]
    return LineString(axis).buffer(PAD_WIDTH / 2, quad_segs=16)


@lru_cache(None)
def supports(pivot, face_z, extrusion_sign):
    """Project a matched pair from one bridge or cap face, leaving the seat open."""
    assert extrusion_sign in (-1, 1)
    shape = pad_profile(pivot, far=True)
    # Mirror the finished solid so the tessellation is symmetric too.
    # Overlap the parent by 0.1 mm and round only the contact edges.
    pad = a.rounded_plate(shape, PAD_HEIGHT + 0.1, 0.20).translate((0, 0, -0.1))
    pair = pad + pad.mirror((1, 0, 0))
    return pair.transform(a.pose(z=face_z, side=extrusion_sign)[:3])


def ring_path(t, shaft_diameter=5.4):
    """Tangent centerline around the Gold stud and grooved shaft, pivot at (0, 0)."""
    stud, shaft = m.band_centres(GOLD, t)
    r0, r1 = (STUD_D + RING_D) / 2, (shaft_diameter + RING_D) / 2
    dx, dy = np.subtract(shaft, stud)
    mid = np.arctan2(dy, dx)
    half = np.arccos((r0 - r1) / np.hypot(dx, dy))
    points = []
    for center, r, lo, hi in (
        (stud, r0, half, 2 * np.pi - half),
        (shaft, r1, -half, half),
    ):
        theta = np.linspace(mid + lo, mid + hi, 33)
        points.extend(center + r * np.c_[np.cos(theta), np.sin(theta)])
    return points + points[:1]


def _stud():
    """Retain a 1 mm radial lip and its 45 degree overhang on the narrower post."""
    r, lip = STUD_D / 2, LIP_D / 2
    return a.turn(
        [
            (0, -0.1),
            (r + 0.5, -0.1),
            (r + 0.5, 0),
            (r, 0.5),
            (r, 2.25),
            (lip, 3.25),
            (lip, STUD_HEIGHT),
            (0, STUD_HEIGHT),
        ]
    ).translate((*m.STUD, m.LAYER))


@lru_cache(None)
def lobe(*, pads=True):
    """Keep the original Gold windows unless the V2.2 pads need wider lands."""
    # Remove only the old stud above the solid lobe face.
    body = a.lobe(GOLD) - a.post(6.6, 4, m.LAYER).translate((*m.STUD, 0))
    body += _stud()
    if pads:
        # Fill the old windows with a small overlap, then cut the revised windows.
        # Keep the fourth window, the wire holes and the slot exactly as on Gold.
        for lo, hi in ((0, GOLD.angle - 10), (GOLD.angle + 10, 50), (57, 75)):
            old = m.soften(m.sector(GOLD, lo, hi, 20.2, 4.35), 1.05)
            new = m.soften(m.sector(GOLD, lo, hi, 21.6, 4.35), 1.05)
            body += a.prism(old.buffer(0.05), m.LAYER)
            body -= a.prism(new, m.LAYER + 0.2, -0.1)
    # A 5.2 mm boss projects 4 mm after seating in the bearing pocket.
    return body + a.post(8.4, SEAT + 0.1, m.LAYER + 3.9, hole=m.BORE)


@lru_cache(None)
def spacer():
    """Keep both flat faces and the original wire clearance at the center web."""
    base = a.spacer()
    return base.scale((1, 1, SPACER / base.bounding_box()[5]))


@lru_cache(None)
def plate(*, pads=True):
    """Identical left and right caps, with the A pocket on the inside."""
    recess = 1.2
    body = a.rounded_plate(backing(6.2), PLATE - recess, 0.55, 0.65)
    body = body.translate((0, 0, recess))
    # A 45 degree wall blends each full-height protective rim into the web.
    rim = a.turn(
        [(0, 0), (4.5, 0), (5.7, recess), (5.7, recess + 0.1), (0, recess + 0.1)]
    )
    for x in (-HALF, HALF):
        body += rim.translate((x, 0, 0))
        body -= a.post(4.5, PLATE + 1, -0.5).translate((x, 0, 0))
        body -= a.post(6.8, 3.4, -1).translate((x, 0, 0))
    pocket = a.post(8.7, SEAT) + md.Manifold.cylinder(0.15, 4.5, 4.35, 64)
    body -= pocket.transform(a.pose(-HALF, 0, PLATE, side=-1)[:3])
    return body + supports(-1, PLATE, 1) if pads else body


@lru_cache(None)
def axle(h):
    """V2.1 printed axle in its assembled axial coordinates. A = -1, B = +1."""
    assert h in (-1, 1)
    stop = FACE + (SEAT if h == -1 else 0)
    groove = 8.2 if h == -1 else 26.6
    radius = 2.9
    profile = [(0, -stop), (radius, -stop)]
    # 1.4 mm wide, 0.2 mm deep grooves for the two opposite return rings.
    for z in (-groove, groove):
        profile.extend(
            (radius - cut, z + dz)
            for dz, cut in (
                (-0.70, 0),
                (-0.61, 0.04),
                (-0.49, 0.16),
                (-0.37, 0.20),
                (0.37, 0.20),
                (0.49, 0.16),
                (0.61, 0.04),
                (0.70, 0),
            )
        )
    rod = a.turn([*profile, (radius, stop), (0, stop)])
    floor = a.SIDE - (SEAT if h == 1 else 0)
    collar = a.post(7.6, 1.05, floor - 1.15)
    rod += collar.transform(a.pose(side=h)[:3])

    # Keep the original split, flared nose and side relief from the Blue study.
    lip, end = FACE + PLATE - 2.4 + 0.1, FACE + PLATE - 0.3
    tip = a.turn(
        [
            (0, stop - 0.04),
            (2.05, stop - 0.04),
            (2.05, lip),
            (2.5, lip),
            (2.5, lip + 0.38),
            (1.96, end),
            (0, end),
        ]
    )
    relief = a.post(4.30, 10, stop - 0.1)
    tip ^= relief.translate((0.35, 0, 0)) + relief.translate((-0.35, 0, 0))
    split = md.Manifold.cube((1.25, 7, 11), True).translate((0, 0, stop + 6.25))
    root = a.post(1.25, 7, -3.5).rotate((90, 0, 0))
    split += root.translate((0, 0, stop + 0.75))
    flare = a.Polygon(
        [(-0.625, lip), (0.625, lip), (1.02, end + 0.10), (-1.02, end + 0.10)]
    )
    split += a.prism(flare, 8, -4).rotate((90, 0, 0))
    for side in (-1, 1):
        rod += (tip - split).transform(a.pose(side=side)[:3])
    return rod
