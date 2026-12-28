"""Double-curved grip and saddle for the direct-lead B4. Distances in mm.

Assembled axes: +Y towards the head, Z parallel to the axles. The .3 and
TOY faces look towards +X. The handle prints with its flat rear land down.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from shapely.geometry import LineString, Polygon

from design.core.geometry import circle, post, prism
from shared.cams.contours import legend

from .. import model as m

STOP = 101.0
CROSS = 110.0
PIN_HEAD = 7.06
BACK = -5.75
RAIL_CLEAR = 0.21


def _ease(t):
    u = np.clip(t, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def _loft(rows):
    """Join CCW contour rings. Each end section is convex."""
    nrow, nvert = rows.shape[:2]
    a = np.arange((nrow - 1) * nvert).reshape(-1, nvert)
    b = np.roll(a, -1, axis=1)
    walls = np.stack((a, b, b + nvert, a, b + nvert, a + nvert), axis=-1).reshape(-1, 3)
    k = np.arange(1, nvert - 1)
    cap = np.column_stack([0 * k, k, k + 1])
    tri = np.vstack((walls, cap[:, ::-1], cap + (nrow - 1) * nvert))
    body = md.Manifold(md.Mesh64(rows.reshape(-1, 3).astype("f8"), tri.astype("u8")))
    assert body.status() == md.Error.NoError and body.volume() > 0
    return body


def _round_rect(width, height, rounding, samples=10):
    """Vary both spans and the roll radius continuously along a loft."""
    r = np.minimum(np.minimum(width, height) * 0.997, rounding)
    xy = []
    for quadrant in range(4):
        angle = np.linspace(0, np.pi / 2, samples) + quadrant * np.pi / 2
        a, b = ((1, 1), (-1, 1), (-1, -1), (1, -1))[quadrant]
        xy.append(
            np.stack(
                [
                    a * (width - r)[:, None] + r[:, None] * np.cos(angle),
                    b * (height - r)[:, None] + r[:, None] * np.sin(angle),
                ],
                axis=-1,
            )
        )
    return np.concatenate(xy, axis=1)


def _wing():
    # Keep the finger shelf and roll both faces in toward the tip.
    s = np.r_[
        np.linspace(0, 31.25, 105)[:-1],
        31.25 + 2.45 * np.sin(np.linspace(0, 1.528, 16)),
    ]
    z = np.r_[-s[:0:-1], s]
    u = np.abs(z)
    w = np.clip(u, 0, 31.25)
    stations = [0, 4.5, 9.0, 14.0, 20.0, 24.0, 28.5, 31.25]

    def profile(vals):
        return CubicSpline(stations, vals, bc_type="clamped")(w)

    sag = 2.45 - np.sqrt(np.maximum(0, 2.45**2 - (u - w) ** 2))
    hi = profile([-70.15, -70.46, -71.52, -72.35, -73.52, -73.70, -72.50, -71.35]) - sag
    lo = profile([-80.86, -80.59, -79.12, -78.67, -79.06, -79.28, -77.93, -76.32]) + sag
    depth = profile([9.68, 9.52, 8.44, 7.91, 7.53, 7.13, 6.14, 5.23]) - sag * 0.88
    xy = _round_rect(depth, (hi - lo) / 2, 3.2 + 0.65 * _ease((u - 8) / 16), 12)
    xy[:, :, 1] += ((hi + lo) / 2)[:, None]
    # The thickness rolls down visibly on both faces, never just the top.
    return _loft(np.dstack((xy, np.broadcast_to(z[:, None], xy.shape[:2])))).simplify(
        0.002
    )


def _seat():
    # Full stop land at station 81.  Sleeve rests on the flat 69 mm face.
    shape = [
        (0, -81),
        (8.32, -81),
        (8.69, -80.88),
        (8.99, -80.57),
        (9.13, -80.14),
        (9.18, -79.5),
        (9.18, -77.6),
        (9.12, -76),
        (9.10, -74),
        (9.16, -72.4),
        (9.22, -71.2),
        (9.42, -70.3),
        (9.64, -69.6),
        (9.70, -69.16),
        (9.70, -67.8),
        (8.65, -67.8),
        (8.65, -69),
        (0, -69),
    ]
    return md.Manifold.revolve(md.CrossSection([np.asarray(shape)]), 112).rotate(
        (-90, 0, 0)
    )


@lru_cache(None)
def trigger_blank():
    """Finish of the moving finger bar, before the rail and cable cutters."""
    part = _seat() + _wing()
    word = legend("TOY", 3.21, 1.94, 3.4, 0.80, quad_segs=12)
    label = prism(word, 1.55, 8.85).rotate((0, 90, 0)).translate((0, -75.1, 0))
    return part - label


def _boot():
    """Teardrop shoulders, rounded waist and a broad, gently cupped thumb saddle."""
    d = np.r_[
        np.linspace(0, 24.8, 85)[:-1],
        24.8 + 1.7 * np.sin(np.linspace(0, np.pi / 2, 19)),
    ]
    reach = np.clip(d, 0, 24.8)
    limit = 1.7 - np.sqrt(np.maximum(0, 1.7**2 - (d - reach) ** 2))
    keys = [0, 1, 3.7, 7.4, 9.0, 11.1, 14.0, 19.0, 23.4, 24.8]

    def blend(values):
        return PchipInterpolator(keys, values)(reach)

    half = blend([5.0, 5.15, 5.30, 6.25, 6.99, 7.96, 9.79, 12.61, 15.15, 15.37]) - limit
    front = blend([5.36, 5.60, 6.42, 7.29, 7.34, 7.21, 6.34, 5.39, 5.28, 5.18]) - limit
    back = BACK + limit
    rings = _round_rect(
        (front - back) / 2,
        half,
        blend([4.4, 4.6, 4.7, 4.6, 4.4, 4.2, 4.0, 3.6, 3.42, 3.4]) - limit,
        14,
    )
    x = rings[:, :, 0] + ((front + back) / 2)[:, None]
    z = rings[:, :, 1]
    y = np.broadcast_to(-STOP - d[:, None], z.shape)
    # Subdivide the middle of the closing face as well as the edges. This
    # keeps the underside a true shallow dish across the 20 mm thumb shelf.
    top, end = _loft(np.stack((x, y, z), axis=-1)).split_by_plane((0, 1, 0), -STOP - 17)

    def dish(points):
        points[:, 1] -= (
            0.62 * _ease((-points[:, 1] - STOP - 17) / 7) * (points[:, 2] / 10.0) ** 2
        )
        return points

    return (top + end.refine_to_length(0.65).warp_batch(dish)).simplify(0.002)


def _loop():
    """Sweep a rounded cable around the opening, with a narrow continuous bed land."""
    t = np.linspace(0, 1, 85)[:, None]

    def cubic(a, b, c, d):
        return (
            (1 - t) ** 3 * a
            + 3 * t * (1 - t) ** 2 * b
            + 3 * t**2 * (1 - t) * c
            + t**3 * d
        )

    right = np.vstack(
        (
            cubic((9.4, 20.4), (12.1, 26.5), (17.5, 36.5), (17.5, 47.8))[:-1],
            cubic((17.5, 47.8), (17.5, 58.15), (10.9, 64.7), (0, 64.7)),
        )
    )
    path = np.vstack([right, right[-2::-1] * (-1, 1)])
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    outward = np.column_stack([tang[:, 1], -tang[:, 0]])
    # Elliptical rim, first 45 degrees replaced by a flat and printable bevel.
    angles = np.linspace(-3 * np.pi / 4, 3 * np.pi / 4, 37)
    dx = np.r_[-3.1, 3.45 * np.cos(angles), -3.1]
    du = np.r_[-1.32, 2.85 * np.sin(angles), 1.32]
    pts = path[:, None, :] + outward[:, None, :] * du[None, :, None]
    x = np.broadcast_to((BACK + 3.1 + dx)[None, :], pts.shape[:2])
    return _loft(np.stack((x, -STOP - pts[:, :, 1], pts[:, :, 0]), axis=-1)).simplify(
        0.002
    )


def _mark():
    # Recess the triangular paint field and the strokes a second time.
    p = Polygon([(0, 8.4), (-9.0, -5.95), (9.0, -5.95)])
    panel = p.buffer(-1.7, join_style="mitre").buffer(1.7, quad_segs=16)
    # Match the orientation of the TOY recess on the trigger.
    seg = LineString(
        [
            (-0.7, 2.3),
            (0.9, 2.3),
            (1.65, 1.8),
            (1.65, 0.84),
            (0.85, 0.06),
            (1.65, -0.66),
            (1.65, -1.65),
            (0.88, -2.25),
            (-0.7, -2.25),
        ]
    ).buffer(0.43, quad_segs=9)
    three = seg | LineString([(0.0, 0.06), (0.95, 0.06)]).buffer(0.43, quad_segs=9)
    number = three | circle(1.20, -2.14, -2.07)
    recess = prism(panel, 3.4, 4.7).rotate((0, 90, 0)).translate((0, -STOP - 18.7, 0))
    ink = prism(number, 1.0, 4.09).rotate((0, 90, 0)).translate((0, -STOP - 20.1, 0))
    return recess + ink


@lru_cache(None)
def thumb():
    socket = m.rail(
        m.rr(5 + 2 * RAIL_CLEAR, 5.8 + 2 * RAIL_CLEAR, 2.05 + RAIL_CLEAR),
        STOP - 1,
        STOP + 17.0,
    )
    cross = post(2.8, 20, -8).rotate((0, 90, 0)).translate((0, -CROSS, 0))
    counter = (
        post(5.22, 4, PIN_HEAD - 1.15).rotate((0, 90, 0)).translate((0, -CROSS, 0))
    )
    return ((_boot() + _loop()) - socket - cross - counter - _mark()).simplify(0.001)


@lru_cache(None)
def dowel():
    return (
        (post(4.7, 1.15) + post(2.48, 12.75))
        .rotate((0, -90, 0))
        .translate((PIN_HEAD, -CROSS, 0))
    )
