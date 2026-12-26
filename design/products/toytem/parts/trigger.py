"""Shared shoulder, rail, pin and cap features for the keyed trigger."""

from functools import lru_cache
from math import sqrt

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely import LineString, Polygon, affinity, box

from design.products.toytem.interfaces import (
    BOTTOM,
    COVER_SEAT,
    COVER_SKIN,
    FACE_DEPTH,
    LEAD_X,
    LEAD_Z,
    MAX_TILT,
    PIN_R,
    PIN_SOCKET_R,
    PIVOT_Y,
    PULL_Y,
    RADIUS,
    RAIL_X,
    RETURN_Y,
    RETURN_Z,
    SIDE,
    TOP,
    TROUGH_Y,
)
from design.products.toytem.parts.geometry import (
    _ease,
    along_y,
    cut,
    loft,
    mirrored,
    post,
    smooth,
    yz,
)
from shared.cams.contours import symmetric


@lru_cache(None)
def pivot_pin():
    # Pins are trapped in two blind sockets; the screws only clamp the grip.
    return post(PIN_R, -4.2, 4.2)


@lru_cache(None)
def wing_profile():
    """Continuous concave ledge and a gently upturned, rounded finger stop."""
    shoulder = smooth(
        [
            (0, TOP),
            (4.8, -78.18),
            (8.35, -80.10),
            (LEAD_Z, PULL_Y),
            (RETURN_Z, RETURN_Y),
            (18.85, -84.85),
            (22.50, -85.23),
            (25.85, -85.33),
            (27.5, -85.23),
            (29.6, -84.75),
            (31.15, -83.97),
            (32.35, -84.98),
            (30.87, -88.14),
            (28.15, -90.56),
            (24.25, -92.62),
            (20.7, -93.63),
            (17.0, -94.14),
            (13.1, -94.24),
            (9.7, -93.78),
            (6.1, -93.08),
            (3.35, -92.55),
            (0, BOTTOM),
        ],
        205,
    )
    return symmetric(shoulder).buffer(-1.22, quad_segs=16).buffer(1.22, quad_segs=16)


def rail_relief(z):
    # Follow the swept slot edges with a flared entrance and exit. This
    # keeps material between the screw bore and the narrowest point.
    spread = np.tan(np.radians(MAX_TILT))
    ys = (-99, PIVOT_Y, -73)

    def edge(y, outer):
        return z + (1 if outer else -1) * (
            (4.49 if outer else 4.05) + abs(y - PIVOT_Y) * spread
        )

    return Polygon(
        [(edge(y, False), y) for y in ys] + [(edge(y, True), y) for y in ys[::-1]]
    )


@lru_cache(None)
def wing_blank(*, flat_back=False):
    """Rounded cheeks with optional full-depth, bed-facing rear lands."""
    outline = wing_profile()
    end = outline.bounds[2] - 0.004
    depth = PchipInterpolator(
        [0, 16.95, 19, 22, 25.5, 27.8, 29, 30.2, 31.4, end],
        [FACE_DEPTH, FACE_DEPTH, 8.80, 7.9, 6.95, 6.62, 6.35, 5.92, 4.35, 0.4],
    )
    stations = np.r_[
        np.linspace(0, 30.2, 141),
        np.linspace(30.25, 31.4, 17),
        np.linspace(31.45, end, 18),
    ]
    sections = []
    for z in np.r_[-stations[:0:-1], stations]:
        lo, hi = outline.intersection(LineString([(z, -105), (z, -70)])).bounds[1::2]
        d = FACE_DEPTH if flat_back else depth(abs(z))
        r = min(0.48 * (hi - lo), d * 0.82, 0.38 + 1.25 * _ease((abs(z) - 15) / 6))
        theta = np.linspace(0, np.pi / 2, 10)
        # Coordinates below are depth, Y. The last step puts the seam
        # on the print bed in the same orientation as the sockets.
        arc = np.column_stack((d - r + r * np.sin(theta), lo + r - r * np.cos(theta)))
        if flat_back:
            # The new back prints face-down. Replace the last 45 degrees
            # of the round with its tangent so the perimeter has a landing.
            theta = np.linspace(0, np.pi / 4, 9)
            arc = np.vstack(
                [
                    np.column_stack(
                        (d - r + r * np.sin(theta), lo + r - r * np.cos(theta))
                    ),
                    [d, lo + r * (2 - sqrt(2))],
                ]
            )
        # Sink the crown through its center. The lip next to each cover stays
        # full height and the printed slope grows gradually from the seam.
        run = np.linspace(d - r, 0, 22)[1:]
        dip = 3.35 * (1 - _ease(run / 7.10)) * (1 - _ease(abs(z) / 8.55))
        pts = np.vstack(
            (
                [0, lo],
                arc,
                arc[::-1] * [1, -1] + [0, lo + hi],
                np.column_stack((run, hi - dip)),
            )
        )
        sections.append(np.column_stack((pts, np.full(len(pts), z))))
    return loft(sections).rotate((0, -90, 0))


def rail_and_pin_relief(half, sign):
    """Cut one rail sweep and its stepped socket in the local half, seam at Z=0."""
    z = RADIUS * sign
    relief = rail_relief(RADIUS)
    if sign < 0:
        relief = affinity.scale(relief, xfact=-1, origin=(0, 0))
    half -= cut(relief, -1, 2.6)
    # Bridge the pin sockets in two successive perpendicular layers.
    half -= cut(
        box(z - 5.10, PIVOT_Y - PIN_SOCKET_R, z + 5.10, PIVOT_Y + PIN_SOCKET_R),
        -1,
        2.8,
    )
    half -= cut(
        box(
            z - PIN_SOCKET_R,
            PIVOT_Y - PIN_SOCKET_R,
            z + PIN_SOCKET_R,
            PIVOT_Y + PIN_SOCKET_R,
        ),
        -1,
        3.0,
    )
    half -= post(PIN_SOCKET_R, -1, 4.5, z, PIVOT_Y)
    return half


def wire_and_pad_features(half, outline):
    """Drill both cable loops and texture the pads. Return the positive-X cheek."""
    bar = yz(half)
    for sign, _ in SIDE:
        for z, y in ((LEAD_Z, PULL_Y), (RETURN_Z, RETURN_Y)):
            bar -= along_y(0.94, -99, -75, LEAD_X, z * sign)
            # Tilt the lip of the countersink to match the shoulder surface.
            flare = along_y(0.94, -1.2, 0.15, 0, 0, 1.20)
            flare = flare.transform(
                [
                    [1, 0, 0, LEAD_X],
                    [0, 1, -sign * (0.75 if z == LEAD_Z else 0.53), y],
                    [0, 0, 1, sign * z],
                ]
            )
            bar -= flare
        # Feed the two strands through a common open pocket. The U-turn
        # stays above the underside of the grip and clears each pin socket.
        groove = LineString(
            [(LEAD_X, sign * LEAD_Z), (LEAD_X, sign * RETURN_Z)]
        ).buffer(1.16, quad_segs=12)
        bar -= cut(groove, -TROUGH_Y, 99).rotate((90, 0, 0))
        # Small tactile dimples follow the ledge. The seam is left intact.
        for z in (20.0, 22.15, 24.30, 26.45, 28.60):
            y = outline.intersection(LineString([(z, -70), (z, -100)])).bounds[3]
            for x in (1.12, 3.12, 5.12):
                bar -= (
                    post(0.64, 0, 1.4)
                    .rotate((-90, 0, 0))
                    .translate((x, y - 0.47, sign * z))
                )
    return bar


@lru_cache(None)
def badge_profile():
    # Outline follows the trigger's raised center. Leave a slim border at
    # the outer hex corners and clearance to both pairs of cable ports.
    half = smooth(
        [
            (0, -78.64),
            (2.8, -79.08),
            (5.25, -79.95),
            (7.88, -81.44),
            (9.52, -83.45),
            (9.96, -86.38),
            (9.55, -89.13),
            (7.35, -91.00),
            (5.15, -91.57),
            (2.70, -91.14),
            (0, -90.94),
        ],
        95,
    )
    return symmetric(half)


def _cover_pose(solid, front):
    # The outward face is local Z=0 on the bed. Both posts print upwards.
    side = 1 if front else -1
    return yz(mirrored(solid, z=-side)).translate(
        (RAIL_X + side * (COVER_SEAT + COVER_SKIN), 0, 0)
    )


def cover_print(solid, front):
    side = 1 if front else -1
    return solid.translate((-RAIL_X - side * (COVER_SEAT + COVER_SKIN), 0, 0)).rotate(
        (0, side * 90, 0)
    )
