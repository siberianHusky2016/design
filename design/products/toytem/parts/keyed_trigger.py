"""Single-screw Toytem rocker. The rear body carries both complete wing tips.

The two guide pins are replaceable. Solid keys register the keeper at both
shoulders, outboard of the rail sweeps. The screw clamps the rigid center.
All coordinates inside the cheek sketches are (−Z, Y, X) before placement.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from shapely import Point, Polygon, affinity, box

from design.components.hardware import screw
from design.components.markings.toytem import icon
from design.products.toytem.interfaces import (
    BOLT_Y,
    COVER_SEAT,
    COVER_SKIN,
    FACE_DEPTH,
    HEAD_POCKET_R,
    NUT_POCKET_AF,
    PIVOT_Y,
    RAIL_X,
    SCREW_BORE_R,
    SHORT_SEAT,
    SIDE,
    TRIGGER_SCREW,
)
from shared.cams.contours import rounded_plate

from . import trigger
from .axle import fastener
from .geometry import cut, hex_post, level, loft, post, yz

LOGO_DEPTH = 0.60
LOGO_R = 6.5
LOGO_CENTER_Y = -85.2
LOGO_RECESS = 0.40  # Two exposed layers of white above the black floor.
KEEPER_HALF = 24.6
TIP_GAP = 0.23
NUT_SLOT_END = SHORT_SEAT + screw.NUT_H + 0.40
BLIND_DEPTH = TRIGGER_SCREW - SHORT_SEAT + 0.65


@dataclass(frozen=True)
class ShoulderKey:
    """Solid locating key and its slip-fit socket. The screw provides retention."""

    offset: float = 21.35
    y: float = PIVOT_Y + 0.10
    width: float = 3.40
    outer: float = 1.78  # Half-height along Y
    length: float = 4.40
    clearance: float = 0.20
    bottom_gap: float = 0.30
    root_radius: float = 0.50

    def _loft(self, side, sections, clearance=0.0):
        # Offset the same rounded rectangle for both solids. Retain the
        # corner centers through the root fillet, shallow draft and pilot.
        radius = 0.64
        x, y = self.width / 2 - radius, self.outer - radius
        core = box(-x, -y, x, y)
        rings = []
        for h, offset in sections:
            contour = core.buffer(radius + offset + clearance, quad_segs=8).exterior
            points = np.asarray(contour.coords)[:-1]
            if not contour.is_ccw:
                points = points[::-1]
            xy = points + [side * self.offset, self.y]
            rings.append(np.column_stack((xy, np.full(len(xy), h))))
        return loft(rings)

    def peg(self, side):
        r = self.root_radius
        sections = [(-0.30, r)]
        sections.extend(
            (r * (1 - np.cos(t)), r * (1 - np.sin(t)))
            for t in np.linspace(0, np.pi / 2, 11)
        )
        sections.extend([(self.length - 0.50, -0.10), (self.length, -0.55)])
        return self._loft(side, sections)

    def pocket(self, side):
        # The flared entrance clears both the root and the first-layer lip.
        sections = [
            (-0.30, self.root_radius + 0.11),
            (0, self.root_radius + 0.11),
            (self.root_radius + 0.18, 0),
            (self.length - 0.50, -0.10),
            (self.length + self.bottom_gap, -0.10),
        ]
        return self._loft(side, sections, self.clearance)


SHOULDER = ShoulderKey()


@dataclass(frozen=True)
class ScrewPlug:
    """Flush disk and two radial hooks. Dimensions start at the head recess."""

    radius: float = 5.0
    face_gap: float = 0.20
    width: float = 2.20
    length: float = 4.20
    leaf: float = 0.82
    clearance: float = 0.16
    catch: float = 0.13

    @property
    def inner(self):
        return HEAD_POCKET_R + self.clearance

    @property
    def outer(self):
        return self.inner + self.leaf

    @property
    def throat(self):
        return self.outer + self.clearance

    def _sweep(self, side, profile, allowance=0.0):
        w = self.width / 2 + allowance
        return cut(Polygon(profile), -w, w).transform(
            [[side, 0, 0, 0], [0, 0, 1, BOLT_Y], [0, 1, 0, 0]]
        )

    def peg(self, side, grip=True):
        # Embed the roots one layer into the face. The far chamfer pilots
        # the plug, the shallow return ramp lets the detents release.
        r, h, l = self.outer, self.inner, self.length
        tip = self.throat + self.catch if grip else r
        return self._sweep(
            side,
            [
                (h, -0.24),
                (r, -0.24),
                (r, l - 1.20),
                (tip, l - 0.80),
                (tip, l - 0.60),
                (r - 0.19, l),
                (h + 0.10, l),
                (h, l - 0.18),
            ],
        )

    def pocket(self, side):
        # Open directly into the counterbore. No thin divider beside the head.
        r, l = self.throat, self.length
        cavity = r + self.catch + self.clearance
        return self._sweep(
            side,
            [
                (0, -0.3),
                (r, -0.3),
                (r, l - 1.20),
                (cavity, l - 0.84),
                (cavity, l + 0.30),
                (0, l + 0.30),
            ],
            self.clearance,
        )

    def recess(self):
        seat = post(
            self.radius + self.face_gap, COVER_SEAT, FACE_DEPTH + 1, 0, BOLT_Y, sides=80
        )
        # Thin pick access under the disk at the thumb edge, clear of the head.
        seat += cut(
            box(-1.1, -99, 1.1, BOLT_Y - self.radius + 0.65),
            COVER_SEAT - 0.60,
            FACE_DEPTH + 1,
        )
        for side, _ in SIDE:
            seat += self.pocket(side).mirror((0, 0, 1)).translate((0, 0, COVER_SEAT))
        return seat


CAP = ScrewPlug()


def _nut_cutout(*, logo_up=False):
    # The nut slides from the thumb side toward the axle until its two
    # leading facets meet the closed V. A solid cheek retains it on −X.
    slot = box(-NUT_POCKET_AF / 2, -99, NUT_POCKET_AF / 2, BOLT_Y)
    pocket = hex_post(NUT_POCKET_AF, SHORT_SEAT, NUT_SLOT_END)
    tool = pocket.translate((0, BOLT_Y, 0)) + cut(slot, SHORT_SEAT, NUT_SLOT_END)
    # Close the access channel in short bridges before forming the bore.
    # When the logo prints up, the roof is on the far side of the nut.
    r = SCREW_BORE_R
    for half, height in [(NUT_POCKET_AF / 2, 0.2), (r, 0.4)]:
        region = box(-half, BOLT_Y - r, half, BOLT_Y + r)
        if logo_up:
            tool += cut(region, NUT_SLOT_END - 0.1, NUT_SLOT_END + height)
        else:
            tool += cut(region, SHORT_SEAT - height, SHORT_SEAT + 0.1)
    return tool + post(r, -1, BLIND_DEPTH, 0, BOLT_Y)


@lru_cache(None)
def _front_blank():
    blank = trigger.wing_blank()
    for side, _ in SIDE:
        blank = trigger.rail_and_pin_relief(blank, side)
    return trigger.wire_and_pad_features(blank, trigger.wing_profile())


def _span(half):
    return yz(cut(box(-half, -100, half, -70), -1, FACE_DEPTH + 1))


def _keyed_blank(cutout):
    """Keep the entire tips, key shoulders and wire paths on body 03."""
    back = trigger.wing_blank(bed_face=True) - cutout
    for side, _ in SIDE:
        back = trigger.rail_and_pin_relief(back, side)
    bar = trigger.wire_and_pad_features(back, trigger.wing_profile()).mirror((1, 0, 0))
    bar += _front_blank() - _span(KEEPER_HALF + TIP_GAP)
    for side, _ in SIDE:
        bar += yz(SHOULDER.peg(side))
    return bar


@lru_cache(None)
def wing(front):
    """Keeper 02 or logo body 03. Both tips are integral with 03."""
    if front:
        mask = CAP.recess()
        mask += post(SCREW_BORE_R, -1, FACE_DEPTH + 1, 0, BOLT_Y)
        mask += post(HEAD_POCKET_R, SHORT_SEAT, FACE_DEPTH + 1, 0, BOLT_Y)
        for side, _ in SIDE:
            mask += SHOULDER.pocket(side)
        bar = (_front_blank() ^ _span(KEEPER_HALF)) - yz(mask)
    else:
        bar = _keyed_blank(_nut_cutout())
        # Cut only the black field. The white mark starts on the print bed
        # with the outer rim and continues one layer into the recess floor.
        field = post(
            LOGO_R,
            -FACE_DEPTH - 1,
            -FACE_DEPTH + LOGO_RECESS,
            0,
            LOGO_CENTER_Y,
            sides=160,
        )
        bar -= yz(field)
        bar += rear_inlay().translate((-RAIL_X, 0, 0))
    return bar.translate((RAIL_X, 0, 0))


def printable(front):
    """Lay 02 on its seam and 03 on the closed rear face."""
    return level(wing(front).rotate((0, -90, 0)))


@lru_cache(None)
def hardware():
    """Return the centered screw and nut in the released trigger pose."""
    return tuple(
        yz(part).translate((RAIL_X, BOLT_Y, 0))
        for part in fastener(TRIGGER_SCREW, SHORT_SEAT)
    )


@lru_cache(None)
def cover(front=True, grip=True, *, foot=0.08):
    if not front:
        raise ValueError("The blind back has no cover.")
    profile = Point(0, BOLT_Y).buffer(CAP.radius, quad_segs=20)
    cap = rounded_plate(profile, COVER_SKIN, 0.1, foot)
    for side, _ in SIDE:
        cap += CAP.peg(side, grip).translate((0, 0, COVER_SKIN))
    return trigger._cover_pose(cap, True)


def cover_print(solid, front=True):
    if not front:
        raise ValueError("The screw plug fits the front only.")
    return trigger.cover_print(solid, front)


@lru_cache(None)
def logo_inlay(depth=LOGO_DEPTH):
    """Broaden both arcs and the dot. Keep a continuous black backing."""
    if not 0 < depth <= COVER_SKIN - 0.4:
        raise ValueError("Leave at least 0.4 mm backing behind the logo.")
    mark = affinity.scale(icon(), 1.75, 1.34, origin=(0, 0)).buffer(0.37, quad_segs=8)
    mark = affinity.translate(mark, yoff=-84.72)
    return trigger._cover_pose(cut(mark, 0, depth), True)


@lru_cache(None)
def rear_inlay(depth=LOGO_DEPTH):
    """Turn the mark to face the opposite observer without reversing the artwork."""
    mark = logo_inlay(depth).translate((-RAIL_X, 0, 0))
    return mark.rotate((0, 180, 0)).translate((RAIL_X, 0, 0))
