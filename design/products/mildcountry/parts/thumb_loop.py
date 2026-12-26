"""One thumb saddle and loop profile, positioned at the lower trigger stop.

The local spline frame stays fixed so changes to one size cannot move the
control points of any other size. All distances are in millimeters.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import Polygon, affinity

from design.components.markings.wc import emblem
from design.products.mildcountry import profiles as m
from shared.cams.contours import bezier

SIDE = m.WIDTH / 2
# Top of the original spline in its drawing coordinates. Preserve the full
# station when translating the mesh to keep the print triangles unchanged.
ORIGIN_Y = -103.41264377781506
YOKE = 4.0
BLEND = 15.0
BADGE_Y = -137.1


def _contours():
    """Clockwise outlines through the widest section of the rim."""
    start = ORIGIN_Y - YOKE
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
    u = np.clip((ORIGIN_Y - YOKE - path[:, 1]) / BLEND, 0, 1)
    blend = u * u * (3 - 2 * u)
    half = 5.75 + (3.4 - 5.75) * blend
    radius = 2.2 + (2.95 - 2.2) * blend
    angles = np.linspace(0, np.pi / 2, 19)
    rings = []
    for side, arc in [(-1, angles[::-1]), (1, angles)]:
        for theta in arc:
            xy = path + normal * (radius * (1 - np.cos(theta)))[:, None]
            z = SIDE + side * (half - radius * (1 - np.sin(theta)))
            rings.append(np.column_stack([xy, z]))
    return np.asarray(rings)


def _quads(p, q, r, s):
    """Triangulate a strip or grid of quads along the p-r diagonals."""
    return np.stack([p, q, r, p, r, s], axis=-1).reshape(-1, 3)


def _rim():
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
    split = np.flatnonzero(outer[:, 1] < ORIGIN_Y - YOKE - BLEND)[0]
    j = np.arange(split)
    for side, winding in [(0, -1), (-1, 1)]:
        edge = outside[side]
        shoulder = _quads(edge[j], edge[j + 1], edge[-j - 2], edge[-j - 1])
        faces.append(shoulder[:, ::-winding])
        loops = (edge[split:-split][::-1], inside[side])
        flat = md.triangulate([vertices[ids, :2] for ids in loops], allow_convex=False)
        faces.append(np.concatenate(loops)[flat][:, ::winding])
    return md.Manifold(md.Mesh(vertices.astype("f4"), np.vstack(faces).astype("u4")))


def _ease(t):
    u = np.clip(t, 0, 1)
    return u * u * (3 - 2 * u)


def _saddle(vertices):
    """Widen the curved inner rim locally and preserve its 2.95 mm edge rounds."""
    x, y, z = vertices.T
    span = abs(x)
    distance = -y
    # The 20 mm contact area blends out into the unchanged loop on both sides.
    weight = (1 - _ease((span - 10) / 6)) * (1 - _ease((distance - 159) / 5))
    weight *= _ease((distance - 144.2) / 2.35)
    _, inner = _contours()
    px, py = inner[:25].T
    depth = np.interp(span, px, -py)
    # Shallow 0.6 mm dish across the thumb. Preserve the 40 mm clear height.
    y += weight * (depth - 149.5 - 0.6 * (span / 10) ** 2)
    # Extend the straight center band. Move both rounded edges rigidly outwards.
    z += weight * 2.1 * np.clip((z - SIDE) / (3.4 - 2.95), -1, 1)
    return vertices


@lru_cache(None)
def _master():
    # Only the saddle needs extra samples. Keep the original yoke, rim and reach.
    top, tail = _rim().split_by_plane((0, 1, 0), -143)
    center, end = tail.split_by_plane((0, 1, 0), -165)
    center = center.refine_to_length(0.55).warp_batch(_saddle).simplify(0.003)

    # Extend the first straight section up to the stop itself. Unioning a
    # duplicate stop there leaves coincident edges in single-precision STLs.
    def yoke(points):
        first = points[:, 1] > ORIGIN_Y - YOKE + 0.25
        points[first, 1] = ORIGIN_Y
        return points

    top = top.warp_batch(yoke)

    # Flare only the stationary stop below the moving trigger. Allow the
    # screw end to continue past the nut into the closed tip relief.
    def flare(points):
        x, y, z = points.T
        weight = 1 - _ease((-y + ORIGIN_Y - 6) / 12)
        x *= 1 + weight * (13.2 / 9.0 - 1)
        z += (z - SIDE) * weight * (13.0 / 11.5 - 1)
        return points

    top = top.refine_to_length(1.25).warp_batch(flare).simplify(0.005)
    return top + center + end


def loop(spec):
    """Translate the single master profile to this size's lower stop."""
    return _master().translate((0, -spec.lower_stop - ORIGIN_Y, 0))


@lru_cache(None)
def marks(spec):
    """Position the WC circle on the front and the number on the rear.

    The loop faces up to read the size. Reflect only Y in print coordinates,
    because the opposite face already reverses X.
    """
    badge = m.soften(Polygon([(0, -121.3), (12.45, -144), (-12.45, -144)]), 2.15)
    number = m.number_mark(spec)
    x0, y0, x1, y1 = number.bounds
    scale = 6.0 / (y1 - y0)
    number = affinity.translate(number, -(x0 + x1) / 2, -(y0 + y1) / 2)
    number = affinity.scale(number, scale, -scale, origin=(0, 0))
    number = affinity.translate(number, yoff=BADGE_Y)
    logo = affinity.translate(
        affinity.scale(emblem(), 0.93, 0.93, origin=(0, 0)), yoff=BADGE_Y
    )
    assert badge.contains(number) and badge.contains(logo)
    shift = -spec.lower_stop - ORIGIN_Y
    return tuple(affinity.translate(p, yoff=shift) for p in (badge, logo, number))
