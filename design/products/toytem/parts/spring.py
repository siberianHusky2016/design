"""Replaceable printed spiral for one pair of opposed Toytem lobes.

The 2.5-turn strip UNWINDS on a pull. In the open position each pair is
already biased by PRELOAD. X/Y match the screw-end view. The sleeve is on Z.
This is a first-order motion and bending screen, not a material qualification.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.integrate import solve_bvp
from shapely import LineString, Point, Polygon
from shapely.ops import unary_union

from design.products.toytem.interfaces import (
    BEARING_R,
    THICK,
)
from design.products.toytem.parts.geometry import (
    cut,
    level,
    loft,
    mirrored,
    post,
    rot,
)

PRELOAD = 26.0
TURNS = 2.50
HUB_DEPTH = 3.6
POCKET_DEPTH = 2.45
SCREEN_TWIST = 134.0


@dataclass(frozen=True)
class SpringSpec:
    """One spring, its keyed lobe seat and the matching clearance at the tread."""

    width: float
    depth: float
    r0: float
    r1: float
    key_outer: float = 12.05
    key_span: float = 22.0
    key_clearance: float = 0.22
    projection: float = 2.0
    lead: float = 0.0
    lead_height: float = 0.0
    reinforced: bool = False

    @property
    def slope(self):
        return (self.r1 - self.r0) / (2 * np.pi * TURNS)

    @property
    def key_inner(self):
        # The straight tab starts on the rigid end of the strip.
        return self.r1 - self.width / 2 if self.reinforced else 10.55


BASE = SpringSpec(0.90, 3.00, 6.35, 10.85)
STRONG = SpringSpec(
    1.00,
    3.40,
    6.45,
    11.20,
    key_outer=12.10,
    key_span=24.5,
    key_clearance=0.26,
    projection=1.80,
    lead=0.24,
    lead_height=0.60,
    reinforced=True,
)
# The historical V3.10 readers import these values and arrays directly.
WIDTH, DEPTH = BASE.width, BASE.depth
R0, R1 = BASE.r0, BASE.r1
TIP = 72.0
ROOT = TIP + PRELOAD - 360 * TURNS
HUB = 5.75
Q = np.linspace(0, 2 * np.pi * TURNS, 401)
SLOPE = (R1 - R0) / Q[-1]
R = R0 + Q * SLOPE
SPEED = np.hypot(R, SLOPE)
LENGTH = np.trapezoid(SPEED, Q)
BASELINE = np.vstack((R * np.cos(Q), R * np.sin(Q), np.zeros((4, len(Q)))))


def _beam(q, state, spring_spec=BASE):
    # Planar inextensible Euler-Bernoulli rod expressed in free polar angle q.
    # A is the change in tangent angle, K the change in curvature. F and G are
    # constant end reactions divided by EI. Arc length is the independent
    # coordinate for the physics, with ds/dq = hypot(r,dr/dq).
    slope = spring_spec.slope
    r = spring_spec.r0 + slope * q
    _, _, a, k, f, g = state
    theta = q + np.arctan2(r, slope) + a
    c, s = np.cos(theta), np.sin(theta)
    return np.array([c, s, k, -f * s + g * c, 0 * f, 0 * g]) * np.hypot(r, slope)


@lru_cache(maxsize=256)
def profile(deg, spring_spec=BASE):
    """Follow the physical branch from the unloaded print in small steps."""
    if deg == 0:
        if spring_spec == BASE:
            return BASELINE
        r = spring_spec.r0 + Q * spring_spec.slope
        return np.vstack((r * np.cos(Q), r * np.sin(Q), np.zeros((4, len(Q)))))
    assert 0 < deg < 180
    previous = 15 * int(np.ceil(deg / 15) - 1)
    state = profile(previous, spring_spec)
    a = -np.radians(deg)
    r1 = spring_spec.r1
    target = np.array([r1 * np.cos(Q[-1] + a), r1 * np.sin(Q[-1] + a), a])

    def bc(first, last):
        return np.r_[first[:3] - [spring_spec.r0, 0, 0], last[:3] - target]

    solution = solve_bvp(
        lambda q, y: _beam(q, y, spring_spec), bc, Q, state, tol=2e-5, max_nodes=2200
    )
    if not solution.success:
        raise RuntimeError(solution.message)
    return solution.sol(Q)


def centerline(deg, spring_spec=BASE):
    """Neutral axis at the specified total end rotation, hub held fixed."""
    return profile(deg, spring_spec)[:2].T @ rot(ROOT).T


def speed(spring_spec):
    """Free arc length per radian at each material sample."""
    return np.hypot(spring_spec.r0 + Q * spring_spec.slope, spring_spec.slope)


@lru_cache(None)
def energy_curve(spring_spec):
    """Bending energy divided by EI over the full operating envelope."""
    rotations = np.linspace(0, PRELOAD + SCREEN_TWIST, 81)
    ds = speed(spring_spec)
    energy = np.array(
        [np.trapezoid(profile(d, spring_spec)[3] ** 2 * ds, Q) / 2 for d in rotations]
    )
    return rotations, energy


@lru_cache(None)
def _force_curve(spring_spec):
    from ..interfaces import STROKE
    from ..motion import angle

    rotations, energy = energy_curve(spring_spec)
    torque = np.gradient(energy, np.radians(rotations), edge_order=2)
    t = np.linspace(0, 1, 121)
    bend = PRELOAD + 2 * np.array([angle(x) for x in t])
    travel = t * STROKE
    # Two springs. Both ends of each spiral turn as the trigger moves.
    factor = (
        2
        * np.interp(bend, rotations, torque)
        * np.gradient(np.radians(bend), travel, edge_order=2)
    )
    return travel, factor * spring_spec.depth * spring_spec.width**3 / 12


def ideal_trigger_force(spring_spec, pull_mm, modulus_mpa=1700):
    """Two-spring force in N at centered pull, before losses and gravity."""
    travel, curve = _force_curve(spring_spec)
    if np.any((np.asarray(pull_mm) < 0) | (np.asarray(pull_mm) > travel[-1])):
        raise ValueError("Center pull is outside the trigger stroke.")
    return modulus_mpa * np.interp(pull_mm, travel, curve)


def sector(r0, r1, a, b):
    p = np.radians(np.linspace(a, b, 33))
    v = np.column_stack([np.cos(p), np.sin(p)])
    return Polygon(np.vstack([v * r1, v[::-1] * r0]))


def hub_key():
    # The driving sector on the outer lobe enters the gap in the C-shaped hub.
    return sector(4.02, 5.56, 114, 185).buffer(-0.26).buffer(0.26)


def tip_key(spring_spec=BASE):
    """Full bearing section. Preserve the original center angle on both hands."""
    half = spring_spec.key_span / 2
    center = TIP + 14
    return (
        sector(
            spring_spec.key_inner, spring_spec.key_outer, center - half, center + half
        )
        .buffer(-0.3)
        .buffer(0.3)
    )


def tip_socket(spring_spec=BASE):
    return tip_key(spring_spec).buffer(spring_spec.key_clearance)


def _tip(spring_spec):
    key = tip_key(spring_spec)
    bottom = -spring_spec.projection
    if not spring_spec.lead:
        return cut(key, bottom, 0.72)
    # The last three print layers narrow toward the pilot. The straight flanks
    # above it locate the angle without wedging the thin wall at the tread.
    edge = np.asarray(key.exterior.coords)[:-1]
    if not key.exterior.is_ccw:
        edge = edge[::-1]
    radius = np.linalg.norm(edge, axis=1)
    angle = np.arctan2(edge[:, 1], edge[:, 0])
    mid = (spring_spec.key_inner + spring_spec.key_outer) / 2
    theta = np.radians(TIP + 14)
    radius -= (
        (radius - mid)
        * 2
        * spring_spec.lead
        / (spring_spec.key_outer - spring_spec.key_inner)
    )
    angle -= (
        (angle - theta)
        * 2
        * spring_spec.lead
        / (mid * np.radians(spring_spec.key_span))
    )
    pilot = np.column_stack([radius * np.cos(angle), radius * np.sin(angle)])

    def ring(xy, z):
        return np.c_[xy, np.full(len(xy), z)]

    return loft(
        [
            ring(pilot, bottom),
            ring(edge, bottom + spring_spec.lead_height),
            ring(edge, 0.72),
        ]
    )


def lobe_driver(inner, spring_spec=BASE):
    """Return feature in world-open XY, positive Z directed outboard."""
    if inner:
        return cut(tip_socket(spring_spec), THICK - POCKET_DEPTH, THICK + 0.2)
    land = post(5.74, -0.6, 0.12) - post(BEARING_R, -0.7, 0.2)
    return land + cut(hub_key(), -2.6, -0.5)


def end_rim(deg, spring_spec):
    tip_angle = TIP + PRELOAD - deg
    return sector(
        spring_spec.r1 - spring_spec.width / 2,
        12.42,
        tip_angle - 0.55,
        tip_angle + 28.5,
    )


def root_rim(spring_spec):
    return sector(5.35, spring_spec.r0 + spring_spec.width / 2, ROOT - 32, ROOT + 0.5)


@lru_cache(maxsize=150)
def spring(deg, spring_spec=BASE):
    """Return one front spring. Z=0 is the bottom of the inter-lobe gap.

    The outer lobe carries a 0.6 mm land. A 3.6 mm central hub carries the
    rest of the 4.2 mm stack. Extra strip depth goes toward the inner lobe.
    Print with the +Z face on the plate. The unloaded part is spring(0).
    """
    points = centerline(deg, spring_spec)
    rim = end_rim(deg, spring_spec)
    # The rigid flared root and rim merge into the strip tangentially.
    root = root_rim(spring_spec)
    hub = Point(0, 0).buffer(HUB, quad_segs=32)
    strip = LineString(points).buffer(spring_spec.width / 2, quad_segs=8)
    flat = unary_union([hub, root, strip, rim])
    assert flat.geom_type == "Polygon" and len(flat.interiors) == 0
    blank = cut(flat, round(HUB_DEPTH - spring_spec.depth, 6), HUB_DEPTH) + post(
        HUB, 0, 0.7, sides=128
    )
    blank -= post(BEARING_R, -0.2, 4)
    # Break the socket out into the bore and through the outside of the hub.
    # A residual 0.04 mm lip at the bore would disappear in the slicer.
    socket = sector(3.40, 5.98, 114, 185).buffer(0.22)
    blank -= cut(socket, -0.2, 3.8)
    key = _tip(spring_spec).rotate((0, 0, PRELOAD - deg))
    return blank + key


def free_outline(spring_spec=BASE):
    return spring(0, spring_spec).translate((0, 0, 11.0))


def installed(angle, spring_spec=BASE):
    return spring(PRELOAD + 2 * angle, spring_spec).rotate((0, 0, angle))


def printable(side, spring_spec=BASE):
    a = mirrored(spring(0, spring_spec), z=side)
    if side > 0:
        a = a.rotate((180, 0, 0))
    return level(a)
