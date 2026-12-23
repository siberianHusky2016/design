"""MildCountry V2 tabletop model, millimetres. No climbing or load support.

Axles point along Z, Y points up. Look from -X to see the stem marking.
Each printed part has a bed-flat solid and a separate local-to-world transform.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, exp, hypot, pi, radians, sin, sqrt

import manifold3d as md
import numpy as np
from shapely import affinity as af
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union as union

from shared.cams.contours import GLYPHS, bezier, rounded_plate, symmetric
from shared.cams.model import Item, circle, pose, post, prism, slot

BLACK = "#282A2E"
SILVER = "#BBC3CB"
PALETTE = {"Black": BLACK, "Silver": SILVER, "Red": "#D52E43", "Gold": "#F5AC15", "Blue": "#008DC9"}
HALF = 7.3  # half the axle pitch
AXLE = 5.6
BORE = 6.2
FIXED = 5.9
WIDTH = 10.4  # square rail and central bridge
LAYER = 6.0  # lobe thickness
GAP = 5.0  # separating washer
BOSS = 4.0  # integral return-side standoff
PLAY = 0.2  # four such allowances in each stack
INSIDE = WIDTH / 2 + BOSS + PLAY + LAYER
OUTSIDE = INSIDE + GAP + 2 * PLAY
END = OUTSIDE + LAYER + BOSS + PLAY
CAP = 3.2
FULL = 2 * (END + CAP + 0.4)
STUD = (13 * cos(pi / 4), -13 * sin(pi / 4))
EYE_X = 5.0
PIN = 4.0
SLOT = 4.6
TRIGGER = 8.6  # thickness of one half
DEPTH = 7.6  # rear guide depth, leaving a 2.8 mm face
PIN_LENGTH = 10.2  # insert flush with the rear trigger surface
CORD = 0.8
SIDES = ((-1, "Left"), (1, "Right"))


def polar(r, degrees):
    a = radians(degrees)
    return r * cos(a), r * sin(a)


def lane(h):
    # Inboard lobe exits toward the outside, outboard exits toward the inside.
    return OUTSIDE - 0.65 if h == 1 else INSIDE + 0.65


@dataclass(frozen=True)
class Design:
    size: int
    accent: str
    radius: float
    grooves: int
    eye: float
    angle: float
    sweep: float
    rest: float

    def anchor(self, t):
        x, y = polar(self.eye, self.angle - t * self.sweep)
        return x - HALF, y

    @property
    def length(self):
        x, y = self.anchor(0)
        return hypot(x - EYE_X, y + self.rest)

    def pull(self, t):
        x, y = self.anchor(t)
        return sqrt(self.length**2 - (x - EYE_X) ** 2) - y

    @property
    def travel(self):
        return self.pull(1) - self.rest

    @property
    def saddle(self):
        return self.pull(1) + 67.0


SIZES = {
    1: Design(1, "Red", 32.65, 16, 23.5, 19, 52, 56),
    2: Design(2, "Gold", 39.05, 19, 25, 24, 56, 62),
    3: Design(3, "Blue", 48.55, 23, 28, 26, 56, 70),
}


def filament(item):
    return next(name for name, color in PALETTE.items() if color == item.color)


def stroke(points, radius):
    return LineString(points).buffer(radius, quad_segs=10)


def soften(p, radius):
    return p.buffer(-radius, quad_segs=10).buffer(radius, quad_segs=10)


def front(x=0, y=0, flip=1):
    # Bed XY = (world Z, world Y). Positive bed Z points out of the front.
    return np.array([[0, 0, -flip, x], [0, 1, 0, y], [1, 0, 0, 0], [0, 0, 0, 1.0]])


def race(spec, a):
    return spec.radius * exp(-0.258 * radians(a))


def sector(spec, a, b, inside, inset=0):
    angles = np.linspace(a, b, max(10, int((b - a) * 2)))
    return Polygon(
        [polar(race(spec, t) - inset, t) for t in angles] + [polar(inside, t) for t in angles[::-1]]
    )


@lru_cache(None)
def outline(spec):
    # The tab carries the return stud below the pivot line. Its own radius
    # stays fixed across the family, independent of the tread envelope.
    hub = union([circle(14.6), circle(9.2, *STUD), circle(6, 20, -2.4)]).convex_hull
    rim = sector(spec, -8, 108, 1)
    body = soften((rim | hub).buffer(1.3).buffer(-1.3), 1.1)
    for a in np.linspace(-3.8, 103.5, spec.grooves):
        body -= circle(2.05, *polar(race(spec, a) + 0.12, a))
    # Positive slot travel is expressed in the rotating lobe frame.
    relief = stroke([polar(2 * HALF, a) for a in np.linspace(-3, spec.sweep + 3, 80)], 3.55)
    body -= relief | circle(BORE)
    cuts = [(0, spec.angle - 10, 20.2), (spec.angle + 10, 50, 20.2), (57, 75, 20.2), (83, 100, 12.0)]
    if spec.size == 1:
        cuts = [(-1, 9, 20.2), (29, 45, 20.2), (75, 99, 12.4)]
    for a, b, inner in cuts:
        body -= soften(sector(spec, a, b, inner, 4.35), 1.05)
    body -= circle(1.8, *polar(spec.eye, spec.angle))
    assert body.is_valid and body.geom_type == "Polygon"
    return body


@lru_cache(None)
def lobe(spec):
    plate = prism(outline(spec), LAYER)
    x, y = polar(spec.eye, spec.angle)
    # The stopper knot sits below the return face. The pull line exits
    # through a flared mouth on the opposite side, between the two lobes.
    plate -= post(4.8, 2.4, LAYER - 2.2).translate((x, y, 0))
    mouth = md.Manifold.cylinder(0.85, 1.75, 0.9, 40).translate((x, y, -0.05))
    plate -= mouth
    boss = post(8.4, BOSS, LAYER, hole=BORE)
    # A 45-degree retaining lip can be printed on the upward stud.
    peg = post(4.2, 2.25)
    peg += md.Manifold.cylinder(1.0, 2.1, 3.1, 48).translate((0, 0, 2.25))
    peg += post(6.2, 0.55, 3.25)
    return plate + boss + peg.translate((*STUD, LAYER))


def bridge_profile():
    # The tongue is centered and bonded in the U. Both axle seats are through.
    bridge = stroke([(-HALF, 0), (HALF, 0)], 5.95) | box(-8.8, -17, 8.8, 0)
    bridge = soften(bridge.buffer(1).buffer(-1), 1.0)
    bridge -= box(-5.4, -19, 5.4, -5.6)
    return bridge - circle(FIXED, HALF) - circle(FIXED, -HALF)


def end_plate():
    p = stroke([(-HALF, 0), (HALF, 0)], 5.35)
    p -= stroke([(-1.2, 0), (1.2, 0)], 1.75)
    for x in (-HALF, HALF):
        p -= circle(FIXED, x)
    solid = rounded_plate(p, CAP, 0.48, 0.24)
    for x in (-HALF, HALF):
        solid -= post(8.55, 0.7, CAP - 0.6, hole=7.1).translate((x, 0, 0))
    return solid


def label(text, step, width, height, stroke_width):
    paths = []
    for i, ch in enumerate(text):
        offset = (i - (len(text) - 1) / 2) * step
        for run in GLYPHS[ch]:
            pts = [
                (offset + (int(x) / 9 - 0.5) * width, (int(y) / 9 - 0.5) * height)
                for x, y in zip(run[::2], run[1::2])
            ]
            paths.append(stroke(pts, stroke_width / 2))
    return union(paths)


def marks(spec):
    number_paths = {
        1: [[(-2.3, 2.6), (0.5, 4.7), (0.5, -4.7)], [(-2.4, -4.7), (3, -4.7)]],
        2: [
            [
                (-2.8, 2.5),
                (-2, 4),
                (-0.8, 4.6),
                (1.1, 4.6),
                (2.6, 3.5),
                (2.7, 1.5),
                (2.1, 0.2),
                (-2.9, -4.6),
                (3, -4.6),
            ]
        ],
        3: [
            [(-2.7, 3.8), (-1, 4.6), (1.3, 4.6), (2.8, 3.4), (2.8, 1.5), (1, 0), (-0.5, 0)],
            [(1, 0), (2.9, -1.4), (2.9, -3.3), (1.3, -4.6), (-1, -4.6), (-2.9, -3.5)],
        ],
    }
    number = union([stroke(p, 1.0) for p in number_paths[spec.size]])
    number = af.translate(number, yoff=12.1 - spec.saddle)
    letters = af.rotate(label("MILDCOUNTRY", 3.0, 1.85, 4.0, 0.65), 90, origin=(0, 0))
    letters = af.translate(letters, yoff=-spec.pull(1) - 25.6)
    toy = af.translate(label("TOY", 4.3, 2.66, 3.85, 0.86), yoff=-spec.saddle - 45.9)
    return letters, number, toy


def guide(spec):
    # The runner touches the two semicircular ends. Subtract diametral
    # running clearance so pin-centre travel equals the solved cord stroke.
    slack = (SLOT - PIN) / 2
    return slot(0, -spec.pull(1) + slack, -spec.rest - slack, SLOT)


def stem_outline(spec):
    d = spec.saddle
    p = [(0, -5.6), (5.2, -5.6), (5.2, -18)]
    p.extend(bezier(p[-1], (5.2, -36), (7.2, -spec.rest + 20), (7.2, -spec.rest + 12)))
    p.extend(bezier(p[-1], (7.2, -spec.rest + 10.2), (5.2, -spec.rest + 10.7), (5.2, -spec.rest + 9.3)))
    p.append((5.2, -d + 26))
    p.extend(bezier(p[-1], (5.2, -d + 17), (14.8, -d + 10), (18.3, -d - 2)))
    p.extend(bezier(p[-1], (22.6, -d - 17), (25.4, -d - 51), (0, -d - 51)))
    opening = af.scale(circle(2), 15.45, 20.15, origin=(0, 0))
    return symmetric(p) - af.translate(opening, yoff=-d - 21.6)


@lru_cache(None)
def spine(spec, *, include_toy=True):
    # Round the grip separately from the slot and retain long, flat rail lands.
    outline = stem_outline(spec)
    foot = soften(outline & box(-26, -230, 26, -spec.saddle + 29), 2.0)
    upper = outline & box(-11, -spec.saddle + 27, 11, 0)
    solid = rounded_plate(foot, WIDTH, 1.85, 1.85) + rounded_plate(upper, WIDTH, 0.72, 0.72)
    # The bed-facing track bridges 4.6 mm, keeping the front unbroken.
    solid -= prism(guide(spec), DEPTH + 0.5, -0.5)
    letters, number, toy = marks(spec)
    solid -= prism((letters | toy) if include_toy else letters, 1, WIDTH - 0.8)
    solid -= prism(number, 1.6, WIDTH - 1.4)
    # The back also carries a paint well. Mirror it so it reads from +X.
    solid -= prism(af.scale(number, xfact=-1, origin=(0, 0)), 1.6, -0.2)
    shield = soften(symmetric([(0, 22.8), (2.95, 22.8), (8.95, 9.5), (5.4, 3.8), (0, 3.8)]), 1.1)
    groove = af.translate(shield - shield.buffer(-0.92), yoff=-spec.saddle)
    solid -= prism(groove, 0.8, WIDTH - 0.6)
    return solid


def trigger_profile():
    pts = [(0, 7.6), (5.9, 7.6)]
    pts.extend(bezier(pts[-1], (10, 7.6), (11.8, 0), (14.9, 0)))
    pts.append((21.6, 0))
    pts.extend(bezier(pts[-1], (29, 0), (31.5, 4.55), (35, 3.55)))
    pts.extend(bezier(pts[-1], (39, 2.35), (34, -6.15), (22.5, -6.15)))
    pts.extend(bezier(pts[-1], (13, -6.15), (10.8, -7), (0, -7)))
    return symmetric(pts)


@lru_cache(None)
def wing(h):
    # The shell lies on its show face with the open rail channel upward.
    # Two transverse cord bores run all the way through each finger wing.
    shell = rounded_plate(trigger_profile(), TRIGGER, 0, 0.8)
    shell -= prism(box(-5.5, -10, 5.5, 10), 6, TRIGGER - 5.5)
    if h == 1:
        shell -= post(4.3, TRIGGER + 1, -0.5)
    for side in (-1, 1):
        hole = post(2.2, 15).rotate((-90, 0, 0))
        shell -= hole.translate((lane(h) * side, -10, TRIGGER - EYE_X))
        # Small scallops interrupt the upper surface of each finger tip.
        for z, y in [(23.5, 0.27), (26.5, 0.86), (29.5, 2.12)]:
            shell -= post(1.6, TRIGGER + 1, -0.5).translate((side * z, y, 0))
    return shell


def slider(spec):
    return [
        Item("Trigger front", wing(-1), front(-TRIGGER, -spec.rest, -1), BLACK, "slider"),
        Item("Trigger back", wing(1), front(TRIGGER, -spec.rest), BLACK, "slider"),
        Item("Stop pin", post(PIN, PIN_LENGTH), front(TRIGGER, -spec.rest), SILVER, "slider"),
    ]


@lru_cache(None)
def build(size):
    spec = SIZES[size]
    parts = [
        Item("Stem", spine(spec), front(WIDTH / 2), BLACK, "fixed"),
        Item("Head bridge", prism(bridge_profile(), WIDTH), pose(z=-WIDTH / 2), SILVER, "fixed"),
        *slider(spec),
    ]
    shaft = post(AXLE, FULL, hole=2.6)
    for name, x in (("A", -HALF), ("B", HALF)):
        parts.append(Item("Axle " + name, shaft, pose(x=x, z=-FULL / 2), SILVER, "fixed"))
    washer = post(8.8, GAP, hole=6.1)
    cap = end_plate()
    for s, name in SIDES:
        prefix = name + " "
        parts.append(
            Item(
                prefix + "inner lobe",
                lobe(spec),
                pose(HALF, 0, s * INSIDE, side=-s, mirror=-1),
                BLACK,
                "inner",
            )
        )
        for tag, x in (("A", -HALF), ("B", HALF)):
            parts.append(
                Item(
                    prefix + "spacer " + tag,
                    washer,
                    pose(x, 0, s * (INSIDE + PLAY), side=s),
                    SILVER,
                    "fixed",
                )
            )
        parts.append(
            Item(
                prefix + "outer lobe",
                lobe(spec),
                pose(-HALF, 0, s * OUTSIDE, side=s),
                PALETTE[spec.accent],
                "outer",
            )
        )
        parts.append(Item(prefix + "end plate", cap, pose(z=s * END, side=s), SILVER, "fixed"))
    return parts


def prototype():
    """Reuse the right stack of #2 on shortened shafts for a one-sided trial."""
    parts = []
    for p in build(2):
        if p.name.startswith("Left "):
            continue
        if p.name.startswith("Axle "):
            length = WIDTH / 2 + END + CAP + 0.8
            solid = post(AXLE, length, hole=2.6)
            p = Item(
                "Short " + p.name, solid, pose(p.matrix[0, 3], 0, -WIDTH / 2 - 0.4), SILVER, "fixed"
            )
        parts.append(p)
    return parts


def gauge():
    spec = SIZES[2]
    rail = box(-WIDTH / 2, -spec.pull(1) - 11, WIDTH / 2, -spec.rest + 11)
    short = rounded_plate(rail, WIDTH, 0.72, 0.72) - prism(guide(spec), DEPTH + 0.5, -0.5)
    return [Item("Short guide", short, front(WIDTH / 2), BLACK, "fixed"), *slider(spec)]


def transforms(size, t):
    """Squeeze fraction is linear in lobe angle. Trigger motion follows the cord."""
    spec = SIZES[size]
    move = pose(y=spec.rest - spec.pull(t))
    rotations = {
        k: pose(x=-h * HALF, a=-h * t * spec.sweep) @ pose(x=h * HALF)
        for k, h in (("inner", -1), ("outer", 1))
    }
    rotate = {"slider": move, "fixed": pose(), **rotations}
    return [rotate[p.group] @ p.matrix for p in build(size)]


def band_centres(spec, t):
    # Local coordinates with origin at the lobe pivot, opposing axle at +pitch.
    return polar(13, -45 - spec.sweep * t), (2 * HALF, 0)


def loop_path(spec, t):
    """Outside tangents and contact arcs on the stud and the opposite axle."""
    a, b = band_centres(spec, t)
    r0, r1 = 2.1 + 0.5, AXLE / 2 + 0.5
    distance = hypot(b[0] - a[0], b[1] - a[1])
    mid = atan2(b[1] - a[1], b[0] - a[0])
    half = np.arccos((r0 - r1) / distance)
    points = []
    for center, radius, start, end in [(a, r0, half, 2 * pi - half), (b, r1, -half, half)]:
        for u in np.linspace(start, end, 25):
            points.append((center[0] + radius * cos(mid + u), center[1] + radius * sin(mid + u)))
    return points + points[:1]


def lines(size, t):
    spec = SIZES[size]
    x, y = spec.anchor(t)
    loop = loop_path(spec, t)
    lines_out = []
    for side, name in SIDES:
        for h, face, layer in ((-1, "inner", INSIDE), (1, "outer", OUTSIDE)):
            f = name + " " + face
            z = lane(h) * side
            cord = [
                (h * x, y, side * (layer + h * (LAYER - 2.2))),
                (h * x, y, z),
                (h * EYE_X, -spec.pull(t), z),
                (h * EYE_X, -spec.pull(t) - 7.4, z),
            ]
            lines_out.append((f + " cord", "#9FA9B1", CORD, cord))
            path = [(h * (xx - HALF), yy, side * (layer + h * (LAYER + 1.1))) for xx, yy in loop]
            lines_out.append((f + " return", "#584B3B", 1.0, path))
    return lines_out
