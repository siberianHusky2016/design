"""Gold #2 tabletop toy. One keyed stem, captive trigger and axially bolted bridge.

Dimensions in mm. On the stem, +Y points to the head, X spans the loop and
+Z faces the number. Apply m.front(5.2) for assembly. The bridge's local Z
axis runs along the axles, with the two bearing faces at 0 and 10.4.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import Polygon, affinity, box

import mechanism as a

# isort: split
import blue_3_bridge as blue_bridge
import blue_3_grip as blue
import gold_2_head as head

m = a.m
GOLD = m.SIZES[2]
SIDE = a.SIDE
STOP = -a.top(GOLD)
SHOULDER = a.bottom(GOLD)
SHIFT = SHOULDER - blue.SHOULDER
# All seat stations are distances below the axle centerline along -Y.
# From the screw's bearing face to the near face of the captive nut is
# 47.1 mm, leaving 0.8 mm beyond a 2.90 mm thick nut with a 2 in screw.
HEAD_SEAT = 47.0
NUT_SEAT = 94.1
TIP_DEPTH = 100.4
PASSAGE = 4.10
TUNNEL = 7.50
NUT_SLOT = 8.35
SLOT_HEIGHT = 3.30
LENGTH = 5.10
FIT = 0.15
TIP_GAP = 0.40
ROOT = 0.50
SPLIT_Y = -144.8 + SHIFT


def _key(r):
    """One clipped corner distinguishes front from rear before pinning."""
    core = Polygon(
        [(-2.55, -2.0), (-2.55, 2.0), (1.25, 2.0), (2.55, 0.7), (2.55, -2.0)]
    )
    return np.asarray(core.buffer(r, quad_segs=16).exterior.coords[:-1])


def _loft(levels):
    """Loft parallel, clockwise XZ contours along +Y. All share vertices."""
    rings = []
    for height, radius in levels:
        x, z = _key(radius).T
        rings.append(np.column_stack([x, np.full(len(x), height - STOP), z + SIDE]))
    indices = np.arange(len(rings) * len(x)).reshape(len(rings), -1)
    following = np.roll(indices, -1, axis=1)
    walls = blue._quads(indices[:-1], following[:-1], following[1:], indices[1:])
    fan = np.arange(1, len(x) - 1)
    caps = np.c_[fan * 0, fan, fan + 1]
    faces = np.vstack([walls, caps[:, ::-1], caps + indices[-1, 0]])
    solid = md.Manifold(md.Mesh64(np.vstack(rings), faces.astype("u8")))
    assert solid.status() == md.Error.NoError and solid.volume() > 0
    return solid


def _blend(radius):
    """Quarter circle, tangent to both the shoulder and the long shank."""
    for t in np.linspace(0, np.pi / 2, 11):
        yield radius * (1 - np.cos(t)), radius * (1 - np.sin(t))


@lru_cache(None)
def tongue():
    # Overlap the rail without extending into its rear keyway.
    levels = [(-0.25, 1 + ROOT)]
    levels.extend((y, 1 + r) for y, r in _blend(ROOT))
    levels.extend([(LENGTH - 0.4, 1), (LENGTH, 0.6)])
    return _loft(levels) - _rail_bore()


def _bore(diameter, start, end, *, edge=False):
    """Horizontal printed hole. Shorten the unsupported roof with 45° tangents."""
    r = diameter / 2
    top = r + 0.27
    flat = 2**0.5 * r - top
    roof = Polygon(
        [(-r / 2**0.5, r / 2**0.5), (-flat, top), (flat, top), (r / 2**0.5, r / 2**0.5)]
    )
    profile = roof | a.circle(diameter)
    # Local -X faces up when the grip prints on its long edge.
    if edge:
        profile = affinity.rotate(profile, 90, origin=(0, 0))
    return blue._along_y(profile, -start, -end)


def _rail_bore():
    return _bore(PASSAGE, STOP - LENGTH - 1, TIP_DEPTH, edge=True)


def _nut_trap():
    """Rear entrance and closed hex half, centered on the rail axis."""
    half = NUT_SLOT / 2
    tip = NUT_SLOT / np.sqrt(3)
    outline = Polygon(
        [(-half, -8), (-half, tip / 2), (0, tip), (half, tip / 2), (half, -8)]
    )
    return blue._along_y(outline, -NUT_SEAT, -NUT_SEAT - SLOT_HEIGHT)


def _socket():
    # Increasing the relief radius keeps the shoulder clear at the root.
    relief = ROOT + 0.10
    levels = [(-1, 1 + FIT + relief)]
    levels.extend((y, 1 + FIT + r) for y, r in _blend(relief))
    levels.append((LENGTH + TIP_GAP, 1 + FIT))
    return _loft(levels).transform(m.front(SIDE)[:3]).translate((0, 0, SIDE))


@lru_cache(None)
def bridge(*, pads=True):
    """Black bridge with two bearing seats and a keyed socket. V2.3 omits the pads."""
    x = m.HALF
    bar = head.backing(5.95)
    # The Blue neck is constant below 30 mm. Trim its straight end for Gold.
    neck = blue_bridge._neck().trim_by_plane((0, 1, 0), -STOP)
    # Reinforce the neck around the long driver passage. Keep the bearing
    # faces untouched. The taper fades into the original rounded socket.
    sleeve = a.turn(
        [(0, 16.4), (4.95, 16.4), (5.65, 21), (5.65, 25), (5.18, 32), (0, 32)]
    )
    neck += sleeve.rotate((90, 0, 0)).translate((0, 0, SIDE))
    body = a.rounded_plate(bar, 2 * SIDE, 0.65, 0.45) + neck
    for side in (-1, 1):
        face = SIDE * (1 + side)
        if pads:
            body += head.supports(1, face, side)
        pocket = a.post(8.7, head.SEAT) + md.Manifold.cylinder(0.15, 4.5, 4.35, 64)
        body -= pocket.transform(a.pose(x, 0, face, side=-side)[:3])
        body -= a.post(6.05, 14, -1).translate((side * x, 0, 0))
        floor = 0 if side < 0 else 2 * SIDE - head.SEAT
        body -= a.post(7.9, 1.15).transform(a.pose(side * x, 0, floor, side=-side)[:3])
    # The round head bears on a flat annular seat above the keyed pilot.
    body -= _bore(TUNNEL, -8, HEAD_SEAT)
    body -= _bore(PASSAGE, HEAD_SEAT - 0.2, STOP + 1)
    return body - _socket()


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
    _, inner = blue._contours()
    px, py = inner[:25].T
    depth = np.interp(span, px, -py)
    # Shallow 0.6 mm dish across the thumb. Preserve the 40 mm clear height.
    y += weight * (depth - 149.5 - 0.6 * (span / 10) ** 2)
    # Extend the straight center band. Move both rounded edges rigidly outwards.
    z += weight * 2.1 * np.clip((z - SIDE) / (3.4 - 2.95), -1, 1)
    return vertices


@lru_cache(None)
def _loop():
    # Only the saddle needs extra samples. Keep the original yoke, rim and reach.
    top, tail = blue._loop().split_by_plane((0, 1, 0), -143)
    center, end = tail.split_by_plane((0, 1, 0), -165)
    center = center.refine_to_length(0.55).warp_batch(_saddle).simplify(0.003)

    # Extend the first straight section up to the stop itself. Unioning a
    # duplicate stop there leaves coincident edges in single-precision STLs.
    def yoke(points):
        first = points[:, 1] > blue.SHOULDER - blue.YOKE + 0.25
        points[first, 1] = blue.SHOULDER
        return points

    top = top.warp_batch(yoke)

    # Flare only the stationary stop below the moving trigger. Allow the
    # screw end to continue past the nut into the closed tip relief.
    def flare(points):
        x, y, z = points.T
        weight = 1 - _ease((-y + blue.SHOULDER - 6) / 12)
        x *= 1 + weight * (13.2 / 9.0 - 1)
        z += (z - SIDE) * weight * (13.0 / 11.5 - 1)
        return points

    top = top.refine_to_length(1.25).warp_batch(flare).simplify(0.005)
    return (top + center + end).translate((0, SHIFT, 0))


def _marks():
    # The numeral is upright with the loop at the top. Keep the rear artwork
    # mirrored in its own face, as in the original emblem.
    badge = m.soften(Polygon([(0, -121.3), (12.45, -144), (-12.45, -144)]), 2.15)
    number = m.marks(GOLD)[1]
    x0, y0, x1, y1 = number.bounds
    scale = -6.0 / (y1 - y0)
    number = affinity.translate(number, -(x0 + x1) / 2, -(y0 + y1) / 2)
    number = affinity.scale(number, scale, scale, origin=(0, 0))
    number = affinity.translate(number, yoff=blue.BADGE_Y)
    emblem = blue._emblem()
    assert badge.contains(number) and badge.contains(emblem)
    return tuple(affinity.translate(p, yoff=SHIFT) for p in (badge, number, emblem))


@lru_cache(None)
def stem():
    """One continuous physical part including the filled-in markings."""
    rail = box(-1.3, -1.3, 1.3, 1.3).buffer(3.2, quad_segs=18)
    rail -= box(-1.5, -5, 1.5, -3.5)
    body = blue._along_y(rail, -STOP, SHOULDER - 0.5) + tongue()
    body += _loop()
    body -= _rail_bore() + _nut_trap()
    badge, _, _ = _marks()
    # Inset both triangular panels by 0.2 mm. The color fills are flush to them.
    body -= a.prism(badge, 1, SIDE + 3.2) + a.prism(badge, 1, SIDE - 4.2)
    return body


@lru_cache(None)
def stem_materials():
    """Registered, non-overlapping volumes for a single multicolor print."""
    badge, number, emblem = _marks()
    base, loop = stem().split_by_plane((0, 1, 0), SPLIT_Y)
    field, base = base.split(a.prism(badge - number, 1.4, SIDE + 2.4))
    glyph, base = base.split(a.prism(emblem, 1.4, SIDE - 3.8))
    return [
        ("Stem and 2", "Black", base),
        ("Thumb loop", "White", loop),
        ("Number field", "White", field),
        ("Emblem", "White", glyph),
    ]
