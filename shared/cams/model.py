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
from shapely import affinity as af
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union as union

from cams.Needle.src.needle import (
    GRIP_X,
    lettering,
    stem_outline,
    thumb_core,
    trigger_outline,
    trim,
)
from cams.Toytem.src import toytem
from shared.cams.contours import GRIP_Y, rounded, rounded_plate

HERE = Path(__file__).resolve().parent
OPEN, PULL = 64.0, 85.0
TRACK = 16.0  # second guide below the return post
EYE_X = 14.5  # lower link joint
A0 = -4.0
FOLLOWER = (17.4260773 * 0.625, 20.4341834 * 0.625)
SCALES = {"large": 0.84, "small": 0.705, "narrow": 0.74}
LINK = 4.8
PLATE = 5.2
CORE = 10.8
HOLE = 3.3
CAP = 11.6
SEAT = 4.8
SPLIT_BOSS = 44.0
SHORT_SEAT = 2.8
# Needle display colors, followed by the physical Toytem filament palette.
INK, RAIL, PIN = "#243442", "#415865", "#c6d0cc"
BLUE = "#376ad4"
GOLD = "#f5b426"
SIDES = (1, -1)
BLACK, WHITE = "#171819", "#F7F7F2"
ORANGE, RED, ACCENT_BLUE = "#FF6A13", "#D92E34", "#1854CC"
TOYTEM_FILAMENTS = {"Black": BLACK, "White": WHITE, "Orange": ORANGE}


@dataclass(frozen=True)
class HeadSpec:
    """Dimensions of both lobe pairs and their common linkage, in mm."""

    number: int
    front: float
    rear: float
    radius: float
    travel: float
    accent: str
    color: str

    @property
    def pull(self):
        return OPEN + self.travel

    @property
    def follower(self):
        scale = self.radius / hypot(*FOLLOWER)
        return tuple(scale * component for component in FOLLOWER)


# The available accents follow Totem color order. The dimensions are specific to Toytem.
# The smaller pair has a reduced offset on #1 to keep the pivots inside the rim.
# #3 reuses the original links but stops early, clear of the rubber-band seat.
SIZES = {
    1: HeadSpec(1, 52.1, 49.0, 12.9, 12.0, "Blue", ACCENT_BLUE),
    2: HeadSpec(2, 64.9, 54.5, 14.65, 18.0, "Red", RED),
    3: HeadSpec(3, 84.5, 70.9, hypot(*FOLLOWER), 16.2, "Orange", ORANGE),
}


# Straight and stepped tabletop test gaps, in mm. Each stepped pair lists
# the front gap first. Both gaps must lie inside their respective strokes.
BENCH_GAPS = {1: (44, (46, 43)), 2: (50, (55, 46)), 3: (67, (74, 62))}


def filament_palette(spec=None):
    if spec is None:
        return TOYTEM_FILAMENTS
    return {"Black": BLACK, "White": WHITE, spec.accent: spec.color}


def toytem_filament(name, spec=None):
    """Apply one filament per part, including both halves of the twin head."""
    if name.endswith((" inner", " outer", " axle cap")):
        return "White"
    if name.endswith((" link left", " link right")):
        return spec.accent if spec else "Orange"
    return "Black"


def circle(d, x=0, y=0):
    return Point(x, y).buffer(d / 2, quad_segs=24)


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
def source_points():
    # RoLeJo's original Friend perimeter, tooth profile and two windows.
    src = (HERE / "lobe-profile.scad").read_text()
    pts = np.array(ast.literal_eval(src.split("points = ")[1].split(",\n        paths")[0]))
    pts.flags.writeable = False
    return pts


@lru_cache(None)
def open_span():
    x, y = source_points()[:460].T
    return 2 * max(x * cos(radians(A0)) - y * sin(radians(A0)))


@lru_cache(None)
def lobe_face(size, spec=None):
    if spec is None:
        scale = SCALES[size]
    else:
        scale = {"large": spec.front, "small": spec.rear}[size] / open_span()
    follower = FOLLOWER if spec is None else spec.follower
    pts = source_points() * scale
    plate = Polygon(pts[:460], [pts[460:670], pts[670:]])
    ear = circle(8.6, *follower)
    # Rebuild the small ligament around the pivot and axle at each scale.
    plate = union([plate, circle(15.2), ear])
    return (plate - circle(8.6) - circle(HOLE, *follower)).simplify(0.015)


@lru_cache(None)
def lobe(size, thickness, spec=None):
    # Only round the rim and the lightening windows. Keep the complete
    # bearing lengths on the two journals, and the full-width working arc.
    follower = FOLLOWER if spec is None else spec.follower
    face = lobe_face(size, spec)
    windows = [
        ring
        for ring in face.interiors
        if not any(Polygon(ring).contains(Point(pt)) for pt in [(0, 0), follower])
    ]
    assert len(windows) == 2
    profile = Polygon(face.exterior, windows)
    blank = rounded_plate(profile, thickness, 0.55, 0.65)
    holes = union([circle(8.6), circle(HOLE, *follower)])
    return blank - prism(holes, thickness + 0.2, -0.1)


def crank(angle, spec=None):
    c, s = cos(radians(angle)), sin(radians(angle))
    x, y = FOLLOWER if spec is None else spec.follower
    return x * c - y * s, x * s + y * c


@lru_cache(None)
def link_pitch(spec=None):
    x, y = crank(A0, spec)
    return hypot(x - EYE_X, OPEN + y)


def drop(angle, spec=None):
    x, y = crank(angle, spec)
    return sqrt(link_pitch(spec) ** 2 - (x - EYE_X) ** 2) - y


@lru_cache(maxsize=4096)
def angle_at(d, spec=None):
    limit = PULL if spec is None else spec.pull
    if not OPEN - 1e-6 <= d <= limit + 1e-6:
        raise ValueError(f"Trigger distance {d:g} outside {OPEN:g} to {limit:g} mm")
    lo, hi = -88.0, A0
    if drop(lo, spec) < limit:
        raise ValueError("Link cannot reach the guide stop")
    for _ in range(45):
        mid = (hi + lo) / 2
        if drop(mid, spec) > d:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def reach(size, d, spec=None):
    return af.rotate(lobe_face(size, spec), angle_at(d, spec), origin=(0, 0)).bounds[2]


def contact_positions(spec, gaps):
    """Trigger distances when the two pairs touch the walls of a mock slot."""
    stops = []
    for size, gap in zip(("large", "small"), gaps, strict=True):
        lo, hi = OPEN, spec.pull
        if not 2 * reach(size, hi, spec) < gap < 2 * reach(size, lo, spec):
            raise ValueError(f"Test gap {gap:g} mm outside the {size} pair's travel")
        for _ in range(32):
            mid = (lo + hi) / 2
            if 2 * reach(size, mid, spec) > gap:
                lo = mid
            else:
                hi = mid
        stops.append((lo + hi) / 2)
    return tuple(stops)


@lru_cache(None)
def link(spec=None):
    pitch = link_pitch(spec)
    # The deep end counterbore sinks the head of the upper pin clear of
    # the next lobe. The opposite end has room for an external head.
    web = union([slot(0, 0, pitch, 6.6), circle(11.2, 0, pitch), circle(10.6)])
    web = web.buffer(5).buffer(-5) - slot(0, 11, pitch - 11, 2.6)
    blank = rounded_plate(web, LINK, 0.58, 0.55)
    eyes = union([circle(5.5), circle(5.5, 0, pitch)])
    return blank - prism(eyes, LINK + 0.2, -0.1) - prism(circle(8.6, 0, pitch), 2.2, LINK - 2.0)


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
def frame(split, filler=False, rear=False, spec=None):
    if not split:
        if filler:
            return prism(thumb_core(), 11.6)
        blank = rounded_plate(stem_outline(False), LINK, 1.55)
        holes = circle(8.6) | slot(0, -OPEN - 0.3, -PULL - TRACK + 0.3, 6.6)
        return (
            blank
            - prism(holes, LINK + 0.2, -0.1)
            - prism(lettering(False, rear), 0.8, LINK - 0.6)
            - prism(trim(), 0.6, LINK - 0.4)
        )
    # The two cheeks fork into the thumb press. The spacer ends just below
    # the slider cavity so both moving guides remain captive.
    profile = toytem.press_ext()
    bores = circle(8.6) | circle(HOLE, 0, -SPLIT_BOSS)
    window = toytem.outer_window()
    if filler:
        cavity = rounded(-5.9, -107.4, 5.9, -57.6, 5.6)
        return prism(
            (profile & box(-24, -109.5, 24, 9))
            - circle(8.6)
            - circle(HOLE, 0, -SPLIT_BOSS)
            - cavity
            - window,
            5.6,
        )
    h = 3.6
    blank = rounded_plate(profile - toytem.press_gap(), h, 1.14)
    if not rear:
        blank -= prism(toytem.marking(), 0.85, h - 0.6)
    limit = PULL if spec is None else spec.pull
    bores |= slot(0, -OPEN - 0.3, -limit - TRACK + 0.3, 6.6)
    # Taper the upper window toward the outer face.
    cutter = prism(window, h + 2, -1)
    for j in range(1, 6):
        dh = 0.8 * j / 6
        cutter += prism(window.buffer(0.8 - sqrt(0.8**2 - dh**2)), 0.9, h - 0.8 + dh)
    return blank - prism(bores, h + 0.2, -0.1) - cutter - prism(toytem.ribbing(), 0.55, h - 0.4)


@lru_cache(None)
def side_eye():
    # Local X runs across the thickness of the assembled frame.
    hole = rounded(-6, -156, 6, -139, 5.98)
    key = rounded(-3.05, -134.68, 3.05, -129.47, 0.65)
    return rounded_plate(toytem.eye_outline() - hole, 4.8, 0.97, 1.85) - prism(key, 3.1, 1.9)


@lru_cache(None)
def trigger(split):
    if split:
        blank = rounded_plate(toytem.short_outline(), PLATE, 1.9, 0)
        holes = [circle(HOLE, s * x) for x in (EYE_X, *toytem.PEG_X) for s in (1, -1)]
        holes.extend([circle(HOLE), circle(HOLE, 0, -TRACK)])
        return blank - prism(union(holes), PLATE + 0.2, -0.1)
    blank = rounded_plate(trigger_outline(), CORE, 2.3, 2.3)
    holes = [circle(HOLE, side * EYE_X) for side in SIDES]
    holes.extend([circle(6.3), circle(6.3, 0, -TRACK)])
    return blank - prism(union(holes), CORE + 0.2, -0.1)


@lru_cache(None)
def finger_height(split):
    """Tangent center of a 20 mm fingertip on the actual faceted saddle.

    The loft uses a small polygon simplification. Find contact with the
    exported rim instead of assuming a perfectly horizontal resting face.
    """
    shape = Polygon()
    for path in trigger(split).project().to_polygons():
        shape = shape.symmetric_difference(Polygon(path))
    x = toytem.FINGER_X if split else GRIP_X
    lo, hi = GRIP_Y, GRIP_Y + 12
    for _ in range(36):
        mid = (lo + hi) / 2
        if shape.distance(Point(x, mid)) < 10:
            lo = mid
        else:
            hi = mid
    assert abs(hi - GRIP_Y - 10) < 0.008
    return hi


@lru_cache(None)
def pad():
    end = (toytem.short_outline() & box(20.2, -9, 47, 10)).buffer(-2.4).buffer(2.4)
    blank = rounded_plate(end, 6, 0, 1.8)
    for x in toytem.PEG_X:
        blank += post(3, 3.8, 6).translate((x, 0, 0))
    return blank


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


def build(split, front=OPEN, back=None, returns=None, spec=None):
    """Optional bands illustrate the assembly and stay off the print bed."""
    if spec is not None and not split:
        raise ValueError("Numbered heads only fit Toytem")
    if returns not in (None, "bands"):
        raise ValueError("Choose bands or omit the returns.")
    back = front if back is None else back
    assert split or back == front
    parts = []

    palette = filament_palette(spec)

    def add(name, solid, color, matrix, group):
        if split:
            color = palette[toytem_filament(name, spec)]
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
        color = WHITE if split else BLUE
        size = ("large" if face == 1 else "small") if split else "narrow"
        a = angle_at(dist, spec)
        fx, fy = crank(a, spec)
        tilt = degrees(atan2(EYE_X - fx, dist + fy))
        zlink = 12.4 if split else 5.8

        def at(z, x=0, y=0, turn=0, flip=1, hand=1, face=face):
            return pose(x, y, face * z, turn, face * flip, hand)

        def moving(name, solid, hue, where, label=label, group=group):
            add(label + name, solid, hue, where, group)

        # Mirror the back frame in X too, so its marking is readable.
        fixed(
            label + "cheek",
            frame(split, rear=face < 0, spec=spec),
            INK,
            at(2.8 if split else 5.8, hand=face),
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
            moving("inner", lobe(size, PLATE, spec), color, at(6.8, turn=a, hand=-1))
            moving("bar", trigger(True), INK, at(6.8, y=-dist))
            fixed(label + "hub spacer", tube(12.0, 5.2, 8.6), RAIL, at(12.2))
            for side in SIDES:
                moving("pad " + str(side), pad(), color, at(0.8, y=-dist, hand=side))
            for suffix, dy in [("top", 0), ("bottom", TRACK)]:
                moving("slider " + suffix, slide_pin(dy == 0), PIN, at(0.8, y=-dist - dy))
        else:
            moving("guide seat", tube(CAP, 7.6, HOLE), RAIL, at(11, y=-dist))
            moving("guide cap", eyelet(), PIN, at(12.8, y=-dist - TRACK, flip=-1))
        moving("outer", lobe(size, PLATE, spec), color, at(zlink + LINK + 0.4, turn=a))
        button = split_button(False) if split else keeper(11.8)
        if split and face == 1:
            button -= prism(toytem.icon(), 0.6, -0.1)
        moving(
            "bar button", button, color, at(16.8 if split else seat + SEAT + 2, y=-dist, flip=-1)
        )
        for side in SIDES:
            suffix = " left" if side < 0 else " right"
            # Upper recess always faces AWAY from the lobe it operates.
            start = zlink if side < 0 else zlink + LINK
            moving(
                "link" + suffix, link(spec), RAIL, at(start, side * EYE_X, -dist, tilt, -side, side)
            )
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
    if split:
        fixed("Press bridge", prism(toytem.bridge(), 5.6), BLACK, pose(z=-2.8))
        for side in (-1, 1):
            fixed("Side eye " + str(side), side_eye(), BLACK, toytem.side_pose(side))
    return parts
