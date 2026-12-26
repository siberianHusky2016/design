"""Common rocker, pins and two-color cover."""

from functools import lru_cache
from math import sqrt

import numpy as np
from manifold3d import Manifold as M
from scipy.interpolate import PchipInterpolator
from shapely import LineString, Polygon, affinity, box

from design.components.markings.toytem import icon
from design.products.toytem.interfaces import (
    BOLT_Y,
    BOLT_Z,
    BOTTOM,
    COVER_SEAT,
    COVER_SKIN,
    FACE_DEPTH,
    HEAD_POCKET_R,
    LEAD_X,
    LEAD_Z,
    LOGO_DEPTH,
    MAX_TILT,
    NUT_POCKET_AF,
    PILOT_DEPTH,
    PIN_R,
    PIN_SOCKET_R,
    PIVOT_Y,
    PULL_Y,
    RADIUS,
    RAIL_X,
    RETURN_Y,
    RETURN_Z,
    RIB_PRESS,
    SCREW_BORE_R,
    SHORT_SEAT,
    SIDE,
    TOP,
    TROUGH_Y,
)
from design.products.toytem.parts.geometry import (
    _ease,
    along_y,
    cut,
    hex_post,
    loft,
    mirrored,
    post,
    smooth,
    yz,
)
from shared.cams.contours import rounded_plate, symmetric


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
def wing(front):
    outline = wing_profile()
    half = wing_blank()
    # Rebate the cover into the cheek. A pick can reach its thumb-side
    # notch from the lower edge without crossing either cable pair.
    half -= cut(badge_profile().buffer(0.21, quad_segs=12), COVER_SEAT, 10)
    half -= cut(box(-1.96, -95, 1.96, -90.40), COVER_SEAT, 10)
    for sign, _ in SIDE:
        half = rail_and_pin_relief(half, sign)
        half -= post(SCREW_BORE_R, -1, 11, BOLT_Z * sign, BOLT_Y)
        if front:
            half -= post(HEAD_POCKET_R, SHORT_SEAT, 11, BOLT_Z * sign, BOLT_Y)
        else:
            half -= hex_post(NUT_POCKET_AF, SHORT_SEAT, 11).translate(
                (BOLT_Z * sign, BOLT_Y, 0)
            )
    # The removable cover carries the logo. Leave the material between the two
    # screw counterbores intact, including under the central logo.
    bar = wire_and_pad_features(half, outline)
    return (bar if front else bar.mirror((1, 0, 0))).translate((RAIL_X, 0, 0))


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


@lru_cache(None)
def logo_inlay(depth=LOGO_DEPTH):
    """The two white arcs and dot share the front cover’s outer plane."""
    if depth not in (0.20, 0.40):
        raise ValueError("Choose one or two 0.20 mm layers for the white logo.")
    graphic = affinity.scale(icon(), 1.24, 1.24, origin=(0, 0)).buffer(
        0.135, quad_segs=8
    )
    # Keep the three white regions distinct through both face layers.
    # Enlarge only the dot, keeping at least 1 mm to either arc.
    from shapely.ops import unary_union

    graphic = unary_union([s.buffer(0.12) if s.area < 4 else s for s in graphic.geoms])
    graphic = affinity.translate(graphic, yoff=-84.72)
    assert len(graphic.geoms) == 3 and badge_profile().exterior.distance(graphic) > 1.0
    return _cover_pose(cut(graphic, 0, depth), True)


def _pilot(front, grip):
    depth = PILOT_DEPTH[front]
    flat = HEAD_POCKET_R if front else NUT_POCKET_AF / 2
    factor = 1.0 if front else 2 / sqrt(3)
    n = 64 if front else 6
    radius = (flat - 0.24) * factor
    base = post(radius, -0.15, depth - 0.38, sides=n)
    lead = M.cylinder(0.38, radius, radius - 0.34 * factor, n).translate(
        (0, 0, depth - 0.38)
    )
    shape = (base + lead).rotate((0, 0, 0 if front else 30))
    if grip:
        # Three short rounding ribs bear on the round bore or alternate
        # hex flats. The tapered end clears the well before the ribs engage.
        land = flat + RIB_PRESS - 0.64
        rib = post(0.64, -0.05, depth - 0.80) + M.cylinder(
            0.55, 0.64, 0.16, 36
        ).translate((0, 0, depth - 0.80))
        for a in (0, 120, 240):
            shape += rib.translate((land, 0, 0)).rotate((0, 0, a))
    return shape - post(2.16, -1, depth + 1)


@lru_cache(None)
def cover(front, grip=True):
    body = rounded_plate(badge_profile(), COVER_SKIN, 0.10, 0.36)
    # Pick recess on the lower edge, away from cable turns and engraving.
    body -= cut(box(-1.9, -93, 1.9, -90.0), COVER_SKIN - 0.55, COVER_SKIN + 0.35)
    boss = _pilot(front, grip)
    for side, _ in SIDE:
        body += boss.translate((side * BOLT_Z, BOLT_Y, COVER_SKIN))
    # Motion and fitting use the whole cap. The color split only affects
    # part 16 in the viewer, the project and the registered pair of STLs.
    return _cover_pose(body, front)


@lru_cache(None)
def cover_base(depth=LOGO_DEPTH):
    """Black shell and posts of part 16, in the same frame as the inlay."""
    return cover(True) - logo_inlay(depth)
