"""Toytem Red V3.10. All distances in mm. +Y up, +Z along the axle, +X toward the mark.

The printable solids are independent of the commercial reference. No prints,
hardware or decorative eyes in this model are suitable for supporting weight.
"""

from functools import lru_cache
from math import sqrt

import manifold3d as md
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import brentq
from shapely import LineString, Point, Polygon, affinity, box

from cams.Toytem.src.toytem import icon
from shared.cams.contours import legend, rounded_plate, symmetric

M = md.Manifold
BLACK, WHITE, STEEL = "#27282c", "#e0e1df", "#979da3"
STROKE = 18.0
TOP, BOTTOM = -77.15, -92.48
GUIDE, EXIT = -32.0, -37.4
EYE_Y = -162.6
PULL_Y = -82.35
RETURN_Y = -84.10
TROUGH_Y = -91.05
TURN_Y = -91.55
PULL_X = 3.45
BED = -6.4
RAIL_X = 0.0
RAIL_BED = 4.2
SLOT_Z = RADIUS = 12.50
SLOT_HALF = 2.33
TRACK_R = 3.65
MAX_TILT = 11.5
PIVOT_Y = -89.35
BOLT_Z = 4.95
LEAD_X = 6.5
PIN_R = 1.8
BASE = 4.2
THICK = 6.6
RING = 4.2
FACE = 22.0
SEAT = 23.6
SHORT_SEAT = 3.1
BOLT_Y = -86.2
ANCHOR_LANES = (12.9, 23.4)
LANES = (12.9, 22.55)
PULL = np.array([-16.2, 2.65])
PITCH = 4.0
LEAD_Z, RETURN_Z = 11.85, 15.6
SIDE = ((1, "Front"), (-1, "Rear"))
ROWS = ((-1, "inner"), (1, "outer"))


def post(radius, lo, hi, x=0, y=0, sides=64):
    return M.cylinder(hi - lo, radius, radius, sides).translate((x, y, lo))


def along_y(radius, bottom, top, x, z, end=None):
    return (
        M.cylinder(top - bottom, radius, radius if end is None else end, 40)
        .rotate((-90, 0, 0))
        .translate((x, bottom, z))
    )


def cut(shape, lo, hi):
    contours = []
    for polygon in getattr(shape, "geoms", [shape]):
        for i, ring in enumerate([polygon.exterior, *polygon.interiors]):
            forward = ring.is_ccw == (i == 0)
            contours.append(np.asarray(ring.coords)[:-1][:: 1 if forward else -1])
    return md.CrossSection(contours).extrude(hi - lo).translate((0, 0, lo))


def yz(solid):
    # Sketch XY -> assembly -Z,Y. Local print Z -> assembly X.
    return solid.rotate((0, 90, 0))


def smooth(points, n=120):
    points = np.asarray(points)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return CubicSpline(d, points, bc_type="natural")(np.linspace(0, d[-1], n))


@lru_cache(None)
def lobe_profile():
    # A smooth toy cam with broad ribs along the photographed nose. No sharp teeth.
    arc = smooth(
        [
            (-26.10, -10.3),
            (-25.68, -6.2),
            (-24.30, -1.45),
            (-21.8, 3.4),
            (-18.0, 7.65),
            (-13.1, 11.52),
            (-7.45, 13.78),
            (-2.5, 14.15),
            (1.7, 13.28),
        ],
        105,
    )
    v = np.gradient(arc, axis=0)[:, ::-1] * (1, -1)
    v /= np.linalg.norm(v, axis=1)[:, None]
    arc[2::4] += 0.32 * v[2::4]
    tail = smooth(
        [
            (1.7, 13.28),
            (7.0, 11.85),
            (12.3, 10.15),
            (14.3, 8.8),
            (16.7, 3.5),
            (17, -3.6),
            (15.2, -8.0),
            (10, -11.15),
            (4.5, -12.15),
            (-2.0, -10.55),
            (-10, -10.60),
            (-22.0, -11.62),
            (-25.3, -11.4),
            (-26.10, -10.3),
        ]
    )
    return Polygon(np.vstack((arc, tail[1:-1])))


@lru_cache(None)
def lobe(hand):
    from .spring import lobe_driver

    # Outboard face at +THICK. The cable turns in a recessed U.
    # Print the inboard face up. The lobe can be pre-threaded on the bench.
    shape = lobe_profile()
    blank = cut(shape, 0, THICK)
    window = LineString([(-16.6, -4), (-13.5, -4)]).buffer(3.05)
    for aperture in (
        window,
        Point(-7.7, 6.65).buffer(3.22),
        Point(9.7, 4.1).buffer(2.54),
    ):
        blank -= cut(aperture, -1, THICK + 1)
        for plane, sign in ((0, 1), (THICK, -1)):
            # Fine chamfer around both faces of each lightening window.
            for i in range(3):
                z = plane + sign * i * 0.1
                blank -= cut(
                    aperture.buffer(0.30 - 0.10 * i),
                    min(plane, z) - 0.1,
                    max(plane, z) + 0.1,
                )
    blank -= post(3.76, -1, THICK + 1)
    ends = [PULL + (s * PITCH / 2, 0) for s in (-1, 1)]
    for x, y in ends:
        blank -= post(0.92, -1, THICK + 1, x, y, 36)
    blank -= cut(LineString(ends).buffer(1.48), -1, 2.55)
    blank = mirrored(blank, x=hand)
    if hand == -1:
        return blank - lobe_driver(True)
    return blank + lobe_driver(False)


def mirrored(solid, x=1, z=1):
    return solid.scale((x, 1, z))


def _body(profile, depth, top, foot):
    # Common bed plane. The moving trigger straddles the slim slotted rails.
    return yz(rounded_plate(profile, depth, top, foot).translate((0, 0, BED)))


def _capsule(points, radius, depth, fillet):
    shape = LineString(points).buffer(radius, quad_segs=16)
    return _body(shape, depth, fillet, fillet)


def _ease(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


@lru_cache(None)
def guide_body():
    """Rounded cable fairlead. Sections run along the axle.

    The thin center blends into two fuller shoulders at the inner leads.
    Beyond them only the bed-side cable needs a boss. Roll both ends off
    around those bores, keeping one continuous flat print face.
    """
    stations = np.linspace(0, LANES[1], 70).tolist()
    tip = np.linspace(0, np.pi / 2, 25)[1:-1]
    stations.extend(LANES[1] + 2.95 * np.sin(tip))
    y0 = (GUIDE + EXIT) / 2

    def section(z):
        a = abs(z)
        rise = _ease((a - 2) / 9)
        fall = _ease((a - 14.2) / (LANES[1] - 14.2))
        xmax = 0.9 + 5.5 * rise - 6.9 * fall
        width = (xmax - BED) / 2
        half = (GUIDE - EXIT) / 2 - 0.82 * (1 - rise)
        middle = (xmax + BED) / 2
        r = 1.25
        if a > LANES[1]:
            scale = np.sqrt(max(0, 1 - ((a - LANES[1]) / 2.95) ** 2))
            width *= scale
            half *= scale
            r *= scale
        pts = []
        for i, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
            for q in np.linspace(i * np.pi / 2, (i + 1) * np.pi / 2, 10):
                pts.append(
                    (
                        middle + sx * (width - r) + r * np.cos(q),
                        y0 + sy * (half - r) + r * np.sin(q),
                        z,
                    )
                )
        return pts

    rings = np.asarray([section(z) for z in [-v for v in stations[:0:-1]] + stations])
    n, k, _ = rings.shape
    i = np.arange(n * k).reshape(n, k)[:-1]
    j = np.roll(i, -1, axis=1)
    start = np.arange(1, k - 1)
    end = np.c_[0 * start, start, start + 1]
    faces = np.vstack(
        [
            np.stack([i, j, i + k], axis=2).reshape(-1, 3),
            np.stack([i + k, j, j + k], axis=2).reshape(-1, 3),
            end[:, ::-1],
            end + (n - 1) * k,
        ]
    )
    return M(md.Mesh(rings.reshape(-1, 3).astype("f4"), faces.astype("u4")))


@lru_cache(None)
def cable_guide():
    body = guide_body()
    for side, _ in SIDE:
        for j, (hand, _) in enumerate(ROWS):
            z = side * LANES[j]
            x = -hand * PULL_X
            body -= along_y(1.14, EXIT - 1, GUIDE + 1, x, z)
            body -= along_y(1.14, GUIDE - 1.1, GUIDE + 0.01, x, z, 1.70)
            body -= along_y(1.54, EXIT - 0.01, EXIT + 0.9, x, z, 1.14)
    return body


@lru_cache(None)
def lower_eye():
    """A symmetrical loop with a straight ribbon path parallel to the axle."""
    outside = LineString([(0, -151.8), (0, -168.6)]).buffer(6.4, quad_segs=24)
    opening = LineString([(0, -159.2), (0, -167.8)]).buffer(3.4, quad_segs=18)
    loop = rounded_plate(outside - opening, 4.6, 1.30, 1.30).translate((0, 0, -2.3))
    loop = loop.transform(
        [[1, 0, 0, 0], [0, 1, 0, 0], [0, -0.17, 1, 20.6 - 0.17 * 151.5]]
    )
    collar = _capsule([(20.55, -150.7), (20.85, -152.0)], 3.14, 12.8, 1.35)
    return loop + mirrored(collar, z=-1)


def fork_center(y):
    """Center of each lower leg, measured out from the middle of the grip."""
    return np.interp(
        -np.asarray(y),
        [109.6, 111.8, 115.4, 131.3, 151.5],
        [SLOT_Z, 12.65, 13.02, 15.55, 20.6],
    )


def rail_path():
    return smooth(
        [(12.3, -36.8), (11.45, -49), (11.72, -63), (SLOT_Z, -78), (SLOT_Z, -83.5)], 55
    )


@lru_cache(None)
def fork():
    """Two equal legs and a slim cross-tie under each traveling pin."""
    # Align the opening with the bottom of a fully pulled wing. The slotted
    # guides stay parallel through the complete 18 mm stroke.
    outer = smooth(
        [
            (2.20, -113.8),
            (2.25, -114.6),
            (2.91, -116.35),
            (3.50, -117.9),
            (4.1, -121.4),
            (5.65, -140.7),
            (6.12, -144.3),
            (6.40, -147.0),
        ],
        65,
    )
    shell = symmetric(
        [(0, -109.60), (2.2, -109.60), *outer, (6.4, -151.40), (0, -151.40)]
    )

    # Broad shoulders either side of each short bridge. Radius at each
    # corner keeps the perimeter connected across the change of section.
    # Flat roofs let the slicer bridge between the shoulders and the tie.
    # With an inclined inside face, each layer overhangs the preceding one.
    def aperture(y0, y1, radius):
        return box(-radius, y1, radius, y0).buffer(-0.82).buffer(0.82, quad_segs=10)

    windows = aperture(-116.3, -130.1, 1.25) | aperture(-132.5, -148.0, 2.45)
    blank = rounded_plate(shell - windows, 4.4, 0.76, 0.76).translate((0, 0, -2.2))
    # Each window runs between two straight shoulders, so every bridge
    # has a landing. Turn the leg at the solid neck and at the cross-tie.
    upper, lower = blank.split_by_plane((0, 1, 0), -131.3)
    root, top = upper.split_by_plane((0, 1, 0), -115.4)
    tip, blend = root.split_by_plane((0, 1, 0), -111.8)

    def bend(points):
        points[:, 2] += fork_center(points[:, 1])
        return points

    return M.batch_boolean(
        [piece.warp_batch(bend) for piece in (tip, blend, top, lower)], md.OpType.Add
    )


def loft(rings):
    """Join equal, counterclockwise XY sections in ascending Z."""
    rings = np.asarray(rings, dtype="f4")
    n, k, _ = rings.shape
    a = np.arange(n * k).reshape(n, k)[:-1]
    b = np.roll(a, -1, axis=1)
    caps = [
        md.triangulate([rings[i, :, :2].astype(float)], allow_convex=False)
        for i in (0, -1)
    ]
    faces = np.vstack(
        [
            np.stack([a, b, a + k], axis=-1).reshape(-1, 3),
            np.stack([b, b + k, a + k], axis=-1).reshape(-1, 3),
            caps[0][:, ::-1],
            caps[1] + (n - 1) * k,
        ]
    )
    solid = M(md.Mesh(rings.reshape(-1, 3), faces.astype("u4")))
    assert solid.status() == md.Error.NoError and solid.volume() > 0
    return solid


LETTER_LAND = 1.48
thumb_y = CubicSpline(
    [-21.5, -14, -7, 0, 7, 14, 21.5],
    [-151.65, -148.92, -145.67, -144.45, -145.67, -148.92, -151.65],
    bc_type="natural",
)


@lru_cache(None)
def thumb_bridge():
    """Round shoulders grow into a smooth, shallow underside thumb rest."""
    # Densely sample the circumference so the pad blends into each side
    # continuously. Widen only the lower half, where the thumb bears.
    side = np.array(
        [
            (0, 2.23),
            (1.15, 1.91),
            (1.94, 1.03),
            (2.36, 0.12),
            (3.14, -0.29),
            (4.08, -0.55),
            (4.52, -1.02),
            (4.44, -1.68),
            (3.92, -2.10),
            (2.5, -2.29),
            (0, -2.35),
        ]
    )
    shape = np.vstack((side, side[-2:0:-1] * [-1, 1], side[:1]))
    t = np.linspace(0, 1, 80, endpoint=False)
    rest = CubicSpline(np.linspace(0, 1, len(shape)), shape, bc_type="periodic")(t)
    tube = np.column_stack([np.sin(2 * np.pi * t), np.cos(2 * np.pi * t)]) * 2.23
    rings = []
    for z in np.linspace(-21.5, 21.5, 115):
        blend = _ease((17.5 - abs(z)) / 12.0)
        xy = tube + (rest - tube) * blend
        rings.append(
            np.column_stack([xy[::-1, 0], xy[::-1, 1] + thumb_y(z), np.full(len(t), z)])
        )
    body = loft(rings)
    # Set the name into the crown facing the trigger. Leave the thumb
    # contact surface uninterrupted and let the viewer pick out the floor.
    word = legend("TOYTEM", 3.03, 1.66, 1.80, 0.56, False)

    def engrave(points):
        u, v, h = points.T.copy()
        return np.column_stack((-(v + 111.45), thumb_y(-u) + h, -u))

    # The transform preserves the winding of the text extrusion.
    return body - cut(word, LETTER_LAND, 3.2).warp_batch(engrave)


@lru_cache(None)
def frame():
    """One supported print with the arch and ribbon eyes integral."""
    # Keep the full bearing width at the axle. The neck narrows into the guide.
    cheek = symmetric(
        [
            (0, 6.2),
            (2.4, 6.2),
            (3.6, 5.75),
            (BASE, 4.65),
            (BASE, -6.0),
            (3.65, -8.3),
            (2.6, -11.2),
            (0, -12),
        ]
    )
    head = _body(cheek, 12.8, 0.72, 0.72) - post(3.76, -8, 8)
    neck = _capsule([(0, -8), (0, -33)], 3.2, 6.4, 2.85)
    body = head + neck + cable_guide()
    body += thumb_bridge()
    for side, _ in SIDE:
        # Two rounded stems, tucked inward under the guide, leave the entire
        # center clear. Only the short bearing section has parallel flats.
        upper = rail_path()
        arm = _capsule(upper, 2.36, 4.4, 2.10).translate((RAIL_BED, 0, 0))
        rail = LineString([(SLOT_Z, -84.75), (SLOT_Z, -108.05)]).buffer(
            TRACK_R, quad_segs=24
        )
        arm += _body(rail, 4.4, 1.03, 1.03).translate((RAIL_BED, 0, 0))
        top = PIVOT_Y + PIN_R
        base = PIVOT_Y - STROKE - PIN_R
        fillet = 1.52
        slot = box(
            SLOT_Z - SLOT_HALF + fillet,
            base + fillet,
            SLOT_Z + SLOT_HALF - fillet,
            top - fillet,
        ).buffer(fillet, quad_segs=16)
        arm -= yz(cut(slot, BED - 1, 7))
        # The YZ sketch used positive print X, equivalent to negative Z.
        # Join one full leg on +Z before reflecting it for the other side.
        arm = mirrored(arm, z=-1) + fork() + lower_eye()
        body += mirrored(arm, z=side)
    return body


# A print-space color boundary, not a joint. The same unsplit outer
# solid drives motion, collisions and the single-color fallback STL.
TRIM_LAYERS = 2
TRIM_LOW, TRIM_HIGH = -84.6, -37.8
RED = "#D92E34"


@lru_cache(None)
def stem_masks(layers=TRIM_LAYERS):
    """Put matching stripes on the grip and bed faces of both upper rails."""
    assert 1 <= layers < 11
    patch = box(-23, TRIM_LOW, 23, TRIM_HIGH)
    base = BED + RAIL_BED
    return yz(
        cut(patch, base - 0.2, base + 0.2 * layers)
        + cut(patch, base + 4.4 - 0.2 * layers, base + 4.6)
    )


@lru_cache(None)
def stem_trim(layers=TRIM_LAYERS):
    return frame() ^ stem_masks(layers)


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


FACE_DEPTH = 9.0
COVER_SEAT = 7.8


@lru_cache(None)
def wing_blank():
    """Full depth around the bores, rolled edges and oval, tapered tips."""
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
        d = depth(abs(z))
        r = min(0.48 * (hi - lo), d * 0.82, 0.38 + 1.25 * _ease((abs(z) - 15) / 6))
        theta = np.linspace(0, np.pi / 2, 10)
        # Coordinates below are depth, Y. The last step puts the seam
        # on the print bed in the same orientation as the sockets.
        arc = np.column_stack((d - r + r * np.sin(theta), lo + r - r * np.cos(theta)))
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


@lru_cache(None)
def wing(front):
    outline = wing_profile()
    half = wing_blank()
    # Rebate the cover into the cheek. A pick can reach its thumb-side
    # notch from the lower edge without crossing either cable pair.
    half -= cut(badge_profile().buffer(0.21, quad_segs=12), COVER_SEAT, 10)
    half -= cut(box(-1.96, -95, 1.96, -90.40), COVER_SEAT, 10)
    for sign, _ in SIDE:
        z = RADIUS * sign
        relief = rail_relief(RADIUS)
        if sign < 0:
            relief = affinity.scale(relief, xfact=-1, origin=(0, 0))
        half -= cut(relief, -1, 2.6)
        # Bridge the pin sockets in two successive perpendicular layers.
        half -= cut(box(z - 5.10, PIVOT_Y - 2.04, z + 5.10, PIVOT_Y + 2.04), -1, 2.8)
        half -= cut(box(z - 2.04, PIVOT_Y - 2.04, z + 2.04, PIVOT_Y + 2.04), -1, 3.0)
        half -= post(2.04, -1, 4.5, z, PIVOT_Y)
        half -= post(2.05, -1, 11, BOLT_Z * sign, BOLT_Y)
        if front:
            half -= post(3.8, SHORT_SEAT, 11, BOLT_Z * sign, BOLT_Y)
        else:
            half -= hex_post(8.36, SHORT_SEAT, 11).translate((BOLT_Z * sign, BOLT_Y, 0))
    # The removable cover carries the logo. Leave the material between the two
    # screw counterbores intact, including under the central logo.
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
    return (bar if front else bar.mirror((1, 0, 0))).translate((RAIL_X, 0, 0))


def hex_post(flats, lo, hi):
    return post(flats / sqrt(3), lo, hi, sides=6).rotate((0, 0, 30))


# The existing 02/03 recesses are the sockets. Use short, localized friction
# ribs, with a clear pilot around the remaining circumference. The screw seats,
# mating faces, cap stop faces and the two pivot-pin sockets do not change.
COVER_SKIN = 1.2
LOGO_DEPTH = 0.40  # Two white layers, flush with the bed-facing black skin.
PILOT_DEPTH = (1.40, 1.6)  # nut / screw side
RIB_PRESS = 0.07
FLANGE_R = 6.5
HEAD_RIM = 5.2
NUT_RIM = 5.9
HEAD_END = 26.8
NUT_END = 27.8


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
    flat = 3.8 if front else 8.36 / 2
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
    ledges = post(3.8, SEAT - 0.20, SEAT + 0.05) ^ cut(
        box(-4, -2.05, 4, 2.05), SEAT - 0.3, SEAT + 0.2
    )
    square = cut(box(-2.05, -2.05, 2.05, 2.05), SEAT - 0.40, SEAT + 0.05)
    return (
        (flange + post(3.5, -FACE, FACE + 0.2))
        - post(2.05, -23, 28)
        - post(3.8, SEAT, 28)
        - ledges
        - square
    )


@lru_cache(None)
def nut_cap():
    return (
        _rim(NUT_END, NUT_RIM).mirror((0, 0, 1))
        - post(2.05, -29, -21)
        - hex_post(8.36, -29, -SEAT)
    )


@lru_cache(None)
def fastener(length, seat):
    # Shaft and nut bore are thread envelopes. Square driver faces +Z.
    head = M.revolve(
        md.CrossSection(
            [
                np.array(
                    [
                        (0, 0),
                        (3.38, 0),
                        (3.5, 0.12),
                        (3.5, 0.5),
                        (3.3, 1.2),
                        (2.75, 1.95),
                        (2.05, 2.42),
                        (1.4, 2.65),
                        (0, 2.65),
                    ]
                )
            ]
        ),
        64,
    )
    head -= M.cube((2.1, 2.1, 2.1), True).translate((0, 0, 2.2))
    screw = (head + post(1.755, -length, 0.12)).translate((0, 0, seat))
    nut = hex_post(7.94, -seat - 2.9, -seat) - post(1.78, -seat - 3, -seat + 1)
    return screw, nut


def rot(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[c, -s], [s, c]])


def reach(deg):
    return np.linalg.norm(rot(deg) @ PULL - [-PULL_X, GUIDE])


def rocker_point(point, t, tilt):
    pivot = np.array([0, PIVOT_Y, 0])
    result = np.asarray(point, dtype=float) - pivot
    result[..., 1:] = result[..., 1:] @ rot(tilt).T
    return result + pivot + [0, -STROKE * t, 0]


def rocker(solid, t, tilt):
    return (
        solid.translate((0, -PIVOT_Y, 0))
        .rotate((tilt, 0, 0))
        .translate((0, PIVOT_Y - t * STROKE, 0))
    )


def differential(tilt):
    return RADIUS * np.sin(np.radians(tilt))


def pin_travel(t, tilt, side):
    return STROKE * t + side * differential(tilt)


def tilt_limit(t):
    return min(MAX_TILT, np.degrees(np.arcsin(STROKE * min(t, 1 - t) / RADIUS)))


def port(j, side, t, tilt):
    h = ROWS[j][0]
    return rocker_point((RAIL_X - h * LEAD_X, PULL_Y, side * LEAD_Z), t, tilt)


def lower(t, tilt=0, side=1, j=0):
    return np.linalg.norm(
        port(j, side, t, tilt) - [-ROWS[j][0] * PULL_X, EXIT, side * LANES[j]]
    )


def _eye_legs(a, d):
    # Distance from the two rotating lobe holes to parallel legs at the
    # crimp. d is measured along the live wire from the midpoint of the eye.
    mat = rot(a)
    u = np.array([-PULL_X, GUIDE]) - mat @ PULL
    u /= np.linalg.norm(u)
    v = np.array([-u[1], u[0]])
    h = PITCH / 2 * mat[:, 0]
    return np.linalg.norm(d * u + h - 0.64 * v) + np.linalg.norm(d * u - h)


EYE_LENGTH = _eye_legs(0, 9.0 - 1.45)


@lru_cache(maxsize=32768)
def top_distance(a):
    # Two nearly collinear legs. Newton corrections use the tangent
    # projected on the line, then the loop length is checked independently.
    mat = rot(a)
    u = np.array([-PULL_X, GUIDE]) - mat @ PULL
    u /= np.linalg.norm(u)
    c = PITCH / 2 * (u @ mat[:, 0])
    b = PITCH / 2 * (u[0] * mat[1, 0] - u[1] * mat[0, 0])
    d = 9.0 - 1.45
    for _ in range(3):
        p = np.hypot(d + c, b - 0.64)
        q = np.hypot(d - c, b)
        d -= (p + q - EYE_LENGTH) / ((d + c) / p + (d - c) / q)
    return d + 1.45


def _leg_projections(t, tilt, side, j):
    v = port(j, side, t, tilt) - [-ROWS[j][0] * PULL_X, EXIT, side * LANES[j]]
    out = np.array(
        [0.0, -side * np.sin(np.radians(tilt)), side * np.cos(np.radians(tilt))]
    )
    down = np.array([0.0, -np.cos(np.radians(tilt)), -np.sin(np.radians(tilt))])
    delta = (RETURN_Z - LEAD_Z) * out + (PULL_Y - RETURN_Y) * down
    c = v @ delta / np.linalg.norm(v)
    return c, np.sqrt(delta @ delta - c * c) - 0.64


@lru_cache(None)
def eye_length(j):
    u, v = _leg_projections(0, 0, 1, j)
    d = 12.5 - 1.45
    return d + np.hypot(d + u, v)


def bottom_distance(t, tilt, side, j):
    # Solve d + hypot(d + u, v) = fixed length of both legs above the wing.
    u, v = _leg_projections(t, tilt, side, j)
    total = eye_length(j)
    return 1.45 + (total * total - u * u - v * v) / (2 * (total + u))


def upper_span(a, j):
    # The straight free run after the crimp can move inboard. Leave both
    # strands inside the ferrule parallel to one another on the lobe side.
    return np.hypot(reach(a) - top_distance(a) - 1.45, ANCHOR_LANES[j] - LANES[j])


@lru_cache(maxsize=4096)
def angles(t, tilt, side):
    # All three segments (two eyes and the span between crimps) must
    # retain their lengths. Solve each of the four leads independently.
    values = []
    for j in range(2):
        extra = lower(t, tilt, side, j) - lower(0, 0, side, j)
        extra += 12.5 - bottom_distance(t, tilt, side, j)
        values.append(
            brentq(
                lambda a, change=extra, lane=j: (
                    upper_span(0, lane) - upper_span(a, lane) - change
                ),
                -8,
                79,
            )
        )
    return tuple(values)


def angle(t):
    return np.mean(angles(t, 0, 1))


def pair_span(t, tilt, side):
    pts = np.asarray(lobe_profile().exterior.coords)
    return sum(-np.min((pts @ rot(a).T)[:, 0]) for a in angles(t, tilt, side))


def level(solid):
    return solid.translate((0, 0, -solid.bounding_box()[2]))


@lru_cache(None)
def print_parts():
    from .spring import printable

    jobs = [
        ("Frame", frame().rotate((0, -90, 0))),
        ("Trigger face", wing(True).rotate((0, -90, 0))),
        ("Trigger back", wing(False).rotate((0, 90, 0))),
        ("Axle sleeve", sleeve().rotate((180, 0, 0))),
        ("Nut cap", nut_cap().rotate((180, 0, 0))),
    ]
    out = [
        (name, "black" if i < 3 else "white", level(solid), i == 0)
        for i, (name, solid) in enumerate(jobs)
    ]
    out.extend(
        (f"{label} spring", "white", printable(side), False) for side, label in SIDE
    )
    for side, label in SIDE:
        for hand, row in ROWS:
            blank = mirrored(lobe(hand), z=side)
            if side > 0:
                blank = blank.rotate((180, 0, 0))
            out.append((f"{label} {row} lobe", "white", level(blank), False))
    out.extend(
        (f"Spare {label.lower()} spring", "white", printable(side), False)
        for side, label in SIDE
    )
    out.extend(
        (f"{label} pivot pin", "black", level(pivot_pin()), False) for _, label in SIDE
    )
    out.extend(
        (name, "black", cover_print(cover(front), front), False)
        for front, name in [(True, "Trigger logo cover"), (False, "Trigger nut cover")]
    )
    return out


def rigid(t, gaps=(0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1), tilt=0):
    from .spring import PRELOAD, spring

    # Eight running gaps share 0.8 mm. The complete sleeve can float across
    # the frame when gravity collects all play at a single interface.
    assert len(gaps) == 8 and min(gaps) >= 0 and np.isclose(sum(gaps), 0.8)
    shift = (0, 0, sum(gaps[:4]) - 0.4)
    assert 0 <= t <= 1 and abs(tilt) <= tilt_limit(t) + 1e-6
    parts = [
        ("Frame", BLACK, frame(), (0, 0, 0)),
        ("Trigger face", BLACK, rocker(wing(True), t, tilt), (27, 0, 0)),
        ("Trigger back", BLACK, rocker(wing(False), t, tilt), (-27, 0, 0)),
        ("Axle sleeve", WHITE, sleeve().translate(shift), (0, 0, 88)),
        ("Nut cap", WHITE, nut_cap().translate(shift), (0, 0, -53)),
    ]
    for idx, (side, label) in enumerate(SIDE):
        a, b, c, _ = gaps[4 * idx : 4 * idx + 4]
        v = BASE + a + THICK + b
        pair = angles(t, tilt, side)
        spiral = spring(PRELOAD + sum(pair)).rotate((0, 0, pair[1]))
        parts.append(
            (
                "Spring · " + label,
                WHITE,
                mirrored(spiral, z=side).translate((0, 0, side * v)),
                (0, 0, 25 * side),
            )
        )
        for j, (hand, row) in enumerate(ROWS):
            z = (BASE + a, v + RING + c)[j]
            shape = mirrored(lobe(hand), z=side).rotate((0, 0, hand * pair[j]))
            parts.append(
                (
                    f"{label} {row} lobe",
                    WHITE,
                    shape.translate((0, 0, side * z)),
                    (0, 0, (12 + 26 * j) * side),
                )
            )
    bolt, nut = fastener(50.8, SEAT)
    parts += [
        ("Axle screw", STEEL, bolt.translate(shift), (0, 0, 145)),
        ("Axle nut", STEEL, nut.translate(shift), (0, 0, -65)),
    ]
    for side, label in SIDE:
        bolt, nut = fastener(9.525, SHORT_SEAT)
        for name, solid, s in (("screw", bolt, 1), ("nut", nut, -1)):
            parts.append(
                (
                    f"{label} trigger {name}",
                    STEEL,
                    rocker(
                        yz(solid).translate((RAIL_X, BOLT_Y, side * BOLT_Z)), t, tilt
                    ),
                    (s * 46, 0, 0),
                )
            )
        pin = yz(pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS))
        parts.append(
            (label + " pivot pin", BLACK, rocker(pin, t, tilt), (16 * side, 0, 0))
        )
    for front, name in [(True, "Trigger logo cover"), (False, "Trigger nut cover")]:
        parts.append(
            (name, BLACK, rocker(cover(front), t, tilt), (58 if front else -58, 0, 0))
        )
    return parts


def assembly(t=0, tilt=0):
    from .lines import parts

    return rigid(t, tilt=tilt) + list(parts(t, tilt))
