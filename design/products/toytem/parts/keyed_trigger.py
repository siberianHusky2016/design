"""Single-screw Toytem rocker. The rear body carries both complete wing tips.

The two guide pins are replaceable. Snap keys register the keeper at both
shoulders, outboard of the rail sweeps. The screw clamps the rigid center.
All coordinates inside the cheek sketches are (−Z, Y, X) before placement.
"""

from dataclasses import dataclass
from functools import lru_cache

from shapely import Polygon, affinity, box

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
from .geometry import cut, hex_post, level, post, yz

LOGO_DEPTH = 0.60
KEEPER_HALF = 24.6
TIP_GAP = 0.23
NUT_SLOT_END = SHORT_SEAT + screw.NUT_H + 0.40
BLIND_DEPTH = TRIGGER_SCREW - SHORT_SEAT + 0.65


@dataclass(frozen=True)
class SplitKey:
    """Two opposed leaves and a matching pocket with a small retaining step."""

    offset: float
    y: float
    width: float
    length: float
    leaf: float
    slot: float
    catch: float
    clearance: float = 0.17

    @property
    def outer(self):
        return self.slot / 2 + self.leaf

    def _sweep(self, side, contour, allowance=0.0):
        w = self.width / 2 + allowance
        return cut(Polygon(contour), -w, w).transform(
            [
                [0, 0, 1, side * self.offset],
                [1, 0, 0, self.y],
                [0, 1, 0, 0],
            ]
        )

    def peg(self, side, grip=True):
        h, r, l = self.slot / 2, self.outer, self.length
        tip = r + self.clearance + self.catch if grip else r
        leaf = [
            (h, -0.24),
            (r, -0.24),
            (r, l - 1.20),
            (tip, l - 0.80),
            (tip, l - 0.60),
            (r - 0.19, l),
            (h + 0.10, l),
            (h, l - 0.18),
        ]
        return self._sweep(side, leaf) + self._sweep(side, [(-a, b) for a, b in leaf])

    def pocket(self, side):
        r, l = self.outer + self.clearance, self.length
        cavity = r + self.catch + 0.14
        edge = [(r, -0.3), (r, l - 1.2), (cavity, l - 0.84), (cavity, l + 0.30)]
        return self._sweep(
            side, edge + [(-a, b) for a, b in edge[::-1]], self.clearance
        )


# The spring leaves flex along Y. Both mating parts print with their
# free ends or openings vertical, without a horizontal peg over empty space.
SHOULDER = SplitKey(21.35, PIVOT_Y + 0.10, 3.4, 5.6, 1.12, 1.32, 0.16)
CAP = SplitKey(6.38, -85.20, 2.36, 4.20, 0.92, 1.18, 0.13)


def _nut_cutout():
    # The nut slides from the thumb side toward the axle until its two
    # leading facets meet the closed V. A solid cheek retains it on −X.
    slot = box(-NUT_POCKET_AF / 2, -99, NUT_POCKET_AF / 2, BOLT_Y)
    pocket = hex_post(NUT_POCKET_AF, SHORT_SEAT, NUT_SLOT_END)
    tool = pocket.translate((0, BOLT_Y, 0)) + cut(slot, SHORT_SEAT, NUT_SLOT_END)
    # Close the access channel in short bridges before forming the bore.
    r = SCREW_BORE_R
    for half, height in [(NUT_POCKET_AF / 2, 0.2), (r, 0.4)]:
        tool += cut(
            box(-half, BOLT_Y - r, half, BOLT_Y + r),
            SHORT_SEAT - height,
            SHORT_SEAT + 0.1,
        )
    return tool + post(r, -1, BLIND_DEPTH, 0, BOLT_Y)


@lru_cache(None)
def badge_profile():
    return affinity.scale(trigger.badge_profile(), 0.91, 1.0, origin=(0, 0))


@lru_cache(None)
def _front_blank():
    blank = trigger.wing_blank()
    for side, _ in SIDE:
        blank = trigger.rail_and_pin_relief(blank, side)
    return trigger.wire_and_pad_features(blank, trigger.wing_profile())


def _span(half):
    return yz(cut(box(-half, -100, half, -70), -1, FACE_DEPTH + 1))


@lru_cache(None)
def wing(front, grip=True):
    """Keeper 02 or flat-backed body 03. Both tips are integral with 03."""
    if front:
        mask = cut(badge_profile().buffer(0.20), COVER_SEAT, FACE_DEPTH + 1)
        mask += cut(box(-1.95, -99, 1.95, -90.40), COVER_SEAT, FACE_DEPTH + 1)
        mask += post(SCREW_BORE_R, -1, FACE_DEPTH + 1, 0, BOLT_Y)
        mask += post(HEAD_POCKET_R, SHORT_SEAT, FACE_DEPTH + 1, 0, BOLT_Y)
        for side, _ in SIDE:
            mask += SHOULDER.pocket(side)
            # Front cover fingers point inward toward the seam.
            mask += CAP.pocket(side).mirror((0, 0, 1)).translate((0, 0, COVER_SEAT))
        bar = (_front_blank() ^ _span(KEEPER_HALF)) - yz(mask)
    else:
        back = trigger.wing_blank(flat_back=True) - _nut_cutout()
        for side, _ in SIDE:
            back = trigger.rail_and_pin_relief(back, side)
        bar = trigger.wire_and_pad_features(back, trigger.wing_profile()).mirror(
            (1, 0, 0)
        )
        bar += _front_blank() - _span(KEEPER_HALF + TIP_GAP)
        for side, _ in SIDE:
            bar += yz(SHOULDER.peg(side, grip))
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
    cap = rounded_plate(badge_profile(), COVER_SKIN, 0.1, foot)
    cap -= cut(box(-1.9, -93, 1.9, -90), COVER_SKIN - 0.55, COVER_SKIN + 0.35)
    for side, _ in SIDE:
        cap += CAP.peg(side, grip).translate((0, 0, COVER_SKIN))
    return trigger._cover_pose(cap, True)


def cover_print(solid, front=True):
    if not front:
        raise ValueError("Only the logo cover is removable.")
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
def cover_base(depth=LOGO_DEPTH):
    """Reconstruct the original V5.0 face for the finish comparison."""
    return cover(foot=0.36) - logo_inlay(depth)


@lru_cache(None)
def rear_inlay(depth=LOGO_DEPTH):
    """Turn the mark to face the opposite observer without reversing the artwork."""
    mark = logo_inlay(depth).translate((-RAIL_X, 0, 0))
    return mark.rotate((0, 180, 0)).translate((RAIL_X, 0, 0))


@lru_cache(None)
def plain_cover():
    """Keep the V5 catch and notch. Reduce unsupported flare at layer two."""
    return cover()
