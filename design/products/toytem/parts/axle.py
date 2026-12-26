"""Shared sleeve and end cap for the #6-32 axle."""

from dataclasses import dataclass
from functools import lru_cache

import manifold3d as md
import numpy as np
from manifold3d import Manifold as M
from shapely import box

from design.components.hardware import screw as screw_spec
from design.products.toytem.interfaces import (
    FACE,
    FLANGE_R,
    HEAD_END,
    HEAD_POCKET_R,
    HEAD_RIM,
    NUT_END,
    NUT_POCKET_AF,
    NUT_RIM,
    SCREW_BORE_R,
    SEAT,
    SLEEVE_R,
)
from design.products.toytem.parts.geometry import (
    cut,
    hex_post,
    post,
)


@dataclass(frozen=True)
class AxleSpec:
    """Positive distances from the axle midpoint, in mm. Both lands stay at FACE."""

    head_seat: float
    nut_seat: float
    head_end: float
    nut_end: float
    head_radius: float
    nut_radius: float

    @property
    def span(self):
        return self.head_end + self.nut_end

    @property
    def head_depth(self):
        return self.head_end - self.head_seat

    @property
    def nut_depth(self):
        return self.nut_end - self.nut_seat


ORIGINAL = AxleSpec(SEAT, SEAT, HEAD_END, NUT_END, HEAD_RIM, NUT_RIM)


def flush_axle():
    """Use the nut's last thread and the top of the dome as the two outer planes."""
    # Seat of the head to end of the screw = shank length, excluding the dome.
    half = (screw_spec.SCREW_LENGTH - screw_spec.NUT_H) / 2
    # Offset the seats for the 0.20 mm layer grid.
    # At equal seats both floors round up and lose 0.10 mm of engagement.
    # This offset preserves the total spacing and both flush outside faces.
    shift = 0.075
    head, nut = half + shift, half - shift
    return AxleSpec(
        head_seat=head,
        nut_seat=nut,
        head_end=head + screw_spec.HEAD_HEIGHT,
        nut_end=nut + screw_spec.NUT_H,
        head_radius=HEAD_POCKET_R + 0.90,
        nut_radius=5.70,
    )


FLUSH = flush_axle()


def _rim(end, tip):
    # Preserve the broad bearing land next to each lobe. Roll and taper the
    # outer wall toward the face so only a narrow white rim outlines the metal.
    profile = [
        (0, FACE),
        (FLANGE_R, FACE),
        (FLANGE_R, FACE + 0.45),
        (FLANGE_R - 0.06, FACE + 0.75),
        (tip + 0.50, end - 1.15),
        (tip + 0.36, end - 0.53),
        (tip + 0.17, end - 0.16),
        (tip, end),
        (0, end),
    ]
    return M.revolve(md.CrossSection([np.array(profile)]), 80)


@lru_cache(None)
def sleeve(spec=ORIGINAL):
    # Keep the integral Ø7 sleeve, shoulder and seat. Flange on the bed.
    flange = _rim(spec.head_end, spec.head_radius)
    # Two crossing 0.20 mm bridges form a seat around the clear screw
    # passage. The bearing land at FACE stays fixed as the recess depth changes.
    ledges = post(HEAD_POCKET_R, spec.head_seat - 0.20, spec.head_seat + 0.05) ^ cut(
        box(-4, -SCREW_BORE_R, 4, SCREW_BORE_R),
        spec.head_seat - 0.3,
        spec.head_seat + 0.2,
    )
    square = cut(
        box(-SCREW_BORE_R, -SCREW_BORE_R, SCREW_BORE_R, SCREW_BORE_R),
        spec.head_seat - 0.40,
        spec.head_seat + 0.05,
    )
    return (
        (flange + post(SLEEVE_R, -FACE, FACE + 0.2))
        - post(SCREW_BORE_R, -23, 28)
        - post(HEAD_POCKET_R, spec.head_seat, 28)
        - ledges
        - square
    )


@lru_cache(None)
def nut_cap(spec=ORIGINAL):
    return (
        _rim(spec.nut_end, spec.nut_radius).mirror((0, 0, 1))
        - post(SCREW_BORE_R, -29, -21)
        - hex_post(NUT_POCKET_AF, -29, -spec.nut_seat)
    )


@lru_cache(None)
def fastener(length, seat, nut_seat=None):
    # Shaft and nut bore are thread envelopes. Square driver faces +Z.
    r = screw_spec.HEAD_DIAMETER / 2
    h = screw_spec.HEAD_HEIGHT
    head = M.revolve(
        md.CrossSection(
            [
                np.array(
                    [
                        (0, 0),
                        (r - 0.12, 0),
                        (r, 0.12),
                        (r, 0.5),
                        (r - 0.2, 1.2),
                        (r - 0.75, 1.95),
                        (r - 1.45, 2.42),
                        (r - 2.10, h),
                        (0, h),
                    ]
                )
            ]
        ),
        64,
    )
    head -= M.cube((2.1, 2.1, 2.1), True).translate((0, 0, 2.2))
    screw = (head + post(round(screw_spec.THREAD, 2) / 2, -length, 0.12)).translate(
        (0, 0, seat)
    )
    n = seat if nut_seat is None else nut_seat
    nut = hex_post(round(screw_spec.NUT_AF, 2), -n - screw_spec.NUT_H, -n) - post(
        1.78, -n - 3, -n + 1
    )
    return screw, nut
