"""Front pictograms for the 2019 GRIGRI. All outlines are full-size XY in mm.

The hand, climber and short rope strokes are drawn in the 817 x 1200 Petzl
D014BA02 front photograph, registered to the two rivets. Compare the earlier
face in the Vertical Museum 5557 photo and page 1 of Petzl's technical notice.
The keychain moves these paths off the thick lip and enlarges fine details.
Apply the model's 0.43 scale once after drawing the artwork.
"""

from functools import lru_cache

import numpy as np
from shapely import LineString, Point
from shapely.affinity import affine_transform, rotate, translate
from shapely.ops import unary_union


def _curve(start, *commands):
    """Polyline with quadratic and cubic Bézier segments."""
    path = [start]
    for segment in commands:
        if len(segment) == 2:
            path.append(segment)
            continue
        start = np.array(path[-1])
        pts = np.array(segment).reshape(-1, 2)
        t = np.linspace(0, 1, 11)[1:, None]
        if len(pts) == 2:
            p = (1 - t) ** 2 * start + 2 * (1 - t) * t * pts[0] + t**2 * pts[1]
        else:
            p = (
                (1 - t) ** 3 * start
                + 3 * (1 - t) ** 2 * t * pts[0]
                + 3 * (1 - t) * t**2 * pts[1]
                + t**3 * pts[2]
            )
        path.extend(p)
    return LineString(path)


def _photo(shape):
    # Uniform scale and roll from the photograph's front plane. The
    # positive world Y direction points toward the upper cover pivot.
    a, b = 0.1476383 * 2 / 3, 0.01166794 * 2 / 3
    return affine_transform(shape, [a, b, b, -a, -18.68890, 105.70365])


def _fit(shape, x0, y0, x1, y1):
    a, b, c, d = shape.bounds
    return affine_transform(
        shape,
        [
            (x1 - x0) / (c - a),
            0,
            0,
            (y1 - y0) / (d - b),
            x0 - a * (x1 - x0) / (c - a),
            y0 - b * (y1 - y0) / (d - b),
        ],
    )


def _stroke(path, width):
    return path.buffer(width / 2, quad_segs=8, cap_style="round", join_style="round")


def _clean(shape):
    return shape.simplify(0.008, preserve_topology=True)


def _hand():
    hand = _photo(
        _curve(
            (363, 306),
            (385, 268),
            (415, 292),
            (456, 282, 481, 298),
            (460, 310),
            (491, 327),
            (494, 342, 476, 344),
            (463, 361),
            (434, 368, 421, 361, 403, 341),
            (363, 306),
        )
    )
    hand = _fit(hand, 22.9, 72.9, 33.4, 79.55)
    w = 1.34
    return _stroke(hand, w).buffer(w * 0.4).buffer(-w * 0.4)


def _climber():
    # The small relief reads as a silhouette. Enlarge the head, wrists,
    # elbows and shoes so that the keychain retains the same pose.
    figure = unary_union(
        [
            _stroke(_curve((20.2, 31.45), (23.9, 32.3), (28.2, 32.6)), 1.42),
            _stroke(_curve((24.6, 31.35), (28.8, 32.9)), 2.45),
            _stroke(_curve((25.2, 31.2), (27.3, 28.3), (25.9, 26.25)), 1.4),
            _stroke(
                _curve(
                    (28.3, 32.8),
                    (31.1, 31.45),
                    (35.8, 31.05),
                    (38.3, 30.8),
                    (39.0, 29.8),
                ),
                1.48,
            ),
            _stroke(
                _curve((28.4, 33.2), (28.3, 37.2), (31.7, 34.7), (32.4, 35.95)), 1.45
            ),
            Point(23.65, 29.35).buffer(1.59),
        ]
    )
    return figure.buffer(0.36).buffer(-0.36)


def _rope():
    tail = _curve((21.75, 73.1), (22.75, 73.2, 23.4, 73.8))
    top = _curve((35.35, 77.75), (41.2, 76.1, 46.7, 70.9, 48.9, 65))
    bottom = _curve((50.25, 47.3), (49.05, 40.1, 43.7, 36.0, 35.1, 34.45))
    return unary_union([_stroke(line, 1.34) for line in (tail, top, bottom)])


def _gri(width, spacing=3.59):
    """A rounded G, a round-bowled R with a kicked leg and a plain I."""
    g = _curve(
        (2.39, 2.43),
        (2.22, 3.02, 1.82, 3.27, 1.18, 3.27),
        (0.36, 3.27, 0, 2.60, 0, 1.65),
        (0, 0.57, 0.42, 0, 1.20, 0),
        (1.90, 0, 2.45, 0.47, 2.45, 1.30),
        (2.45, 1.43),
        (1.30, 1.43),
    )
    r = _curve(
        (0, 0), (0, 3.27), (1.35, 3.27), (2.57, 3.27, 2.53, 1.64, 1.39, 1.64), (0, 1.64)
    )
    kick = _curve((1.36, 1.64), (2.14, 1.64, 2.02, 0.80, 2.38, 0))
    i = LineString([(0, 0), (0, 3.27)])
    return unary_union(
        [
            _stroke(g, width),
            translate(_stroke(r, width) | _stroke(kick, width), spacing),
            translate(_stroke(i, width), 2 * spacing - 0.06),
        ]
    )


def bridge():
    # Two lines preserve the G bar and both R counters on a 0.4 mm nozzle.
    piece = _fit(_gri(0.89, 3.97), -6.68, -3.09, 6.68, 3.09)
    name = translate(piece, 0, 3.72) | translate(piece, 0, -3.72)
    return _clean(translate(rotate(name, 8, origin=(0, 0)), 47.45, 56.1))


@lru_cache(None)
def artwork():
    return {
        "hand": _clean(_hand()),
        "climber": _clean(_climber()),
        "rope": _clean(_rope()),
        "name": bridge(),
    }


def plate():
    art = artwork()
    return unary_union([art[k] for k in ("hand", "climber", "rope")])
