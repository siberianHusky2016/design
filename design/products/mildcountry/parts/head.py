"""MildCountry bearing stack, common end caps and size-dependent lobes."""

from functools import lru_cache
from math import sqrt

import numpy as np
from shapely import Polygon, box
from shapely.affinity import scale, translate

from design.components.joints.snap_axle import SnapAxleFit
from design.core.geometry import circle, pose, prism, rounded_plate, turn
from design.products.mildcountry import profiles as m

from . import lobe as rotor

HALF = m.HALF
SPACER = 4.0
PLATE = 8.0
BOSS_RADIUS = 6.2
WEB_WIDTH = 5.8
WEB_THICKNESS = 3.2
NOMINAL = (0.1, 0.1, 0.1, 0.1)
# Four free gaps between each bridge face and its fully seated cap.
FACE = round(m.WIDTH / 2 + 2 * (m.BOSS + m.LAYER) + SPACER + sum(NOMINAL), 8)
FIT = SnapAxleFit(bridge_half=m.WIDTH / 2, face=FACE, plate=PLATE)
SEAT = FIT.seat
RING_D = rotor.RING_D
STUD_D = rotor.STUD_D
LIP_D = rotor.LIP_D
STUD_HEIGHT = rotor.STUD_HEIGHT
groove = FIT.groove
bearing_pocket = FIT.bearing_pocket


@lru_cache(None)
def axle(h):
    return FIT.axle(h)


def cap_lift(gaps):
    """Extra axial travel, up to the hooks resting on the cap ledge."""
    extra = sum(gaps) - sum(NOMINAL)
    if (
        len(gaps) != 4
        or min(gaps) < 0
        or not -1e-8 <= extra <= FIT.catch_clearance + 1e-8
    ):
        raise ValueError("Four nonnegative gaps must fit within the retained stack")
    return max(extra, 0.0)


def stack(gaps=NOMINAL):
    """Inner wire face, spacer start and outer wire face from the midplane."""
    cap_lift(gaps)
    inside = FIT.bridge_half + m.BOSS + m.LAYER + gaps[0]
    spacer_start = inside + gaps[1]
    outside = spacer_start + SPACER + gaps[2]
    return inside, spacer_start, outside


def backing(radius):
    """Use the same axle pitch on the cap and center bridge."""
    end = scale(circle(2 * radius), xfact=7.85 / radius, origin=(0, 0))
    return (translate(end, xoff=-HALF) | translate(end, xoff=HALF)).convex_hull


def lobe(spec):
    return rotor.lobe(spec, FIT)


def ring_path(spec, t, shaft_diameter=FIT.groove_diameter):
    return rotor.ring_path(spec, t, shaft_diameter)


@lru_cache(None)
def spacer():
    """Join the two axle bores with a narrow web to clear both wires."""
    rings = circle(8.8, -HALF) | circle(8.8, HALF)
    web = box(-HALF, -1.6, HALF, 1.6)
    profile = (rings | web).buffer(1.2).buffer(-1.2)
    bore = round(FIT.shaft + 2 * FIT.radial_clearance, 8)
    return prism(profile - circle(bore, -HALF) - circle(bore, HALF), SPACER)


def _boss():
    """Flare from the bed at 45 degrees and roll into the full-height bearing."""
    r, foot, corner = BOSS_RADIUS, 4.5, 0.65
    bottom = r - foot + corner * (sqrt(2) - 1)
    return turn(
        [(0, 0), (foot, 0)]
        + [
            (r - corner + corner * np.cos(t), bottom + corner * np.sin(t))
            for t in np.linspace(-np.pi / 4, 0, 9)
        ]
        + [
            (r - corner + corner * np.cos(t), PLATE - corner + corner * np.sin(t))
            for t in np.linspace(0, np.pi / 2, 13)
        ]
        + [(0, PLATE)]
    )


def _web():
    """Blend the waist into the circular ends with tangent arcs in plan."""
    w = WEB_WIDTH / 2
    r = BOSS_RADIUS
    # The fillet center lies above the waist. Its distance to either
    # axle center must equal the sum of the two radii for tangency.
    fillet = (HALF**2 + w**2 - r**2) / (2 * (r - w))
    t = np.linspace(-np.arctan2(HALF, w + fillet), np.arctan2(HALF, w + fillet), 51)
    curve = np.c_[fillet * np.sin(t), w + fillet * (1 - np.cos(t))]
    # Continue the neck inside each boss before joining the two solids.
    edge = np.vstack(([-4.0, curve[0, 1]], curve, [4.0, curve[-1, 1]]))
    profile = Polygon(np.vstack((edge, edge[::-1] * [1, -1])))
    return rounded_plate(profile, WEB_THICKNESS, 0.8, 0.8).translate(
        (0, 0, (PLATE - WEB_THICKNESS) / 2)
    )


@lru_cache(None)
def plate():
    """One narrow link between two full-depth seats. Both caps are identical."""
    boss = _boss()
    body = _web()
    for x in (-HALF, HALF):
        body += boss.translate((x, 0, 0))
        body = FIT.cut_cap(body, x)
    return body - bearing_pocket().transform(pose(-HALF, 0, PLATE, side=-1)[:3])
