"""MildCountry V2 hardware study. Nominal tabletop toy geometry in mm.

The original V2 family supplies the motion, lobe profiles, paint and cord lanes.
Local print Z is upward. Hardware is schematic with a smooth thread envelope.
"""

import sys
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cams.MildcountryV2.src import model as m
from shared.cams.model import Item, circle, pose, post, prism, rounded_plate

ZINC = "#8D979F"
GRAPHITE = "#383B41"
ALLOY = "#B1BAC2"
PILOT = 1.2
# Standard #6-32 machine screws. All lengths below the head, in mm.
INCH = 25.4
THREAD = 0.138 * INCH
PITCH = INCH / 32
CLEAR = 4.0
HEAD_D = 6.86
HEAD_H = 2.47
HEAD_BORE = 7.5
NUT_AF = 5 * INCH / 16
NUT_H = 2.90
TRAP_AF = 8.4
SHANK = 3 * INCH

# Preserve the stack. The left fork has a shallow head seat and the right
# a deeper nut pocket so the 3-inch screw ends inside a symmetric 80 mm head.
CAP = 9.0
HEAD_DEPTH = 3.2
NUT_DEPTH = 6.2
LEFT_SEAT = -(m.END + CAP - HEAD_DEPTH)
RIGHT_SEAT = m.END + CAP - NUT_DEPTH
FORK_TIP = m.WIDTH / 2 - PILOT
HALF = m.HALF
SIDE = m.WIDTH / 2
# Integral snap arms. The stem prints flat along world Z/Y, so the fingers
# bend within layers. Local y=0 is the upper trigger stop. All three stems
# have the same socket and clip geometry above that plane.
CLIP_DEPTH = 6.0
ARM = 3.55  # outside half width
GAP = 1.80  # half width of the split
ROOT_Y = 3.6
LATCH = 22.4
PAD = 4.90
RAMP = 27.6
TIP = 30.8
SOCKET = 3.80
WINDOW = 22.1
RELEASE = 1.30  # displacement per shoulder, includes running clearance


def top(spec):
    return -spec.rest + 7.6


def bottom(spec):
    return -spec.pull(1) - 7.0


def hexagon(af, h, z=0):
    r = af / (3**0.5)
    return prism(
        Polygon([(r * cos(i * pi / 3), r * sin(i * pi / 3)) for i in range(6)]), h, z
    )


def turn(vertices):
    return md.Manifold.revolve(md.CrossSection([np.asarray(vertices, dtype=float)]), 64)


@lru_cache(None)
def screw(length):
    # Pan heads with a schematic Quadrex drive. The shank
    # represents the major thread diameter, including the threaded section.
    r = THREAD / 2
    h = HEAD_D / 2
    rim = [
        (h - 0.1, 0),
        (h, 0.1),
        (h - 0.08, 1.52),
        (h - 0.4, 1.99),
        (h - 1.18, 2.32),
        (1.25, HEAD_H),
        (0, HEAD_H),
    ]
    blank = turn([(0, -length), (r - 0.22, -length), (r, -length + 0.22), (r, 0), *rim])
    drive = (
        box(-0.95, -0.95, 0.95, 0.95)
        | box(-2.2, -0.36, 2.2, 0.36)
        | box(-0.36, -2.2, 0.36, 2.2)
    )
    return blank - prism(drive, 2.2, 0.65)


@lru_cache(None)
def nut():
    blank = hexagon(NUT_AF, NUT_H) - post(THREAD + 0.04, NUT_H + 0.2, -0.1)
    return blank ^ turn(
        [
            (0, 0),
            (3.86, 0),
            (4.65, 0.38),
            (4.65, NUT_H - 0.38),
            (3.86, NUT_H),
            (0, NUT_H),
        ]
    )


def pocket_roof(profile):
    """Two 0.2 mm bridge layers at a downward-facing pocket, as on Toytem."""
    first = md.Manifold.cube((11, CLEAR, 0.25), True).translate((0, 0, 0.075))
    square = md.Manifold.cube((CLEAR, CLEAR, 0.45), True).translate((0, 0, 0.175))
    return (first ^ profile) + square


def flex(y, squeeze):
    """Kinematic approximation for clearance checks, not material simulation."""
    t = max(0, (y - ROOT_Y) / (LATCH - ROOT_Y))
    return squeeze * (t * t * (3 - t) / 2 if t < 1 else 1 + 1.5 * (t - 1))


def clip_profile(squeeze=0):
    """Stem-bed outline. Two square catches and tapering lead-ins.

    The rounded bottom of the split joins both fingers to a solid root.
    Relieve the inner edges near the nose so the squeezed tips don't meet.
    """
    outer = [
        (ARM, -2.0),
        (ARM, ROOT_Y),
        (ARM, LATCH),
        (PAD - 0.12, LATCH),
        (PAD, LATCH + 0.12),
        (PAD, RAMP),
        (3.40, TIP),
        (2.48, TIP),
        (GAP, LATCH),
        (GAP, ROOT_Y),
    ]
    edge = []
    for i, (x, y) in enumerate(outer):
        if i and squeeze:
            a, b = outer[i - 1]
            for f in np.linspace(0, 1, int(abs(y - b)) + 1)[1:-1]:
                yy = b + f * (y - b)
                edge.append((a + f * (x - a) - flex(yy, squeeze), yy))
        edge.append((x - flex(y, squeeze), y))
    root = [(GAP * cos(t), ROOT_Y - GAP * sin(t)) for t in np.linspace(0, pi, 41)[1:-1]]
    return Polygon(edge + root + [(-x, y) for x, y in edge[::-1]])


def clip(spec, squeeze=0):
    return prism(clip_profile(squeeze), CLIP_DEPTH).translate((0, top(spec), 0))


def stem(spec, squeeze=0):
    """Single stem with a full-width shoulder seating against the bridge."""
    y = top(spec)
    b = bottom(spec)
    # Keep the low portion of the existing stem in its bed coordinates.
    old = m.spine(spec, include_toy=False) ^ prism(box(-30, -250, 30, b - 9), 12, -0.5)
    shoulder = m.symmetric(
        [
            (0, y),
            (SIDE, y),
            (SIDE, b),
            (7.7, b),
            (7.7, b - 1.8),
            (SIDE, b - 8),
            (SIDE, b - 12),
            (0, b - 12),
        ]
    )
    rail = rounded_plate(shoulder, m.WIDTH, 0.72, 0.72)
    # Restore the full first section of lettering in the overlap.
    letters = m.marks(spec)[0]
    rail -= prism(letters, 1, m.WIDTH - 0.8)
    return old + rail + clip(spec, squeeze)


def bridge(spec):
    y = top(spec)
    # Socket opens down the stem axis. Two side windows expose the catches.
    p = m.stroke([(-HALF, 0), (HALF, 0)], 5.95)
    p |= m.symmetric(
        [(0, 0), (9.8, 0), (7.6, -9), (7.35, y + 20), (7.45, y + 2), (7.45, y), (0, y)]
    )
    p = p.buffer(1.35).buffer(-1.35)
    body = rounded_plate(p, m.WIDTH, 0.65, 0.45)
    # A short roof spans the 6.6 mm socket. The windows go through the
    # entire print and leave a flat ledge at y+WINDOW on each side.
    x0, x1 = SIDE - CLIP_DEPTH - 0.30, SIDE + 0.30
    body -= prism(box(x0, y - 1, x1, y + TIP - 1.0), 2 * SOCKET, SIDE - SOCKET)
    window = m.soften(box(x0 - 0.55, y + WINDOW, x1 + 0.55, y + TIP + 0.75), 0.52)
    body -= prism(window, m.WIDTH + 1, -0.5)
    hole = post(CLEAR, 13, -1)
    for x in (-HALF, HALF):
        low = post(5.94, PILOT + 0.1, -0.1)
        low += pocket_roof(post(5.94, 0.6, -0.1)).translate((0, 0, PILOT))
        body -= (hole + low + post(5.94, PILOT + 0.1, m.WIDTH - PILOT)).translate(
            (x, 0, 0)
        )
    return body


# Pair of through ports at either end of a loop. A rounded bridge between them
# carries the pull, even if a formed tube is smaller than the port diameter.
WIRE = 0.61
LEVEL = (m.INSIDE + m.OUTSIDE) / 2
PAIR = 2.18
PORT = 1.6
ARCH = 1.85
HEAD_TURN = 3.4
WING_TURN = 3.5
PAIR_ANGLE = 20
UPPER = 16
LOWER = 12
STRANDS = 0.63
TAIL = 1.0
TUBE = (1.8, 1.3, 2.0)  # nominal OD, ID and length of a plain Beadalon #2
ENVELOPE = (2.4, 2.6)  # assumed maximum formed diameter and length for clearance checks


@lru_cache(None)
def ports(turn):
    """Subtractive tool. Wire enters at Z=0, U-turn is on the far face."""
    cutter = prism(m.stroke([(-PAIR, 0), (PAIR, 0)], PORT / 2), 6, turn)
    # Preserve the cylindrical crown underneath the turn.
    crown = (
        post(2 * (PAIR - PORT / 2), 6, -3).rotate((90, 0, 0)).translate((0, 0, turn))
    )
    cutter -= crown
    for sign in (-1, 1):
        bore = post(PORT, turn + 1.2, -1)
        lead = md.Manifold.cylinder(1.0, 1.55, PORT / 2, 56).translate((0, 0, -0.32))
        cutter += (bore + lead).translate((sign * PAIR, 0, 0))
    return cutter


def lobe_tool(spec):
    # Local X follows the pair. Y is the transverse groove width.
    return pose(*m.polar(spec.eye, spec.angle), a=PAIR_ANGLE)


def wing_tool(side, h):
    # In trigger bed coordinates Z points toward the front, Y toward the head.
    # Along each lane the two through ports are spread left/right.
    return np.array(
        [
            [side, 0, 0, side * LEVEL],
            [0, 0, -1, 0],
            [0, 1, 0, m.TRIGGER - h * m.EYE_X],
            [0, 0, 0, 1.0],
        ]
    )


@lru_cache(None)
def trigger():
    # A closed square runner with a continuous, seamless show surface.
    profile = m.trigger_profile() | box(-7.8, -7, 7.8, -4)
    shell = rounded_plate(profile, 2 * m.TRIGGER, 0.8, 0.55)
    shell -= prism(box(-5.5, -11, 5.5, 11), 11, m.TRIGGER - 5.5)
    for side in (-1, 1):
        for h in (-1, 1):
            shell -= ports(WING_TURN).transform(wing_tool(side, h)[:3])
        for z, y in [(23.5, 0.27), (26.5, 0.86), (29.5, 2.12)]:
            shell -= post(1.6, 19, -0.5).translate((side * z, y, 0))
    return shell


@lru_cache(None)
def fork(side):
    # Print the cap on its outer face, both journals growing vertically.
    p = m.stroke([(-HALF, 0), (HALF, 0)], 6.2) - circle(2.4)
    body = rounded_plate(p, CAP, 0.35, 0.55)
    h = m.END - FORK_TIP
    depth = HEAD_DEPTH if side == -1 else NUT_DEPTH
    pocket = post if side == -1 else hexagon
    width = HEAD_BORE if side == -1 else TRAP_AF
    recess = pocket(width, depth + 0.1, -0.1)
    roof = pocket_roof(pocket(width, 0.6, -0.1))
    for x in (-HALF, HALF):
        tube = post(m.AXLE, h, CAP)
        bore = post(CLEAR, CAP + h + 1, -0.5)
        body += tube.translate((x, 0, 0))
        body -= (bore + recess + roof.translate((0, 0, depth))).translate((x, 0, 0))
    return body


@lru_cache(None)
def spacer():
    rings = circle(8.8, -HALF) | circle(8.8, HALF)
    web = box(-HALF, -1.6, HALF, 1.6)
    profile = (rings | web).buffer(1.2).buffer(-1.2)
    return prism(profile - circle(6.1, -HALF) - circle(6.1, HALF), m.GAP)


@lru_cache(None)
def lobe(spec):
    # Widen just the root below the nominal ring. Retain the working diameter.
    root = md.Manifold.cylinder(0.50, 2.67, 2.1, 64)
    # Fill the former eye and knot counterbore, then form a new wire saddle.
    plug = post(5.05, m.LAYER).translate((*m.polar(spec.eye, spec.angle), 0))
    solid = m.lobe(spec) + plug + root.translate((*m.STUD, m.LAYER))
    return solid - ports(HEAD_TURN).transform(lobe_tool(spec)[:3])


def axes_matrix(x, y, z, p):
    result = np.eye(4)
    result[:3, :] = np.column_stack([x, y, z, p])
    return result


def arc(centre, lateral, inward, r=ARCH):
    # From the positive leg, over the rounded saddle to the negative leg.
    return [
        centre + r * (cos(t) * lateral + sin(t) * inward)
        for t in np.linspace(0, pi, 29)
    ]


def upper_leg(point, normal, end):
    """Travel into the lobe from a barrel through a quarter turn in the gap."""
    delta = end - point
    rise = np.dot(delta, normal)
    direction = delta - rise * normal
    direction /= np.linalg.norm(direction)
    return [
        point + rise * ((1 - cos(t)) * direction + sin(t) * normal)
        for t in np.linspace(0, pi / 2, 17)
    ]


def wire_path(spec, t, side, h, frames):
    """One uncut wire from upper tag through both double-back loops to lower tag.

    The first end turns around the lobe bridge. The long central pass stays
    on the design chord. Both tag ends extend past the respective crimp.
    """
    z = np.array([0.0, 0.0, side])
    x, y = spec.anchor(t)
    eye = np.array([h * x, y, side * LEVEL])
    wing = np.array([h * m.EYE_X, -spec.pull(t), side * LEVEL])
    down = (wing - eye) / spec.length
    across = np.array([-h * down[1], h * down[0], 0])
    u = eye + UPPER * down
    d = wing - LOWER * down
    up_mat = axes_matrix(across, np.cross(down, across), down, u + STRANDS / 2 * across)
    low_mat = axes_matrix(z, np.cross(down, z), down, d + STRANDS / 2 * z)
    if frames:
        return up_mat, low_mat
    # The outside pair axis rotates with the lobe. The centre strand heads
    # down to the wing while its mate turns back inside the same tube.
    dx, dy = m.polar(1, PAIR_ANGLE - spec.sweep * t)
    axis = np.array([h * dx, dy, 0.0])
    normal = -h * z
    face = eye - normal * (m.OUTSIDE - m.INSIDE) / 2
    crown = face - normal * HEAD_TURN
    a, b = TUBE[2] / 2, TUBE[2] / 2 + TAIL
    up_tag = u + STRANDS * across
    low_tag = d + STRANDS * z
    top_loop = arc(crown, axis, -normal)
    bot_loop = arc(wing + np.array([0, -WING_TURN, 0]), -z, np.array([0, -1, 0]))
    return np.array(
        [
            up_tag + b * down,
            up_tag - a * down,
            *upper_leg(face + ARCH * axis, normal, up_tag - a * down)[::-1],
            *top_loop,
            *upper_leg(face - ARCH * axis, normal, u - a * down),
            u - a * down,
            u + a * down,
            d - a * down,
            d + a * down,
            wing - ARCH * z,
            *bot_loop,
            wing + ARCH * z,
            low_tag + a * down,
            low_tag - b * down,
        ]
    )


def wire_sets(size, t, frames=False):
    for side, name in m.SIDES:
        for h, which in ((-1, "inner"), (1, "outer")):
            yield name + " " + which, wire_path(m.SIZES[size], t, side, h, frames)


def lines(size, t):
    # Keep route identifiers stable for existing viewer bookmarks.
    return [
        (name + " cord", "#B9C0C7", WIRE, path.tolist())
        for name, path in wire_sets(size, t)
    ] + [path for path in m.lines(size, t) if path[0].endswith(" return")]


def tube_frames(size, t):
    for name, pair in wire_sets(size, t, True):
        for end, mat in zip(("upper", "lower"), pair, strict=True):
            yield name + " " + end + " crimp", mat


@lru_cache(None)
def build(size):
    spec = m.SIZES[size]
    parts = [
        Item("Stem", stem(spec), m.front(SIDE), m.BLACK, "fixed"),
        Item("Head bridge", bridge(spec), pose(z=-SIDE), GRAPHITE, "fixed"),
        Item("Trigger", trigger(), m.front(m.TRIGGER, -spec.rest), m.BLACK, "slider"),
    ]
    for s, name in m.SIDES:
        parts.extend(
            [
                Item(
                    name + " inner lobe",
                    lobe(spec),
                    pose(HALF, 0, s * m.INSIDE, side=-s, mirror=-1),
                    m.BLACK,
                    "inner",
                ),
                Item(
                    name + " spacer",
                    spacer(),
                    pose(z=s * (m.INSIDE + m.PLAY), side=s),
                    ALLOY,
                    "fixed",
                ),
                Item(
                    name + " outer lobe",
                    lobe(spec),
                    pose(-HALF, 0, s * m.OUTSIDE, side=s),
                    m.PALETTE[spec.accent],
                    "outer",
                ),
                Item(
                    name + " fork",
                    fork(s),
                    pose(z=s * (m.END + CAP), side=-s),
                    ALLOY,
                    "fixed",
                ),
            ]
        )
    axes = [("Axle A", -HALF), ("Axle B", HALF)]
    for n, x in axes:
        parts.append(
            Item(
                n + " screw",
                screw(SHANK),
                pose(x, 0, LEFT_SEAT, side=-1),
                ZINC,
                "fixed",
            )
        )
    for n, x in axes:
        parts.append(Item(n + " nut", nut(), pose(x, 0, RIGHT_SEAT), ZINC, "fixed"))
    tube = post(TUBE[0], TUBE[2], -TUBE[2] / 2, hole=TUBE[1])
    for name, mat in tube_frames(size, 0):
        parts.append(Item(name, tube, mat, "#B9C1CA", "crimp"))
    return parts


def transforms(size, t):
    spec = m.SIZES[size]
    motions = {"fixed": pose(), "slider": pose(y=spec.rest - spec.pull(t))}
    for h, group in ((-1, "inner"), (1, "outer")):
        motions[group] = pose(x=-h * HALF, a=-h * t * spec.sweep) @ pose(x=h * HALF)
    barrels = dict(tube_frames(size, t))
    return [
        barrels[p.name] if p.group == "crimp" else motions[p.group] @ p.matrix
        for p in build(size)
    ]


BLANK = 180.0


def cable_marks(size=2):
    """Centres of both passes through the two tubes along a straight blank.

    Use the open pose. Embed these on a disposable trial gauge and pair
    the first two and last two marks. Leave room for tails during crimping.
    """
    _, path = next(wire_sets(size, 0))
    distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    # The central straight span runs between the two bridge lead-ins.
    ia, ib = np.flatnonzero(
        np.isclose(np.linalg.norm(np.diff(path, axis=0), axis=1), TUBE[2])
    )
    lead = TAIL + TUBE[2] / 2
    return (BLANK - distances[-1]) / 2 + np.array(
        [
            lead,
            distances[ia] + TUBE[2] / 2,
            distances[ib] + TUBE[2] / 2,
            distances[-1] - lead,
        ]
    )
