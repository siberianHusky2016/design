"""Front pictograms for the 2019 GRIGRI. All outlines are full-size XY in mm.

The hand, climber and short rope strokes are drawn in the 817 x 1200 Petzl
D014BA02 front photograph, registered to the two rivets. Compare the earlier
face in the Vertical Museum 5557 photo and page 1 of Petzl's technical notice.
The toy variants move these paths off the thick lip and enlarge fine details.
Apply the model's 0.43 scale once, after selecting the miniature artwork.
"""

from functools import lru_cache

import numpy as np
import shapely
from shapely import LineString, Point, Polygon, box
from shapely.affinity import affine_transform, rotate, scale, translate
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


def _hand(variant):
    # Wrist, extended thumb, four rounded knuckles and curled palm.
    hand = _photo(
        _curve(
            (365, 309),
            (360, 306, 364, 298),
            (379, 275),
            (384, 267, 391, 271),
            (410, 288),
            (414, 292, 421, 291),
            (444, 284, 453, 285, 458, 287),
            (475, 294),
            (483, 298, 478, 304, 473, 304),
            (465, 304, 458, 306, 462, 312),
            (467, 316, 471, 313, 477, 320),
            (480, 324, 487, 322, 490, 326),
            (494, 335, 490, 344, 482, 344),
            (475, 343, 472, 345, 471, 350),
            (470, 356, 465, 356, 460, 356),
            (455, 357, 456, 362, 451, 363),
            (447, 365, 444, 361, 440, 363),
            (432, 366, 430, 367, 426, 364),
            (413, 354, 407, 349, 403, 341),
            (396, 328, 388, 328, 365, 309),
        )
    )
    if variant == "reference":
        return _stroke(hand, 0.34)
    if variant == "mini":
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
        hand = _fit(hand, 20.1, 71.9, 33.0, 79.95)
    else:
        hand = _fit(hand, 22.9, 72.9, 33.4, 79.55)
    w = 1.34 if variant == "mini" else 0.62
    return _stroke(hand, w).buffer(w * 0.4).buffer(-w * 0.4)


def _climber(variant):
    # The stretched left arm points toward the lip. The far foot points
    # down-right. The outside of the bent knee is above the straight leg.
    path = _photo(
        _curve(
            (305, 783),
            (313, 782, 313, 787, 321, 782),
            (344, 774, 350, 778, 362, 778),
            (378, 770, 402, 770, 409, 758),
            (416, 747, 402, 721, 418, 721),
            (427, 721, 437, 736, 447, 743),
            (451, 737, 448, 732, 454, 729),
            (459, 727, 455, 742, 457, 750),
            (460, 759, 456, 763, 448, 758),
            (426, 740),
            (434, 765),
            (452, 780, 470, 787, 478, 786),
            (493, 783, 504, 792, 515, 783),
            (522, 780, 519, 790, 523, 796),
            (530, 806, 529, 810, 524, 809),
            (509, 798),
            (487, 801, 469, 803, 455, 799),
            (434, 791, 415, 793, 406, 798),
            (394, 808),
            (409, 821, 410, 831, 403, 833),
            (394, 838, 392, 841, 388, 847),
            (386, 854, 380, 852, 378, 848),
            (374, 842, 380, 840, 383, 839),
            (398, 827),
            (391, 819, 383, 816, 377, 808),
            (373, 802, 371, 805, 370, 810),
            (367, 821, 349, 823, 346, 813),
            (341, 805, 348, 794, 358, 794),
            (360, 792, 352, 788, 350, 788),
            (331, 787, 322, 792, 307, 796),
            (305, 783),
        )
    )
    if variant == "reference":
        return _stroke(path, 0.39)
    if variant == "full":
        path = _fit(path, 19.8, 25.05, 39.35, 37.55)
        # Merge the closely spaced outlines at the hands and shoes.
        glyph = _stroke(path, 0.62).buffer(0.24).buffer(-0.24)
        return Polygon(
            glyph.exterior, [r for r in glyph.interiors if Polygon(r).area > 1.0]
        )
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


def _rope(variant):
    if variant == "reference":
        tail = _photo(_curve((340, 344), (362, 346, 378, 342, 391, 338)))
        top = _photo(_curve((486, 313), (578, 326, 624, 394, 643, 491)))
        bottom = _photo(_curve((661, 564), (671, 695, 571, 740, 474, 763)))
        width = 0.36
    elif variant == "mini":
        # Thicken the rope across the layer steps on both ramps.
        width = 1.46
        tail = _curve((17.7, 72.2), (19.15, 72.4, 20.45, 73.05))
        top = _curve((35.1, 77.35), (42.1, 75.5, 47.3, 69.9, 48.9, 63.55))
        bottom = _curve((50.35, 52.9), (51.1, 42.8, 44.3, 36.0, 35.1, 34.45))
    else:
        width = 0.62
        tail = _curve((21.75, 73.1), (22.75, 73.2, 23.4, 73.8))
        top = _curve((34.8, 77.75), (41.2, 76.1, 46.7, 70.9, 48.9, 62.9))
        bottom = _curve((50.5, 54.1), (51.25, 43.25, 44.9, 36.45, 34.1, 34.4))
    return unary_union([_stroke(line, width) for line in (tail, top, bottom)])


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


@lru_cache(None)
def bridge(variant="full"):
    """Word on the raised thumb rest. Angles follow its face in the photograph."""
    if variant == "mini":
        # Draw condensed centerlines, then stroke them at a constant width.
        # Simply shrinking the large lettering also shrinks the R counters.
        g = _curve(
            (2.34, 4.08),
            (2.2, 4.95, 1.64, 5.12, 1.20, 5.12),
            (0.18, 5.12, 0, 4.15, 0, 2.51),
            (0, 0.69, 0.38, 0, 1.25, 0),
            (2.38, 0, 2.44, 1.03, 2.44, 2.22),
            (1.56, 2.22),
        )
        r = _curve(
            (0, 0),
            (0, 5.12),
            (1.20, 5.12),
            (2.94, 5.12, 2.94, 2.42, 1.2, 2.42),
            (0, 2.42),
        )
        kick = _curve((1.02, 2.42), (2.55, 0))
        piece = unary_union(
            [
                _stroke(g, 0.97),
                translate(_stroke(r, 0.97) | _stroke(kick, 0.97), 4.37),
                translate(_stroke(_curve((0, 0), (0, 5.12)), 0.97), 8.78),
            ]
        )
        name = translate(piece | translate(piece, 10.70), -9.74, -2.56)
        return _clean(translate(rotate(name, 21, origin=(0, 0)), 46.15, 56.85))
    if variant not in ("reference", "full"):
        raise ValueError(variant)
    gri = _gri(0.44 if variant == "reference" else 0.65)
    name = gri | translate(gri, 8.26)
    name = _fit(name, -7.47, -1.865, 7.47, 1.865)
    return _clean(translate(rotate(name, 21, origin=(0, 0)), 47.49, 58.29))


@lru_cache(None)
def artwork(variant="full"):
    """Individual reliefs. Warning and secondary emblems are opt-in."""
    return {
        "hand": _clean(_hand(variant)),
        "climber": _clean(_climber(variant)),
        "rope": _clean(_rope(variant)),
        "name": bridge(variant),
    }


def plate(variant="full"):
    art = artwork(variant)
    return unary_union([art[k] for k in ("hand", "climber", "rope")])


def _caption(text):
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    path = TextPath((0, 0), text, size=80, prop=FontProperties(family="DejaVu Sans"))
    return shapely.symmetric_difference_all(
        [Polygon(ring).buffer(0) for ring in path.to_polygons()]
    )


@lru_cache(None)
def warning():
    """Optional projected US caption for the visual reference, never a print."""
    lines = [
        ("WARNING:", 16.75, 68.56, 12.65, 2.32),
        ("Always hold", 15.9, 65.24, 14.79, 2.72),
        ("the brake side", 14.97, 62.18, 18.67, 2.68),
        ("of the rope", 14.45, 59.05, 13.91, 2.66),
    ]
    return _clean(
        unary_union(
            [
                translate(
                    rotate(_fit(_caption(text), 0, 0, w, h), 6.9, origin=(0, 0)), x, y
                )
                for text, x, y, w, h in lines
            ]
        )
    )


def _type_shapes():
    """Unscaled outlines shared by the reference and the desk cam."""
    # The P stem and L foot cross the lower and right sides of the oval.
    top = box(10, 31, 33, 48) | box(9, 8, 20, 46) | Point(30, 35.5).buffer(12.5)
    p = (top - box(20, 21, 40, 26)) - (
        box(20, 33, 30, 40) | Point(29.2, 36.5).buffer(3.5)
    )
    p |= box(10, 0, 20, 33)
    e = unary_union(
        [
            box(40, 11, 50, 48),
            box(46, 39, 62, 48),
            box(46, 26, 60, 34),
            box(46, 11, 62, 20),
        ]
    )
    t = box(62, 39, 87, 48) | box(69.5, 11, 80, 43)
    z = Polygon(
        [
            (88, 48),
            (113, 48),
            (113, 40),
            (99, 20),
            (113, 20),
            (113, 11),
            (86, 11),
            (86, 19),
            (100, 39),
            (88, 39),
        ]
    )
    ell = box(113, 11, 123, 48) | box(117, 11, 139, 20)
    return p, e, t, z, ell


@lru_cache(None)
def pretzl_word():
    """Join the six letters before adding the oval, in the reference grid."""
    p, e, t, z, ell = _type_shapes()
    # The extra R shares the P's right edge and meets the E at its bowl.
    # The downstroke ends short of the E so the diagonal remains visible.
    r = box(39, 11, 49, 48) | box(39, 25, 59.5, 48) | Point(59.5, 36.5).buffer(11.5)
    r -= box(49, 33, 58.25, 40) | Point(58.25, 36.5).buffer(3.5)
    r |= Polygon([(46, 28), (57, 28), (64, 11), (53, 11)])
    # Continue the shared E/T bar across the Z. Z and L share the foot.
    tail = translate(unary_union([e, t, box(85, 39, 90, 48), z, ell]), 29)
    return unary_union([p, r, tail]).buffer(-1.25).buffer(1.25)


@lru_cache(None)
def pretzl():
    """Use the reference's physical stroke widths and fit the extra R lengthwise."""
    # Grow the right end of the capsule to keep a printable slit beside L.
    # Widen just the fine outline for the A1's 0.4 mm nozzle.
    frame = box(28, 28, 134, 31).buffer(27)
    badge = pretzl_word() | (frame - frame.buffer(-4.25))
    # The original artwork occupies x=1..139, y=0..58 in the same grid.
    badge = scale(translate(badge, -84.5, -29), 10.80 / 138, 5.28 / 58, origin=(0, 0))
    return _clean(translate(rotate(badge, 96, origin=(0, 0)), 18.68, 45.44))


def _emblem(variant):
    """Vertical capsule on the exposed cam, drawn in a local 140 by 64 grid."""
    if variant == "mini":
        return Polygon()
    if variant not in ("full", "reference"):
        raise ValueError(variant)
    p, e, t, z, ell = _type_shapes()
    word = unary_union([p, e, t, z, ell]).buffer(-1.25).buffer(1.25)
    border = box(28, 28, 100, 31).buffer(27)
    graphic = word | (border - border.buffer(-2.8))
    if variant == "full":
        # At this scale the outline is narrower than one extrusion.
        graphic = word.buffer(1.35).buffer(-0.75)
    return _clean(graphic)


@lru_cache(None)
def cam(variant="reference"):
    """Cam mark seen through the window. Only the photo study uses PETZL."""
    if variant == "mini":
        return Polygon()
    if variant == "full":
        return pretzl()
    return _fit(rotate(_emblem(variant), 90, origin=(0, 0)), 15.86, 37.60, 21.14, 48.40)


@lru_cache(None)
def rear(variant="reference"):
    """Rear mark specified in front-view CAD coordinates, readable from -Z."""
    if variant == "mini":
        return Polygon()
    mark = rotate(_emblem(variant), -90, origin=(0, 0))
    return _fit(scale(mark, -1, 1, origin=(0, 0)), 38.25, 36, 43.75, 50)
