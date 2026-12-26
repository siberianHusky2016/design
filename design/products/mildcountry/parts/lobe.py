"""MildCountry silver-wire lobe and the elastic path around its stud."""

from functools import lru_cache

import manifold3d as md
import numpy as np

from design.components.hardware import wire
from design.components.joints.snap_axle import SnapAxleFit
from design.core.geometry import pose, post, turn
from design.products.mildcountry import profiles as m

STUD_D = 3.8
LIP_D = 5.8
STUD_HEIGHT = 3.8
RING_D = 1.0
PAIR_ANGLE = 20


def lobe_tool(spec):
    # Local X follows the pair. Y is the transverse groove width.
    return pose(*m.polar(spec.eye, spec.angle), a=PAIR_ANGLE)


def ring_path(spec, t, shaft_diameter):
    """Tangent centerline about the return stud and the opposite axle."""
    stud, shaft = m.band_centres(spec, t)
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
    """Retain a 1 mm radial lip with a 45 degree overhang on the post."""
    r, lip = STUD_D / 2, LIP_D / 2
    return turn(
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
def _wire_blank(spec, fit):
    """Adapt the common lobe blank to the paired wire ports."""
    root = md.Manifold.cylinder(0.50, 2.67, 2.1, 64)
    plug = post(5.05, m.LAYER).translate((*m.polar(spec.eye, spec.angle), 0))
    blank = m.lobe(
        spec,
        bore=fit.lobe_bore,
        boss_diameter=fit.boss,
        slot_radius=fit.slot_radius,
    )
    body = blank + plug + root.translate((*m.STUD, m.LAYER))
    return body - wire.ports(wire.HEAD_TURN).transform(lobe_tool(spec)[:3])


@lru_cache(None)
def lobe(spec, fit: SnapAxleFit):
    """Replace the cord stud and extend the boss into the bearing pocket."""
    body = _wire_blank(spec, fit) - post(6.6, 4, m.LAYER).translate((*m.STUD, 0))
    body += _stud()
    return body + post(
        fit.boss, fit.seat + 0.1, m.LAYER + m.BOSS - 0.1, hole=fit.lobe_bore
    )
