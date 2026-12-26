"""One-piece frame, rail masks and integrated thumb bridge."""

from dataclasses import dataclass
from functools import lru_cache

import manifold3d as md
import numpy as np
from manifold3d import Manifold as M
from scipy.interpolate import CubicSpline
from shapely import LineString, box

from design.products.toytem.interfaces import (
    BASE,
    BEARING_R,
    BED,
    EXIT,
    GUIDE,
    LANES,
    PIN_R,
    PIVOT_Y,
    PULL_X,
    RAIL_BED,
    ROWS,
    SIDE,
    SLEEVE_R,
    SLOT_HALF,
    SLOT_Z,
    STROKE,
    TRACK_R,
    TRIM_HIGH,
    TRIM_LAYERS,
    TRIM_LOW,
)
from design.products.toytem.parts.geometry import (
    _body,
    _capsule,
    _ease,
    along_y,
    cut,
    loft,
    mirrored,
    post,
    smooth,
    yz,
)
from shared.cams.contours import legend, rounded_plate, symmetric

# Axial width and longitudinal stations of each fork, measured from the axle.
FORK_WIDTH = 4.4
FORK_START, FORK_BEND, FORK_KNEE = 109.6, 111.8, 115.4
WINDOW_LANDING = 0.35


@dataclass(frozen=True)
class FrameProfile:
    """Frame-only fit and supported rail sections, in millimeters."""

    bore_radius: float = BEARING_R
    shoulder_width: float = FORK_WIDTH
    window_start: float = 116.3
    stem_foot: float = 2.10
    track_foot: float = 1.03
    track_crown: float = 1.03

    def __post_init__(self):
        if not SLEEVE_R < self.bore_radius <= BEARING_R:
            raise ValueError("The frame bore must clear the sleeve.")
        if not FORK_WIDTH <= self.shoulder_width <= 2 * TRACK_R:
            raise ValueError("Keep the shoulder between the fork and rail widths.")
        if not FORK_KNEE + WINDOW_LANDING < self.window_start < 128:
            raise ValueError(
                "Keep the upper window between the shoulder and cross-tie."
            )


ORIGINAL = FrameProfile()
REINFORCED = FrameProfile(
    bore_radius=SLEEVE_R + 0.21,
    shoulder_width=6.5,
    window_start=119.3,
    stem_foot=1.32,
    track_foot=0.54,
    track_crown=0.72,
)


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
        [FORK_START, FORK_BEND, FORK_KNEE, 131.3, 151.5],
        [SLOT_Z, 12.65, 13.02, 15.55, 20.6],
    )


def rail_path():
    return smooth(
        [(12.3, -36.8), (11.45, -49), (11.72, -63), (SLOT_Z, -78), (SLOT_Z, -83.5)], 55
    )


@lru_cache(None)
def fork(profile=ORIGINAL):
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
        [(0, -FORK_START), (2.2, -FORK_START), *outer, (6.4, -151.40), (0, -151.40)]
    )

    # Broad shoulders either side of each short bridge. Radius at each
    # corner keeps the perimeter connected across the change of section.
    # Flat roofs let the slicer bridge between the shoulders and the tie.
    # With an inclined inside face, each layer overhangs the preceding one.
    def aperture(y0, y1, radius):
        return box(-radius, y1, radius, y0).buffer(-0.82).buffer(0.82, quad_segs=10)

    windows = aperture(-profile.window_start, -130.1, 1.25) | aperture(
        -132.5, -148.0, 2.45
    )
    blank = rounded_plate(shell - windows, FORK_WIDTH, 0.76, 0.76).translate(
        (0, 0, -FORK_WIDTH / 2)
    )
    # Each window runs between two straight shoulders, so every bridge
    # has a landing. Turn the leg at the solid neck and at the cross-tie.
    upper, lower = blank.split_by_plane((0, 1, 0), -131.3)
    root, top = upper.split_by_plane((0, 1, 0), -FORK_KNEE)
    tip, blend = root.split_by_plane((0, 1, 0), -FORK_BEND)

    pieces = [tip, blend, top, lower]
    shoulder_end = profile.window_start - WINDOW_LANDING
    taper = profile.shoulder_width / FORK_WIDTH - 1
    if taper:
        # Keep the taper out of the window roofs and their side landings.
        edge, straight = top.split_by_plane((0, 1, 0), -shoulder_end)
        pieces = [tip, blend, edge, straight, lower]

    def bend(points):
        # Broaden the fork across the slot, not through the trigger cheeks.
        # The neck starts below the pin stop. The flare ends above the first
        # window, preserving the two parallel landings for its bridge.
        if taper:
            weight = _ease((points[:, 1] + shoulder_end) / (shoulder_end - FORK_START))
            points[:, 2] *= 1 + taper * weight
        points[:, 2] += fork_center(points[:, 1])
        return points

    leg = M.batch_boolean([piece.warp_batch(bend) for piece in pieces], md.OpType.Add)
    if taper:
        # Mirror one half after the nonlinear warp so both faces have
        # identical ramps, independent of the original triangle diagonals.
        front, _ = leg.split_by_plane((1, 0, 0), 0)
        leg = front + front.mirror((1, 0, 0))
    return leg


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
def frame(profile=ORIGINAL):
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
    head = _body(cheek, 12.8, 0.72, 0.72) - post(profile.bore_radius, -8, 8)
    neck = _capsule([(0, -8), (0, -33)], 3.2, 6.4, 2.85)
    body = head + neck + cable_guide()
    body += thumb_bridge()
    for side, _ in SIDE:
        # Two rounded stems, tucked inward under the guide, leave the entire
        # center clear. Only the short bearing section has parallel flats.
        upper = rail_path()
        # A shallower bed-side round gives the first rail layer a wider
        # landing on the painted support. The top retains the original crown.
        stem = LineString(upper).buffer(2.36, quad_segs=16)
        arm = _body(stem, 4.4, 2.10, profile.stem_foot).translate((RAIL_BED, 0, 0))
        rail = LineString([(SLOT_Z, -84.75), (SLOT_Z, -108.05)]).buffer(
            TRACK_R, quad_segs=24
        )
        arm += _body(rail, 4.4, profile.track_crown, profile.track_foot).translate(
            (RAIL_BED, 0, 0)
        )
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
        arm = mirrored(arm, z=-1) + fork(profile) + lower_eye()
        body += mirrored(arm, z=side)
    return body


# A print-space color boundary, not a joint. The same unsplit outer
# solid drives motion, collisions and the single-color fallback STL.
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
def stem_trim(layers=TRIM_LAYERS, profile=ORIGINAL):
    return frame(profile) ^ stem_masks(layers)
