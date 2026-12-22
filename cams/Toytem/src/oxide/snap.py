"""One printed cross clip locks the saddle onto two sliding T feet.

+Y points towards the lobes, +Z towards the logo. With the triggers in
place, offer the loop from +Z and push the clip from +X. Units are mm.
"""

from shapely import affinity as af
from shapely.geometry import Polygon, box

from cams.Toytem.src import toytem as t
from shared.cams import model as m
from shared.cams.contours import rounded

from . import stem

# The loop flares here. Both catches and the solid head fit entirely inside
# its original curved sides, with no external pads. Keep the 18.85 mm arms.
Y, Z = -119.8, -1.15
SEAT = 12.0
CATCH = -SEAT - 0.30
SLOT = 3.0  # half width in Y
PRONG = 2.75  # outer edge, 0.25 mm running clearance
GAP = 1.10  # half of the gap between the two flexible arms
HOOK = SLOT + 0.65
ROOT = CATCH + 18.85
RAMP_START = 0.68
RAMP_END = 2.20
RAMP_TIP = 2.36
INSET = 0.57
THICK = 3.2
PRESS = 0.75  # insertion envelope, inward at each tip
T_GAP = 0.24

# X offsets where the leading ramps meet the entry and reach full squeeze.
# Allow the same margin in the approach checks and the cutaway slider.
SQUEEZED_AT = SEAT - CATCH + RAMP_START
FREE_AT = SQUEEZED_AT + (RAMP_END - RAMP_START) * PRESS / (HOOK - RAMP_TIP)


def clip(press=0.0):
    """Flat fork. For fit checks only, approximate an inward bend at both tips.

    Keep the root of the rounded slot tangent to both arms. The test deflection
    varies from zero at the root to 'press' at each shoulder. This is only a
    geometric envelope, not a material or force simulation.
    """
    assert 0 <= press < GAP
    top = [
        (SEAT + 0.4, PRONG),
        (ROOT, PRONG),
    ]
    bottom = [(ROOT, GAP)]
    for i in range(1, 17):
        u = i / 16
        x = ROOT + (CATCH - ROOT) * u
        d = press * u * u * (3 - u) / 2
        top.append((x, PRONG - d))
        bottom.append((x, GAP - d))
    # Square rear shoulders capture the left wall. The short flats beyond
    # them keep the lead ramps compressed across the gaps around both feet.
    top += [
        (CATCH, HOOK - press),
        (CATCH - RAMP_START, HOOK - press),
        (CATCH - RAMP_END, RAMP_TIP - press),
        (CATCH - RAMP_END - 0.1, 2.2 - press),
        (CATCH - RAMP_END - 0.1, GAP + 0.16 - press),
        (CATCH - RAMP_END + 0.06, GAP - press),
    ]
    arm = Polygon(top + bottom[::-1] + [(SEAT + 0.4, GAP)])
    spine = box(ROOT, -PRONG, SEAT + 0.45, PRONG) - m.circle(2 * GAP, ROOT, 0)
    # Follow the outer flare. The long corner points toward the ribbon eyes.
    # Leave room for the 0.30 mm of play between heel and hook shoulders.
    skin = af.translate(t.press_ext().buffer(-INSET), yoff=-Y)
    heel = box(SEAT, -3.75, SEAT + 7, 3.75) & skin
    head = heel.buffer(-0.4).buffer(0.4)
    profile = spine | head | arm | af.scale(arm, 1, -1, origin=(0, 0))
    return m.prism(profile, THICK, -THICK / 2).translate((0, Y, Z))


def _recess(side):
    # Leave a square stop at the bottom. The left opening is slightly longer
    # to let fine tweezers pinch the two hooks after a dry fit.
    half = 4.42 if side < 0 else 4.15
    opening = rounded(-2.05, -half, 2.05, half, 0.92)
    return m.prism(opening, 8).rotate((0, 90 * side, 0)).translate((side * SEAT, Y, Z))


def joint():
    rail, saddle = stem.rail_base(), stem.saddle_base()
    saddle -= _recess(1) + _recess(-1)
    # Bring the feet in by 0.5 mm without thinning their necks. Each socket
    # leaves 1.36 mm of material behind the recessed catch at the neck.
    neck = box(6.6, -126.4, 10.4, -108)
    tip = rounded(5.55, -129.2, 11.5, -125.4, 0.6)
    foot = (neck | tip).buffer(0.55).buffer(-0.55).simplify(0.005)
    for side in (-1, 1):
        shape = af.scale(foot, side, 1, origin=(0, 0))
        rail += m.prism(shape, 10.5, -6.4)
        saddle -= m.prism(shape.buffer(T_GAP), 11, -6.7)
    # Cut both parts with the same rectangular tool. The short roof bridges
    # across Z when the stem and loop are printed standing on their ends.
    passage = m.prism(
        box(-20, Y - SLOT, 20, Y + SLOT), THICK + 0.6, Z - THICK / 2 - 0.3
    )
    return rail - passage, saddle - passage, clip()
