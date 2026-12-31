"""Wide Study 12 heads. Z runs along the screws, +Z toward their heads.

The same PETG half-axle serves both bearings on each side of each screw.
Slide the lobes on from opposite ends before putting that pair on the bridge.
Only the steel screw crosses the bridge. All dimensions in mm.
"""

from functools import lru_cache

import numpy as np
from shapely import affinity
from shapely.geometry import LineString

from design.components.hardware import wire
from design.core.geometry import hexagon, post, prism, turn

from ... import assembly as a
from ... import model as m
from ...fit import cam as stem
from .. import cam as c
from .. import stack
from .specs import BLUE
from .tread import outline

THICK = 5.90
GAP = 3.10
END = 2.40
PLAY = stack.PLAY
BORE = 3.90
PIVOT_D = 6.46
BOSS_D = 7.84
BOSS_FLAT = 3.68
SHOULDER = 3.55
LAND = 3.35
BEVEL = 0.24
LENGTH = 2 * (END + THICK) + GAP
PLANE = stack.BRIDGE + LENGTH / 2
CAP = stack.BRIDGE + LENGTH
FLOOR = stack.head_seat(True) - CAP
CROWN = THICK - (stack.THICK - c.CROWN_DEPTH)
GROOVE = END - stack.SEAT
GROOVES = {-1: stack.BRIDGE + GROOVE, 1: CAP - GROOVE}


@lru_cache(None)
def axle():
    """One reversible double-ended journal with an integral wire-gap shoulder.

    The recessed tracks pass through both the pivot hole and stop slot. Only
    the track at each slot takes an O-ring. The center rib stays in the gap.
    """
    r = stack.AXLE_R
    g = stack.GROOVE_D / 2
    mid = LENGTH / 2
    lip = mid - GAP / 2 + PLAY
    prof = [
        (BORE / 2 + 0.15, 0),
        (r - 0.12, 0),
        (r, 0.16),
        (r, GROOVE - 0.88),
        (g, GROOVE - 0.51),
        (g, GROOVE + 0.51),
        (r, GROOVE + 0.88),
        (r, lip - 0.23),
        (r + 0.19, lip),
        # Keep a flat thrust face against the lobe. The chamfer above it
        # gives the first projecting bead some support from the last one.
        (LAND, lip),
        (SHOULDER, lip + BEVEL),
    ]
    return turn(
        [
            *prof,
            *((x, LENGTH - z) for x, z in reversed(prof)),
            (BORE / 2, LENGTH - 0.15),
            (BORE / 2, 0.15),
        ]
    )


@lru_cache(None)
def lobe(spec=BLUE):
    """Retain the tread and stops. Grow the pivot boss on the stud face."""
    x, y = c.eye(spec, 0)
    dx, dy = c.axis(spec, 0)
    tool = wire.ports(CROWN).transform(
        wire.axes_matrix([dx, dy, 0], [-dy, dx, 0], [0, 0, 1], [x, y, 0])[:3]
    )
    # The original stud and the widened saddle finish at the same relative
    # height above the new face. Preserve the retaining lip exactly.
    stud = c.lobe(spec).trim_by_plane((0, 0, 1), stack.THICK)
    # Clear the root fillet of the shoulder at both slot stops. The opposite
    # face and the rest of the slot retain the original stop angle.
    mouth = affinity.translate(c.pitch_slot(spec).buffer(0.24), xoff=-c.H)
    if spec.straight_ports:
        # Red has less than one bead of wall with the original funnel. Keep
        # both bores straight and limit the slot relief to the actual swept
        # shoulder. The deeper arch and the centerline are unchanged.
        tool = tool.trim_by_plane((0, 0, 1), 0.68)
        for sign in m.SIDES:
            at = c.eye(spec, 0) + sign * wire.PAIR * c.axis(spec, 0)
            tool += post(wire.PORT, 1.0, -0.1).translate([*at, 0])
        mouth = LineString(
            [m.polar(c.P, u) - [c.H, 0] for u in np.linspace(0, spec.sweep, 151)]
        ).buffer(stack.AXLE_R + 0.29, quad_segs=42)
    tool += prism(mouth, 0.36, -0.10)
    boss = post(BOSS_D, END - PLAY + 0.1, THICK - 0.1, hole=PIVOT_D)
    # The returning O-ring approaches within 0.26 degrees of local +X at
    # full pull. Relieve only that land, retaining the full round bore.
    boss = boss.trim_by_plane((-1, 0, 0), -BOSS_FLAT)
    return (
        prism(outline(spec), THICK)
        - tool
        + stud.translate((0, 0, THICK - stack.THICK))
        + boss.translate((-c.H, 0, 0))
    ).simplify(0.0001)


@lru_cache(None)
def cap(nut):
    """Shallow scalloped cap with two counterbores or captive hex pockets."""
    depth = stack.NUT_DEPTH if nut else stack.HEAD_DEPTH
    radius = 5.72 if nut else 4.87
    h = FLOOR + depth
    boss = turn(
        [
            (0, 0),
            (radius, 0),
            (radius, h - 0.65),
            (radius - 0.10, h - 0.26),
            (radius - 0.36, h),
            (0, h),
        ]
    )
    bridge = prism(m.bar([(-c.H, 0), (c.H, 0)], 2.30), FLOOR + 0.48)
    cutter = post(BORE, h + 2, -1) + (
        hexagon(stack.NUT_AF, depth + 1, FLOOR).rotate((0, 0, 30))
        if nut
        else post(stack.HEAD_D, depth + 1, FLOOR)
    )
    for sign in m.SIDES:
        bridge += boss.translate((sign * c.H, 0, 0))
    for sign in m.SIDES:
        bridge -= cutter.translate((sign * c.H, 0, 0))
    return bridge


@lru_cache(None)
def designs(spec=BLUE):
    return {
        "06_right": m.Part(lobe(spec), 2, spec.key),
        "07_left": m.Part(lobe(spec).mirror((1, 0, 0)), 2, spec.key),
        "08_axle": m.Part(axle(), 4, "white"),
        "11_head_cap": m.Part(cap(False), 1, "black"),
        "12_nut_cap": m.Part(cap(True), 1, "black"),
    }


def upper(t, side, sign, play=0.0, spec=BLUE):
    """Move the loop and crimp together and ease the free wire into the guide.

    The original U-turn occupies stations 19:48. Its only extra displacement
    is the depth of the new saddle. Both exposed legs still turn in the same
    3.1 mm gap. The 20 points after the second crimp pass go to the fairlead.
    """
    path, (center, axis) = c.upper(spec, t, side, sign, play)
    shift = side * (PLANE - stack.PLANE)
    path[:67, 2] += shift
    center[2] += shift
    path[19:48, 2] += side * sign * (CROWN - c.CROWN_DEPTH)
    q = np.linspace(0, 1, len(path) - 67)
    drop = -path[67, 1]
    path[67:, 2] = side * (
        PLANE
        + (stem.GUIDE_Z - PLANE) * q**2 * (3 - 2 * q)
        + min(stem.TILT_Z * (stem.ENTRY - drop), 2.75 * (PLANE - stem.GUIDE_Z))
        * q**2
        * (1 - q)
    )
    return path, (center, axis)


@lru_cache(maxsize=2048)
def reach(t, spec=BLUE):
    return float(
        np.linalg.norm(np.diff(upper(t, 1, 1, spec=spec)[0], axis=0), axis=1).sum()
    )


def travel(t, spec=BLUE):
    return reach(0.0, spec) - reach(t, spec)


def lead(t, side, sign, play=0.0, spec=BLUE):
    """Use the same fixed guide and translate the trigger end by the new pull."""
    path, frame = upper(t, side, sign, play, spec)
    rest = c.lead(spec, 0.0, side, sign)[0][len(path) :].copy()
    n = len(stem.fan_curve()) - 1
    rest[n:, 1] -= travel(t, spec)
    return np.vstack((path, rest)), frame


def marks(sign, spec=BLUE):
    """A, B and C are the three tube-midplane crossings on a 180 mm blank."""
    pts, (center, axis) = lead(0.0, 1, sign, spec=spec)
    lengths = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    at = []
    lower = np.array([0, -stem.SPLICE, stem.SPLICE_Z])
    for i, origin, normal in [
        (0, center, axis),
        (65, center, axis),
        (len(pts) - 2, lower, np.array([1, 0, 0])),
    ]:
        v = pts[i + 1] - pts[i]
        f = (origin - pts[i]) @ normal / (v @ normal)
        assert 0 < f < 1 and np.isclose(
            np.linalg.norm(pts[i] + f * v - origin), wire.STRANDS / 2
        )
        at.append(lengths[i] + f * np.linalg.norm(v))
    assert lengths[-1] < wire.BLANK
    return np.array(at) + (wire.BLANK - lengths[-1]) / 2


def build(t, play=0.0, spec=BLUE):
    """Head hardware, direct-bearing lobes, rings, six crimps and four paths."""
    parts, paths = [], {}
    stock = designs(spec)
    for x in (-c.H, c.H):
        for key, solid in zip(
            ("14_axle_screw", "15_axle_nut"), stack.hardware(True), strict=True
        ):
            parts.append(a.Item(key, solid.translate((x, 0, 0)), m.STEEL))
    for side in m.SIDES:
        for x in (-c.H, c.H):
            shaft = axle().translate((x, 0, side * PLANE - LENGTH / 2))
            parts.append(a.Item("08_axle", shaft, m.WHITE, "fixed", side))
        key = "11_head_cap" if side > 0 else "12_nut_cap"
        parts.append(
            a.Item(key, a.put(stock[key].solid, side, CAP), m.BLACK, "fixed", side)
        )
        splice = c.splice(spec, 0.0, side).translate((0, -travel(t, spec), 0))
        parts.append(a.Item("16_splice", splice, m.STEEL, "trigger", side))
        for sign in m.SIDES:
            shift = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            key = "06_right" if side == 1 else "07_left"
            blank = stock[key].solid
            if side * sign < 0:
                blank = blank.rotate((0, 180, 0))
            pivot = -sign * c.H
            z = side * (PLANE + sign * GAP / 2 + shift)
            mounted = (
                blank.translate((-pivot, 0, 0))
                .rotate((0, 0, -sign * spec.sweep * t))
                .translate((pivot, 0, z))
            )
            parts.append(a.Item(key, mounted, spec.color, "fan", side, sign))
            ring = c.ring(spec, t, side, sign).translate(
                (0, 0, side * (GROOVES[sign] - stack.GROOVES[sign]))
            )
            parts.append(
                a.Item("19_return", ring, c.old.RING_COLOR, "ring", side, sign)
            )
            paths[side, sign], upper_crimp = lead(t, side, sign, shift, spec)
            parts.append(
                a.Item("16_upper", a.crimp(*upper_crimp), m.STEEL, "tube", side, sign)
            )
    return parts, paths
