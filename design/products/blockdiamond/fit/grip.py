"""Study 10 hand parts, in mm. +X is the size face and +Z the screw side.

The grip stations follow the independent Z4 .3 model's released outline.
The solid hub, shallow back frame, pin land and flat bed face are for FDM.
"""

from functools import lru_cache

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from shapely import affinity
from shapely.geometry import Polygon

from design.core.geometry import post, prism

from .. import model as m
from ..direct.grip import _ease, _loft, _round_rect
from ..sculpt import trim as previous
from . import cover

STOP = 100.60
CROSS = 109.60
PIN_HEAD = 4.30
BACK = -4.50
BADGE = 125.70
BACK_MARK = BADGE
RAIL_CLEAR = 0.21
SIZE_FLOOR = 3.10
REAR_FLOOR = 3.90
BAR = 65.40
BASE = 76.00


def _wing():
    # Both wings roll in on front and rear. Raise the lower curve slightly
    # to keep the first layer under the center, clear of the supports.
    stations = np.array(
        [
            # distance along the axle, half depth, toward head, toward hand
            (0, 5.76, 66.30, 75.42),
            (5.8, 5.86, 66.30, 75.40),
            (6.8, 5.90, 66.73, 75.38),
            (8, 5.94, 67.89, 75.35),
            (10, 5.99, 69.49, 75.31),
            (13, 6.01, 70.24, 75.35),
            (16, 5.98, 70.42, 75.21),
            (19, 5.87, 70.19, 74.70),
            (21.7, 5.61, 69.53, 73.82),
            (22.8, 5.30, 69.40, 73.25),
            (23.47, 4.73, 69.56, 72.80),
            (23.94, 3.93, 70.02, 72.23),
            (24.0, 3.40, 70.41, 72.03),
        ]
    )
    s = np.unique(np.r_[np.linspace(0, 24, 121), stations[:, 0]])
    z = np.r_[-s[:0:-1], s]
    w, top, bottom = PchipInterpolator(stations[:, 0], stations[:, 1:])(np.abs(z)).T
    rows = _round_rect(
        w, (bottom - top) / 2, 1.35 + _ease((np.abs(z) - 9) / 14) * 0.6, 12
    )
    rows[:, :, 1] -= ((bottom + top) / 2)[:, None]
    return _loft(
        np.dstack((rows, np.broadcast_to(z[:, None], rows.shape[:2])))
    ).simplify(0.002)


def _hub():
    # Round the edges at the underside, leaving a level center for both crimps.
    s = np.array(
        [
            [65.4, 6.10, 8.20, 3.70],
            [66.1, 6.07, 8.16, 3.61],
            [67.7, 5.91, 8.10, 3.30],
            [70.4, 5.84, 8.03, 3.11],
            [73.5, 5.77, 7.99, 2.91],
            [75.2, 5.66, 7.94, 2.84],
            [75.60, 5.60, 7.89, 2.76],
            [75.82, 5.41, 7.76, 2.55],
            [75.95, 5.19, 7.60, 2.40],
            [76.0, 4.92, 7.43, 2.17],
        ]
    )
    d = np.unique(np.r_[np.linspace(BAR, BASE, 62), s[:, 0]])
    a, b, r = PchipInterpolator(s[:, 0], s[:, 1:])(d).T
    ring = _round_rect(a, b, r, 14)
    return _loft(
        np.stack(
            (
                ring[:, :, 0],
                -np.broadcast_to(d[:, None], ring.shape[:2]),
                ring[:, :, 1],
            ),
            axis=-1,
        )
    )


@lru_cache(None)
def trigger_blank():
    """Undrilled sliding grip, including the keyed 1.20 mm spring seat."""
    rim = m.rail(cover.outline(1.10), BAR - 1.20, BAR + 0.15)
    return (
        (_hub() + _wing() + rim) - m.rail(cover.outline(0.25), BAR - 2, BAR)
    ).simplify(0.0008)


def _boot(front_rise=0.0, back=BACK):
    # The taper matches the molded thumb fork. Widen the narrowest station
    # to leave material around the keyed socket and transverse pin.
    s = np.array(
        [
            # axial station, half width, front face, corner
            (100.60, 3.89, 3.70, 3.12),
            (101.00, 3.97, 3.79, 3.17),
            (105.78, 4.10, 3.98, 3.15),
            (109.20, 4.56, 4.34, 2.86),
            (111.32, 5.04, 4.42, 2.48),
            (113.28, 5.77, 4.47, 2.03),
            (114.55, 6.34, 4.50, 1.78),
            (120.40, 8.93, 4.50, 1.50),
            (131.48, 13.90, 4.50, 1.46),
            (134.70, 15.39, 4.50, 1.43),
        ]
    )
    r = 1.24
    v = np.r_[
        np.linspace(STOP, 134.70, 117)[:-1],
        134.70 + r * np.sin(np.linspace(0, np.pi / 2, 17)),
    ]
    e = np.minimum(v, 134.70)
    radius = np.maximum(0.0, r**2 - (v - e) ** 2)
    q = r - np.sqrt(radius)
    a, b, f = PchipInterpolator(s[:, 0], s[:, 1:])(e).T
    if front_rise:
        # Optional cross-screw cheek. Keep the rear bed face and the
        # thumb-loop section fixed. Blend into the stock socket mouth.
        u = np.clip((e - 101.0) / 12.0, 0, 1)
        b += front_rise * u * u * (3 - 2 * u)
    ring = _round_rect((b - back) / 2 - q, a - q, f - q, 14)
    x = ring[:, :, 0] + ((b + back) / 2)[:, None]
    z = ring[:, :, 1]
    y = -np.broadcast_to(v[:, None], x.shape)
    neck, seat = _loft(np.stack((x, y, z), axis=-1)).split_by_plane((0, 1, 0), -131.48)
    saddle = PchipInterpolator(
        [0, 2.56, 5.36, 7.64, 8.74, 12.69, 15.60],
        [0, 0.03, 0.71, 2.62, 2.90, 1.74, 0.22],
    )

    def cup(xyz):
        xyz[:, 1] -= saddle(abs(xyz[:, 2])) * _ease((-xyz[:, 1] - 131.48) / 4.46)
        return xyz

    return (neck + seat.refine_to_length(0.65).warp_batch(cup)).simplify(0.002)


def _loop():
    # Sample the reference jacket centerline, extending both ends inside
    # the plastic fork. The back rests on a continuous narrow strip.
    right = np.array(
        [
            [10.10, 132.05],
            [11.98, 136.48],
            [15.54, 146.00],
            [17.42, 156.29],
            [17.02, 165.65],
            [14.10, 174.56],
            [8.47, 180.40],
            [0.0, 182.95],
        ]
    )
    knots = np.vstack((right, right[-2::-1] * [-1, 1]))
    t = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(knots, axis=0), axis=1))]
    path = CubicSpline(t, knots)(np.linspace(0, t[-1], 321))
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    radial = np.column_stack((tang[:, 1], -tang[:, 0]))
    angle = np.linspace(-0.75 * np.pi, 0.75 * np.pi, 37)
    dx = np.r_[-2.97, 3.13 * np.cos(angle), -2.97]
    du = np.r_[-1.39, 3.05 * np.sin(angle), 1.39]
    pts = path[:, None, :] + radial[:, None, :] * du[None, :, None]
    x = np.broadcast_to(BACK + 2.97 + dx[None, :], pts.shape[:2])
    return _loft(np.stack((x, -pts[:, :, 1], pts[:, :, 0]), axis=-1)).simplify(0.002)


def panel():
    return m.fillet(Polygon([(0, 13.32), (-9.68, -7.42), (9.68, -7.42)]), 2.0)


def island():
    return m.fillet(Polygon([(0, 7.04), (-5.42, -4.15), (5.42, -4.15)]), 1.14)


def number():
    """The size reads upright with the sling above the head."""
    return affinity.scale(previous.number(), xfact=-0.72, yfact=-0.72, origin=(0, 0))


def back_badge():
    return affinity.scale(previous.badge(), xfact=0.84, yfact=0.84, origin=(0, 0))


def rear_rim():
    return panel() - panel().buffer(-0.90)


def _badge(shape, sign, depth, h):
    return prism(shape, h, depth).rotate((0, sign * 90, 0)).translate((0, -BADGE, 0))


def size_paint():
    return _badge(number(), 1, SIZE_FLOOR, 0.095)


def rear_paint():
    return _badge(back_badge(), -1, REAR_FLOOR, 0.095)


@lru_cache(None)
def thumb():
    socket = m.rail(
        m.rr(3.8 + 2 * RAIL_CLEAR, 5.4 + 2 * RAIL_CLEAR, 1.50 + RAIL_CLEAR),
        STOP - 1,
        STOP + 17,
    )
    pin = post(2.60, 20, -10).rotate((0, 90, 0)).translate((0, -CROSS, 0))
    cap = post(4.66, 4, PIN_HEAD - 1.0).rotate((0, 90, 0)).translate((0, -CROSS, 0))
    relief = _badge(panel() - island(), 1, 3.30, 2.1) + _badge(panel(), 1, 3.70, 2.1)
    relief += _badge(number(), 1, SIZE_FLOOR, 1.0)
    relief += _badge(back_badge(), -1, REAR_FLOOR, 1.2) + _badge(
        rear_rim(), -1, 4.10, 1.0
    )
    return ((_boot() + _loop()) - socket - pin - cap - relief).simplify(0.001)
