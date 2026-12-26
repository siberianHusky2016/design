"""Shared sleeve and end cap for the #6-32 axle."""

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
def sleeve():
    # Keep the integral Ø7 sleeve, shoulder and seat. Flange on the bed.
    flange = _rim(HEAD_END, HEAD_RIM)
    # Two crossing 0.20 mm bridges form a seat around the clear screw
    # passage. The broad bearing land at FACE and seat depth stay fixed.
    ledges = post(HEAD_POCKET_R, SEAT - 0.20, SEAT + 0.05) ^ cut(
        box(-4, -SCREW_BORE_R, 4, SCREW_BORE_R), SEAT - 0.3, SEAT + 0.2
    )
    square = cut(
        box(-SCREW_BORE_R, -SCREW_BORE_R, SCREW_BORE_R, SCREW_BORE_R),
        SEAT - 0.40,
        SEAT + 0.05,
    )
    return (
        (flange + post(SLEEVE_R, -FACE, FACE + 0.2))
        - post(SCREW_BORE_R, -23, 28)
        - post(HEAD_POCKET_R, SEAT, 28)
        - ledges
        - square
    )


@lru_cache(None)
def nut_cap():
    return (
        _rim(NUT_END, NUT_RIM).mirror((0, 0, 1))
        - post(SCREW_BORE_R, -29, -21)
        - hex_post(NUT_POCKET_AF, -29, -SEAT)
    )


@lru_cache(None)
def fastener(length, seat):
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
    nut = hex_post(round(screw_spec.NUT_AF, 2), -seat - screw_spec.NUT_H, -seat) - post(
        1.78, -seat - 3, -seat + 1
    )
    return screw, nut
