"""PRETZL Contour V4.1. Millimetres in the assembled front view, +Z out.

Each moving post goes through a slot before the elastic goes on. Both
elastic paths remain in view until a rigid keeper closes the pocket.
"""

from functools import lru_cache

import numpy as np
from shapely import LineString
from shapely.affinity import translate

from design.components.hardware import screw
from design.core.geometry import circle, hexagon
from design.core.geometry import turn as revolve
from design.products.toytem.parts.spring import sector

from .. import crown, fairing, formed, grip, grooved
from .. import model as m
from ..model import C, H, P, Part, cylinder, slab, xy
from . import large_logo
from .band import HUB, ORBIT, POST, START, Band
from .stopper import CAM_ENTRY, ENTRY_PLAY, HANDLE_ENTRY, HEAD, pin, port

BLACK, WHITE, ORANGE = "#191b1e", "#faf9f6", "#ff8816"
BORE, NUT_AF = 4.1, 8.45
CAM_DECK, HANDLE_DECK = 12.6, 7.4
CAM_BAND = Band(C, 48, -1, CAM_DECK - 0.7, m.THROW)
HANDLE_BAND = Band(H, -126, 1, HANDLE_DECK + 0.7, 120.0)
UNFOLD = HANDLE_BAND.travel
ADVANCE = m.UNFOLD - UNFOLD
FOLDED = m.OUTWARD + m.LUG_PHASE + ADVANCE
LUG = xy(H, m.LUG_OFFSET, FOLDED)
INDEX = xy(H, 7.4, 133)
PEG = 2 * POST
HOUSING_FLOOR = 9.8


def cam_limit(handle):
    """Advance the heel pin by the deleted free stroke, keeping final contact."""
    assert 0 <= handle <= UNFOLD
    return m.cam_limit(handle + ADVANCE)


def nut_trap(p, bottom, top):
    return hexagon(NUT_AF, top - bottom, bottom).translate((*p, 0))


def arc(band, extra=0):
    a = band.fixed_angle + band.sign * START
    return m.arc_slot(
        band.center,
        ORBIT,
        a - band.sign * extra,
        a + band.sign * (band.travel + extra),
        PEG,
        play=0.45,
    )


def chassis():
    # Replace the entire old ring land, peg, tool bore, axle and stop slot.
    body = fairing.locate(crown.chassis())
    body -= cylinder(C, 35, 11, 26)
    body += cylinder(C, 35.4, 11.8, 15.6)
    # This bearing ring limits axial play to 0.4 mm and keeps the moving
    # post off the housing floor. It sits outside the recess in the cam.
    body += slab(circle(30, *C) - circle(27.5, *C), 15.5, 16.2)
    body -= cylinder(C, 2 * HUB + 0.6, 11, 16)
    body -= cylinder(CAM_BAND.fixed, 2 * (HEAD + ENTRY_PLAY), 11, 16)
    body -= slab(arc(CAM_BAND) | port(CAM_BAND, CAM_ENTRY), 11, 16)
    # Room for the broad handle indexing boss through the cam's whole sweep.
    path = [xy(C, m.CH, m.OUTWARD - a) for a in np.linspace(0, m.THROW, 101)]
    body -= slab(LineString(path).buffer(10.55, quad_segs=40), 11, 16.2)
    # At the entry angle the heel flange must pass through the frame
    # before the pin can slide back to rest. Allow 3° on either side.
    entry = [
        xy(C, m.CH, m.OUTWARD - a)
        for a in np.linspace(CAM_ENTRY - 3, CAM_ENTRY + 3, 17)
    ]
    body -= slab(LineString(entry).buffer(12.95, quad_segs=40), 11, 16.2)
    body -= cylinder(P, BORE, 11, 34)
    # The full rear plane prints on the bed, without a bridged recess.
    body = body.trim_by_plane((0, 0, 1), CAM_DECK)
    return body - nut_trap(P, 11, 14.8)


def handle():
    # A flat outside face puts both pins upward without a supported grip well.
    heel = circle(7.7, *LUG)
    plan = (grip.PLAN | heel).buffer(2.0).buffer(-2.0)
    body = slab(plan, 0, 9.8, 1.35, 0.58)
    ys = np.linspace(38, 48, 32)
    height = 5.4 + 4.4 * formed._ease((ys - 38) / 10)
    body ^= formed._ramp([(-2, 5.4), *zip(ys, height), (106, 9.8)], -1)
    body -= slab(grip._well(), 7.8, 11, foot=0.8)
    body -= cylinder(H, 12.2, -1, 3.8)
    body -= cylinder(H, 8.1, 3.5, 7)
    body += pin(HANDLE_BAND.moving(0), 5.2, HANDLE_DECK)
    # This taller pin acts on the chassis shoulder, outside the band.
    return body + cylinder(LUG, 2 * m.LUG_R, 5.2, 15)


def sleeve():
    # 0.2 mm free at each side of the grip when the screw is snug.
    body = cylinder(H, 11.6, 0, 3.6) + cylinder(H, 7.5, 3.4, 5.6)
    body += cylinder(H, 5.8, 5.4, 6.6)
    body -= cylinder(H, 7.8, -1, 2.8)
    return body - cylinder(H, BORE, 2.5, 7.5)


def carrier():
    # The heel pin hits these two walls; the band post clears its slot ends.
    gap = np.degrees(np.arcsin((m.LUG_R + 0.008) / m.LUG_OFFSET))
    lo, hi = FOLDED - gap, FOLDED + UNFOLD + gap
    plan = circle(24.8, *H)
    for a, b in ((lo - 22, lo), (hi, hi + 22)):
        plan |= translate(sector(10.5, 17.1, a, b), *H)
    # Keep a rim outside the round entry hole on the carrier.
    plan |= circle(8.6, *HANDLE_BAND.moving(HANDLE_ENTRY))
    body = slab(plan, 5.6, HANDLE_DECK)
    body -= slab(arc(HANDLE_BAND, 2.5) | port(HANDLE_BAND, HANDLE_ENTRY), 5.4, 7.6)
    # Broaden the bearing above the band for the pilot seat in the heel.
    boss = [(0, 7.2), (HUB, 7.2), (HUB, 9.0), (4.1, 9.7), (4.1, 10.2), (0, 10.2)]
    body += revolve(boss).translate((*H, 0))
    body += pin(HANDLE_BAND.fixed, 7.2, HANDLE_DECK)
    body += cylinder(INDEX, 3.6, 7.2, 13.4)
    body += cylinder(H, 5.8, 10, 11.4)
    body -= cylinder(H, 6.3, 5.4, 7.0)
    return body - cylinder(H, BORE, 5.5, 12)


def anchor():
    # A flange behind the cam captures the hub and peg as a single piece.
    # Both posts point up on the bed. Neither relies on a press fit.
    plan = (circle(11.4, *C) | circle(6.2, *CAM_BAND.fixed)).convex_hull
    body = slab(plan, 15.6, 17.6)
    body -= slab(arc(CAM_BAND, 3.5) | port(CAM_BAND, CAM_ENTRY), 15.4, 17.8)
    body += cylinder(C, 2 * HUB, 10.2, 15.8)
    body += pin(CAM_BAND.fixed, 15.8, CAM_DECK, -1, shoulder=True)
    body -= cylinder(C, 6.3, 16.0, 18)
    return body - cylinder(C, BORE, 10, 18)


def cam(*, badge=None):
    plan = formed.cam_plan()
    body = grooved._casting(plan)
    # Lower the round-head seat to miss the swept cover. Keep the external
    # groove, the upper rim and the black inlay at their original heights.
    body -= cylinder(C, 26.6, 15, 18.0)
    body -= cylinder(C, 9.85, 17, 29)
    body -= cylinder(C, 13.6, 24.0, 29)
    body += pin(CAM_BAND.moving(0), 18.3, CAM_DECK, -1)
    # A broad keeper closes the entire band. The off-axis key transmits
    # handle torque separately from the rubber seats.
    body += cylinder(H, 19.8, 11.3, 17.7)
    body += cylinder(H, 24.6, 10.2, 11.4)
    body -= cylinder(INDEX, 4.2, 9.9, 13.8)
    body -= cylinder(H, 6.3, 10, 11.8)
    body -= cylinder(H, BORE, 10, 29)
    body -= nut_trap(H, 24.4, 29)
    body -= slab(large_logo.art() if badge is None else badge, 28, 29)
    body -= slab(plan.buffer(-2.7) - plan.buffer(-3.8), 28, 29)
    heel = LineString([(7.1, 23), (8.1, 18.8), (14, 17)]).buffer(1.3)
    return body - slab(heel, 27.7, 29)


def axle():
    body = cylinder(C, 9.2, 17.6, 24.6) + cylinder(C, 12.6, 24.4, 25.8)
    body += cylinder(C, 5.8, 16.4, 17.8)
    return body - cylinder(C, BORE, 16, 26)


def cover_retainer():
    return slab(circle(12.4, *P), 33.2, 36.4, 0.85) - cylinder(P, BORE, 33, 37)


def housing():
    # Keep the logo and locating peg. The old small insert is replaced by
    # a direct 5/16 in nut trap. The new inside pocket closes the cam band.
    body = fairing.shell().body
    body += cylinder(C, 12.5, 2.8, 11.8)

    # Extend the rear face to the end of the screw, keeping the engraved
    # face and locating peg intact. The entire nut now sits in the trap.
    def deepen(points):
        z = points[:, 2]
        return np.c_[points[:, :2], z - 2.4 * np.clip((9.8 - z) / 5.5, 0, 1)]

    body = body.warp_batch(deepen)
    # Extend the flat land around the band pocket. Keep the original rear
    # face and screw length. The locator still enters the same blind hole.
    body += slab(fairing.PLAN.buffer(-1.1), 11.55, CAM_DECK)
    body -= nut_trap(C, 0, 4.2)
    body -= cylinder(C, BORE, 3.9, 13)
    body -= cylinder(C, 26.0, HOUSING_FLOOR, 13)
    return body


@lru_cache(None)
def kit():
    return [
        Part("01 Chassis", chassis(), BLACK),
        Part("02 Handle", handle(), BLACK, "handle", -60),
        Part("03 Sleeve", sleeve(), WHITE, "rotor", -76),
        Part("04 Carrier", carrier(), WHITE, "rotor", -42),
        Part("05 Cam anchor", anchor(), WHITE, "fixed", 14, True),
        Part("06 Cam", cam(), WHITE, "rotor", 34),
        Part("07 Cam axle", axle(), WHITE, "fixed", 48, True),
        Part("08 Cover", formed.cover(), ORANGE, "cover", 70),
        Part("09 Cover retainer", cover_retainer(), WHITE, "fixed", 86),
        Part("11 Rear housing", housing(), BLACK, "fixed", -25),
        crown.cap(),
    ]


SEATS = (
    ("Cam", C, 25.8, 4.2, 1),
    ("Handle", H, 2.8, 24.4, -1),
    ("Cover", P, 36.4, 14.8, 1),
)


@lru_cache(None)
def hardware():
    items = []
    for name, p, seat, bearing, side in SEATS:
        group = "rotor" if name == "Handle" else "fixed"
        # The shared hardware model's axis is Y. Keep the same square drive,
        # head and nut geometry, with the one-inch under-head length.
        head, nut = screw.fasteners(0, 0)
        head = head.solid.rotate((90, 0, 0))
        head = head.trim_by_plane((0, 0, 1), -screw.INCH)
        nut = nut.solid.rotate((90, 0, 0))
        if side < 0:
            head = head.rotate((180, 0, 0))
            nut = nut.rotate((180, 0, 0))
        items.extend(
            [
                Part(
                    name + " screw",
                    head.translate((*p, seat)),
                    m.STEEL,
                    group,
                    {"Cam": 63, "Cover": 101, "Handle": -93}[name],
                ),
                Part(
                    name + " nut",
                    nut.translate((*p, bearing)),
                    m.STEEL,
                    group,
                    {"Cam": -42, "Cover": -18, "Handle": 49}[name],
                ),
            ]
        )
    return items
