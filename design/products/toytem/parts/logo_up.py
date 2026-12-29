"""Trial keeper with a top-surface emblem. The screw enters the keyed body."""

from functools import lru_cache

from shapely import box

from ..interfaces import (
    BOLT_Y,
    COVER_SEAT,
    FACE_DEPTH,
    HEAD_POCKET_R,
    RAIL_X,
    SCREW_BORE_R,
    SHORT_SEAT,
    SIDE,
)
from . import keyed_trigger as stock
from .geometry import cut, level, post, yz

# Preserve the same hardware, key fit and artwork in the trial.
LOGO_R, LOGO_DEPTH = stock.LOGO_R, stock.LOGO_DEPTH
LOGO_RECESS, LOGO_CENTER_Y = stock.LOGO_RECESS, stock.LOGO_CENTER_Y
SHOULDER, CAP = stock.SHOULDER, stock.CAP
BLIND_DEPTH = stock.BLIND_DEPTH
logo_inlay = stock.logo_inlay


def reverse(part):
    """Turn the center hardware to the other side of the seam."""
    return part.rotate((0, 180, 0)).translate((2 * RAIL_X, 0, 0))


def cover():
    return reverse(stock.cover())


def _screw_cutout():
    mask = CAP.recess()
    mask += post(SCREW_BORE_R, -1, FACE_DEPTH + 1, 0, BOLT_Y)
    mask += post(HEAD_POCKET_R, SHORT_SEAT, FACE_DEPTH + 1, 0, BOLT_Y)
    # Both counterbores now open toward the bed. Close each in two crossing
    # bridge layers before starting a free circular perimeter over the hole.
    for seat, outer, bore in (
        (COVER_SEAT, CAP.radius + CAP.face_gap, HEAD_POCKET_R),
        (SHORT_SEAT, HEAD_POCKET_R, SCREW_BORE_R),
    ):
        for depth, half in ((0.20, outer), (0.40, bore)):
            window = box(-half, BOLT_Y - bore, half, BOLT_Y + bore)
            mask += cut(window, seat - depth, seat + 0.1) ^ post(
                outer, seat - depth, seat + 0.1, 0, BOLT_Y, sides=80
            )
    return mask


@lru_cache(None)
def wing(front):
    """02 is still the keeper, 03 still carries both keys and the entire tips."""
    if front:
        mask = stock._nut_cutout(logo_up=True)
        for side, _ in SIDE:
            mask += SHOULDER.pocket(side)
        mask += post(
            LOGO_R,
            FACE_DEPTH - LOGO_RECESS,
            FACE_DEPTH + 1,
            0,
            LOGO_CENTER_Y,
            sides=160,
        )
        blank = stock._front_blank() ^ stock._span(stock.KEEPER_HALF)
        return (blank - yz(mask)).translate((RAIL_X, 0, 0)) + logo_inlay()
    return stock._keyed_blank(_screw_cutout()).translate((RAIL_X, 0, 0))


def printable(front):
    return level(wing(front).rotate((0, -90, 0)))
