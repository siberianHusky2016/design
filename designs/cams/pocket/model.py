"""Parametric solids and assembly for two tabletop cam toys. All lengths in mm.

XY is the lobe plane. The thumb points down (-Y), +Z faces the user. Every
part is modelled in its flat print orientation, then placed with a rigid pose.
The two travel arguments are distances between axle and moving return posts.
"""

import ast
from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, degrees, hypot, radians, sin, sqrt
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh
from contours import (
    GRIP_X,
    GRIP_Y,
    finger_pad,
    lettering,
    rounded_plate,
    stem_outline,
    thumb_core,
    trigger_outline,
    trim,
)
from shapely import affinity as af
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union as union

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OPEN, PULL = 64.0, 85.0
TRACK = 16.0  # second guide below the return post
EYE_X = 14.5  # lower link joint
A0 = -4.0
FOLLOWER = (17.4260773 * 0.625, 20.4341834 * 0.625)
PITCH = hypot(
    FOLLOWER[0] * cos(radians(A0)) - FOLLOWER[1] * sin(radians(A0)) - EYE_X,
    OPEN + FOLLOWER[0] * sin(radians(A0)) + FOLLOWER[1] * cos(radians(A0)),
)
SCALES = {"large": 0.84, "small": 0.705, "narrow": 0.74}
LINK = 4.8
PLATE = 5.2
CORE = 10.8
HOLE = 3.3
CAP = 11.6
SEAT = 4.8
SPLIT_BOSS = 44.0
SHORT_SEAT = 2.8
# The printed colors are optional. They identify parts in the assembly views.
INK, RAIL, PIN = "#243442", "#415865", "#c6d0cc"
ORANGE, TEAL, BLUE = "#f56823", "#07938a", "#376ad4"
GOLD = "#f5b426"
SIDES = (1, -1)


def circle(d, x=0, y=0):
    return Point(x, y).buffer(d / 2, quad_segs=24)


def rounded(x0, y0, x1, y1, r):
    return box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=10)


def slot(x, y0, y1, d):
    return LineString([(x, y0), (x, y1)]).buffer(d / 2, quad_segs=24)


def prism(shape, h, z=0):
    """Extrude one or more closed planar regions, including through holes."""
    shape = shape.simplify(0.002, preserve_topology=True)
    if shape.geom_type == "MultiPolygon":
        return md.Manifold.batch_boolean([prism(poly, h, z) for poly in shape.geoms], md.OpType.Add)
    assert shape.is_valid and not shape.is_empty, shape.geom_type
    shape = orient(shape)
    paths = [np.asarray(r.coords)[:-1] for r in (shape.exterior, *shape.interiors)]
    return md.CrossSection(paths).extrude(h).translate((0, 0, z))


def post(d, h, z=0, hole=0):
    p = circle(d)
    if hole:
        p -= circle(hole)
    return prism(p, h, z)


def mesh_of(s):
    assert s.status() == md.Error.NoError and not s.is_empty()
    m = s.to_mesh()
    out = trimesh.Trimesh(np.array(m.vert_properties[:, :3]), np.array(m.tri_verts), process=False)
    assert out.is_volume and out.body_count == 1
    return out


def pose(x=0.0, y=0.0, z=0.0, a=0.0, side=1, mirror=1):
    """Planar angle in degrees, optional reflections to mount a part underside up."""
    c, s = cos(radians(a)), sin(radians(a))
    return np.array(
        [
            [mirror * c, -mirror * s, 0.0, x],
            [s, c, 0.0, y],
            [0.0, 0.0, side, z],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )


@dataclass
class Item:
    name: str
    solid: object
    matrix: np.ndarray
    color: str
    group: str

    def placed(self):
        return mesh_of(self.solid).apply_transform(self.matrix)


@lru_cache(None)
def lobe_face(size):
    # RoLeJo's original Friend perimeter, tooth profile and two windows.
    src = (HERE / "lobe-profile.scad").read_text()
    pts = np.array(ast.literal_eval(src.split("points = ")[1].split(",\n        paths")[0]))
    pts *= SCALES[size]
    plate = Polygon(pts[:460], [pts[460:670], pts[670:]])
    ear = circle(8.6, *FOLLOWER)
    # Rebuild the small ligament around the pivot and axle at each scale.
    plate = union([plate, circle(15.2), ear])
    return (plate - circle(8.6) - circle(HOLE, *FOLLOWER)).simplify(0.015)


@lru_cache(None)
def lobe(size, thickness):
    # Only round the rim and the lightening windows. Keep the complete
    # bearing lengths on the two journals, and the full-width working arc.
    face = lobe_face(size)
    windows = [
        ring
        for ring in face.interiors
        if not any(Polygon(ring).contains(Point(pt)) for pt in [(0, 0), FOLLOWER])
    ]
    assert len(windows) == 2
    profile = Polygon(face.exterior, windows)
    blank = rounded_plate(profile, thickness, 0.55, 0.65)
    holes = union([circle(8.6), circle(HOLE, *FOLLOWER)])
    return blank - prism(holes, thickness + 0.2, -0.1)


def crank(angle):
    c, s = cos(radians(angle)), sin(radians(angle))
    x, y = FOLLOWER
    return x * c - y * s, x * s + y * c


def drop(angle):
    x, y = crank(angle)
    return sqrt(PITCH**2 - (x - EYE_X) ** 2) - y


def angle_at(d):
    assert OPEN - 1e-6 <= d <= PULL + 1e-6
    lo, hi = -88.0, A0
    for _ in range(45):
        mid = (hi + lo) / 2
        if drop(mid) > d:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def reach(size, d):
    return af.rotate(lobe_face(size), angle_at(d), origin=(0, 0)).bounds[2]


@lru_cache(None)
def link():
    # The deep end counterbore sinks the head of the upper pin clear of
    # the next lobe. The opposite end has room for an external head.
    web = union([slot(0, 0, PITCH, 6.6), circle(11.2, 0, PITCH), circle(10.6)])
    web = web.buffer(5).buffer(-5) - slot(0, 11, PITCH - 11, 2.6)
    blank = rounded_plate(web, LINK, 0.58, 0.55)
    eyes = union([circle(5.5), circle(5.5, 0, PITCH)])
    return blank - prism(eyes, LINK + 0.2, -0.1) - prism(circle(8.6, 0, PITCH), 2.2, LINK - 2.0)


@lru_cache(None)
def flange(d, h):
    # Bed-facing radius softens the exposed head. Its journal seat stays flat.
    return rounded_plate(circle(d), h, 0, min(1.05, h - 0.25))


@lru_cache(None)
def pivot(top):
    # A journal shoulder bottoms on the plate. Glue the 3 mm peg only.
    length = 3.4 if top else 5.4
    return flange(8, 1.6) + post(5, length, 1.6) + post(3, 4.2, 1.6 + length)


@lru_cache(None)
def frame(split, filler=False, rear=False):
    if not split and filler:
        return prism(thumb_core(), 11.6)
    profile = stem_outline(split)
    holes = circle(8.6)
    if split:
        holes |= circle(HOLE, 0, -SPLIT_BOSS)
    if filler:
        # Both slider heads travel inside the center layer.
        cavity = rounded(-5.9, -107.4, 5.9, -57.6, 5.6)
        return prism(profile - holes - cavity, 5.6)
    h = 3.6 if split else LINK
    # A flat inner face bonds to the core. Only the exposed side rolls over.
    blank = rounded_plate(profile, h, 1.55)
    holes |= slot(0, -OPEN - 0.3, -PULL - TRACK + 0.3, 6.6)
    return (
        blank
        - prism(holes, h + 0.2, -0.1)
        - prism(lettering(split, rear), 0.8, h - 0.6)
        - prism(trim(), 0.6, h - 0.4)
    )


@lru_cache(None)
def trigger(split):
    h = PLATE if split else CORE
    # Toytem has separate inboard pads. Needle has one thick saddle.
    blank = rounded_plate(trigger_outline(), h, 1.9 if split else 2.3, 0 if split else 2.3)
    holes = [circle(HOLE, side * EYE_X) for side in SIDES]
    if split:
        holes.extend(circle(HOLE, side * x) for side in SIDES for x in (25, 37))
    bore = HOLE if split else 6.3
    holes.extend([circle(bore), circle(bore, 0, -TRACK)])
    return blank - prism(union(holes), h + 0.2, -0.1)


@lru_cache(None)
def finger_height(split):
    """Tangent center of a 20 mm fingertip on the actual faceted saddle.

    The loft uses a small polygon simplification. Find contact with the
    exported rim instead of assuming a perfectly horizontal resting face.
    """
    shape = Polygon()
    for path in trigger(split).project().to_polygons():
        shape = shape.symmetric_difference(Polygon(path))
    lo, hi = GRIP_Y, GRIP_Y + 12
    for _ in range(36):
        mid = (lo + hi) / 2
        if shape.distance(Point(GRIP_X, mid)) < 10:
            lo = mid
        else:
            hi = mid
    assert abs(hi - GRIP_Y - 10) < 0.008
    return hi


@lru_cache(None)
def pad():
    return (
        rounded_plate(finger_pad(), 6, 0, 1.8)
        + post(3, 3.8, 6).translate((25, 0, 0))
        + post(3, 3.8, 6).translate((37, 0, 0))
    )


@lru_cache(None)
def slide_pin(upper=False):
    # The longer peg passes through the trigger into its flanged button.
    return flange(10, 1.8) + post(6, 4.2, 1.8) + post(3, 8.4 if upper else 4.4, 6.0)


@lru_cache(None)
def split_button(fixed):
    base = flange(CAP, 2.0) + post(6, SHORT_SEAT, 2.0)
    if fixed:
        return base + post(3, 9.8, 2.0 + SHORT_SEAT)
    return base - post(HOLE, 4.0, 1.2)


@lru_cache(None)
def keeper(length):
    # Print face down. The stem above the face forms the band seat.
    return flange(CAP, 2.0) + post(6, SEAT, 2.0) + post(3, length, 2.0 + SEAT)


@lru_cache(None)
def eyelet():
    return flange(10.6, 1.8) + post(3.0, 4.2, 1.8)


@lru_cache(None)
def tube(d, h, bore):
    return post(d, h, hole=bore)


def build(split, front=OPEN, back=None, returns=None):
    """Optional bands illustrate the assembly and stay off the print bed."""
    if returns not in (None, "bands"):
        raise ValueError("Choose bands or omit the returns.")
    back = front if back is None else back
    assert split or back == front
    parts = []

    def add(name, solid, color, matrix, group):
        parts.append(Item(name, solid, matrix, color, group))

    def fixed(name, solid, color, matrix):
        add(name, solid, color, matrix, "fixed")

    end = 23.2 if split else 16.6
    seat = end + 2.0
    fixed("Core", frame(split, True), RAIL, pose(z=-2.8 if split else -5.8))
    fixed("Axle", tube(8, 2 * end, HOLE), PIN, pose(z=-end))
    if not split:
        add(
            "Broad centre",
            lobe("narrow", CORE),
            BLUE,
            pose(z=-5.4, a=angle_at(front), mirror=-1),
            "front",
        )
        add("Trigger", trigger(False), INK, pose(y=-front, z=-5.4), "front")
        for suffix, dy in [("top", 0), ("bottom", TRACK)]:
            add("Runner " + suffix, tube(6, 22, HOLE), PIN, pose(y=-front - dy, z=-11), "front")
    for face, dist in [(1, front), (-1, back)]:
        label = "Front " if face == 1 else "Rear "
        group = "front" if face == 1 or not split else "rear"
        color = (ORANGE if face == 1 else TEAL) if split else BLUE
        size = ("large" if face == 1 else "small") if split else "narrow"
        a = angle_at(dist)
        fx, fy = crank(a)
        tilt = degrees(atan2(EYE_X - fx, dist + fy))
        zlink = 12.4 if split else 5.8

        def at(z, x=0, y=0, turn=0, flip=1, hand=1, face=face):
            return pose(x, y, face * z, turn, face * flip, hand)

        def moving(name, solid, hue, where, label=label, group=group):
            add(label + name, solid, hue, where, group)

        # Mirror the back frame in X too, so its warning is readable.
        fixed(
            label + "cheek", frame(split, rear=face < 0), INK, at(2.8 if split else 5.8, hand=face)
        )
        if split:
            fixed(label + "axle cap", eyelet(), PIN, at(end + 1.8, flip=-1))
            fixed(label + "band seat", tube(CAP, 5.6, HOLE), RAIL, at(6.4, y=-SPLIT_BOSS))
            fixed(
                label + "fixed button", split_button(True), color, at(16.8, y=-SPLIT_BOSS, flip=-1)
            )
        else:
            fixed(label + "axle seat", tube(CAP, 2, HOLE), RAIL, at(end))
            fixed(label + "axle button", keeper(6.2), color, at(seat + SEAT + 2, flip=-1))
        if split:
            moving("inner", lobe(size, PLATE), color, at(6.8, turn=a, hand=-1))
            moving("bar", trigger(True), INK, at(6.8, y=-dist))
            fixed(label + "hub spacer", tube(12.0, 5.2, 8.6), RAIL, at(12.2))
            for side in SIDES:
                moving("pad " + str(side), pad(), color, at(0.8, y=-dist, hand=side))
            for suffix, dy in [("top", 0), ("bottom", TRACK)]:
                moving("slider " + suffix, slide_pin(dy == 0), PIN, at(0.8, y=-dist - dy))
        else:
            moving("guide seat", tube(CAP, 7.6, HOLE), RAIL, at(11, y=-dist))
            moving("guide cap", eyelet(), PIN, at(12.8, y=-dist - TRACK, flip=-1))
        moving("outer", lobe(size, PLATE), color, at(zlink + LINK + 0.4, turn=a))
        button = split_button(False) if split else keeper(11.8)
        moving(
            "bar button", button, color, at(16.8 if split else seat + SEAT + 2, y=-dist, flip=-1)
        )
        for side in SIDES:
            suffix = " left" if side < 0 else " right"
            # Upper recess always faces AWAY from the lobe it operates.
            start = zlink if side < 0 else zlink + LINK
            moving("link" + suffix, link(), RAIL, at(start, side * EYE_X, -dist, tilt, -side, side))
            bearing = zlink - 0.4 if side < 0 else zlink + LINK + 0.4
            moving(
                "short" + suffix, pivot(True), PIN, at(bearing - 5 * side, side * fx, fy, flip=side)
            )
            moving(
                "long" + suffix,
                pivot(False),
                PIN,
                at(zlink - 0.4 + 7, side * EYE_X, -dist, flip=-1),
            )
        if returns == "bands":
            start = -SPLIT_BOSS if split else 0
            loop = slot(0, start, -dist, 8) - slot(0, start, -dist, 6)
            moving("rubber band", prism(loop, 1.6), GOLD, at(12.6 if split else seat + 1.6))
    return parts
