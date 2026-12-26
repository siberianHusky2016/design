"""MildCountry bearing stack, common end caps and size-dependent lobes."""

from functools import lru_cache
from math import isclose

from shapely import box
from shapely.affinity import scale, translate

from design.components.joints.snap_axle import SnapAxleFit
from design.core.geometry import circle, pose, prism, rounded_plate, turn
from design.products.mildcountry import profiles as m

from . import lobe as rotor

HALF = m.HALF
SPACER = 4.0
PLATE = 8.0
NOMINAL = (0.1, 0.1, 0.1, 0.1)
# Four free gaps lie between the bridge and each cap. Keep the face fixed
# while moving the gaps during a clearance sweep.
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


def stack(gaps=NOMINAL):
    """Inner wire face, spacer start and outer wire face from the midplane."""
    if (
        len(gaps) != 4
        or min(gaps) < 0
        or not isclose(sum(gaps), sum(NOMINAL), abs_tol=1e-8)
    ):
        raise ValueError("Distribute 0.40 mm of play across four nonnegative gaps")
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


@lru_cache(None)
def plate():
    """Identical left and right caps, with the axle A bearing seat inside."""
    recess = 1.2
    body = rounded_plate(backing(6.2), PLATE - recess, 0.55, 0.65)
    body = body.translate((0, 0, recess))
    rim = turn(
        [(0, 0), (4.5, 0), (5.7, recess), (5.7, recess + 0.1), (0, recess + 0.1)]
    )
    for x in (-HALF, HALF):
        body += rim.translate((x, 0, 0))
        body = FIT.cut_cap(body, x)
    return body - bearing_pocket().transform(pose(-HALF, 0, PLATE, side=-1)[:3])
