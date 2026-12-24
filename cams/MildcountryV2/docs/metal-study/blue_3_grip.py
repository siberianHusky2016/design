"""MildCountry V2.1 Blue #3 lower stem, up to the latch seating plane.

Stem coordinates in mm. X spans the loop, +Y points at the head and +Z
faces the size marking. The guide ends at the bridge seating plane.
"""

import re
from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box

import mechanism as a

# isort: split
from shared.cams.contours import bezier
from shared.cams.model import prism

SPEC = a.m.SIZES[3]
SHOULDER = a.bottom(SPEC)
YOKE = 4.0
BLEND = 15.0
BADGE_Y = -137.1


def _contours():
    """Clockwise outlines through the widest section of the rim."""
    start = SHOULDER - YOKE
    outside = [(4.5, start + 0.5), (4.5, start)]
    outside.extend(bezier(outside[-1], (4.5, -115.4), (9.1, -124), (14.5, -135.2)))
    outside.extend(bezier(outside[-1], (20.5, -147), (24, -155), (24, -171)))
    outside.extend(bezier(outside[-1], (24, -187), (14.5, -196), (0, -196)))
    inside = [(0, -149.5)]
    inside.extend(bezier(inside[-1], (13, -149.5), (17.5, -156), (17.5, -171)))
    inside.extend(bezier(inside[-1], (17.5, -183), (10, -189.5), (0, -189.5)))
    outer, inner = np.asarray(outside), np.asarray(inside)
    return (
        np.vstack([outer, outer[-2::-1] * (-1, 1)]),
        np.vstack([inner, inner[-2:0:-1] * (-1, 1)]),
    )


def _rounds(path, *, hole):
    """Blend the 11.5 mm trigger stop to the 6.8 mm rim, rounding both faces."""
    tangent = np.roll(path, -1, axis=0) - np.roll(path, 1, axis=0)
    if not hole:
        # The outer curve starts and ends on the straight sides of the yoke.
        tangent[:2], tangent[-2:] = (0, -1), (0, 1)
    normal = tangent[:, ::-1] * (1, -1) / np.linalg.norm(tangent, axis=1)[:, None]
    if hole:
        normal *= -1
    u = np.clip((SHOULDER - YOKE - path[:, 1]) / BLEND, 0, 1)
    blend = u * u * (3 - 2 * u)
    half = 5.75 + (3.4 - 5.75) * blend
    radius = 2.2 + (2.95 - 2.2) * blend
    angles = np.linspace(0, np.pi / 2, 19)
    rings = []
    for side, arc in [(-1, angles[::-1]), (1, angles)]:
        for theta in arc:
            xy = path + normal * (radius * (1 - np.cos(theta)))[:, None]
            z = a.SIDE + side * (half - radius * (1 - np.sin(theta)))
            rings.append(np.column_stack([xy, z]))
    return np.asarray(rings)


def _quads(p, q, r, s):
    """Triangulate a strip or grid of quads along the p-r diagonals."""
    return np.stack([p, q, r, p, r, s], axis=-1).reshape(-1, 3)


def _loop():
    outer, inner = _contours()
    rim = _rounds(outer, hole=False)
    opening = _rounds(inner, hole=True)
    vertices = np.vstack([rim.reshape(-1, 3), opening.reshape(-1, 3)])
    outside = np.arange(rim.size // 3).reshape(rim.shape[:2])
    inside = outside.size + np.arange(opening.size // 3).reshape(opening.shape[:2])
    # Close the top of the rim inside the yoke. The thumb opening is continuous.
    following = np.roll(inside, -1, axis=1)
    faces = [
        _quads(outside[:-1, 1:], outside[:-1, :-1], outside[1:, :-1], outside[1:, 1:]),
        _quads(outside[:-1, 0], outside[:-1, -1], outside[1:, -1], outside[1:, 0]),
        _quads(inside[:-1], following[:-1], following[1:], inside[1:]),
    ]
    # Each tapered shoulder section has a different height. Span it locally,
    # then triangulate the planar face around the thumb opening.
    split = np.flatnonzero(outer[:, 1] < SHOULDER - YOKE - BLEND)[0]
    j = np.arange(split)
    for side, winding in [(0, -1), (-1, 1)]:
        edge = outside[side]
        shoulder = _quads(edge[j], edge[j + 1], edge[-j - 2], edge[-j - 1])
        faces.append(shoulder[:, ::-winding])
        loops = (edge[split:-split][::-1], inside[side])
        flat = md.triangulate([vertices[ids, :2] for ids in loops], allow_convex=False)
        faces.append(np.concatenate(loops)[flat][:, ::winding])
    return md.Manifold(md.Mesh(vertices.astype("f4"), np.vstack(faces).astype("u4")))


def _emblem():
    """Mirror the existing ring and bars for the back of the badge."""
    source = (a.ROOT / "shared/artwork.scad").read_text()
    points = source.split("module friend_glyph_emblem_ring()")[1].split("paths =")[0]
    xy = np.asarray(re.findall(r"\[([\d.]+), ([\d.]+)\]", points), float)
    assert xy.shape == (128, 2)
    xy -= (5.51108, 5.46627)
    ring = Polygon(xy[:64], [xy[64:]])
    ring |= box(-4.51804, 0.47917, -4.51804 + 9.02976, 0.47917 + 0.74507)
    ring |= box(-3.57476, 2.12646, -3.57476 + 6.92876, 2.12646 + 0.74506)
    return affinity.translate(
        affinity.scale(ring, -0.93, 0.93, origin=(0, 0)), yoff=BADGE_Y
    )


def _marked_loop():
    badge = a.m.soften(Polygon([(0, -121.3), (12.45, -145), (-12.45, -145)]), 2.15)
    number = a.m.marks(SPEC)[1]
    x0, y0, x1, y1 = number.bounds
    number = affinity.translate(number, -(x0 + x1) / 2, BADGE_Y - (y0 + y1) / 2)
    number = affinity.scale(number, 0.94, 0.94, origin=(0, BADGE_Y))
    emblem = _emblem()
    assert badge.contains(number) and badge.contains(emblem)
    body = _loop()
    # Recess each badge 0.4 mm, then the numeral or emblem another 0.6 mm.
    body -= prism(badge, 2, a.SIDE + 3.0) + prism(badge, 2, a.SIDE - 5.0)
    body -= prism(number, 2, a.SIDE + 2.4) + prism(emblem, 2, a.SIDE - 4.4)
    return body


def _along_y(profile, top, bottom):
    return prism(profile, top - bottom).rotate((90, 0, 0)).translate((0, top, a.SIDE))


@lru_cache(None)
def grip(*, sample=False):
    """For the fit sample, keep 21 mm of guide and the same 4 mm stop."""
    top = a.top(SPEC)
    shoulder = top - 21 if sample else SHOULDER
    rail = box(-1.3, -1.3, 1.3, 1.3).buffer(3.2, quad_segs=18)
    rail -= box(-1.5, -5, 1.5, -3.5)
    yoke = box(-2.3, -3.55, 2.3, 3.55).buffer(2.2, quad_segs=18)
    guide = _along_y(rail, top, shoulder - 0.5)
    stop = _along_y(yoke, shoulder, shoulder - YOKE)
    body = guide + stop
    return body if sample else body + _marked_loop()
