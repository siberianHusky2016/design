"""Replaceable printed spiral for one pair of opposed Toytem lobes.

The 2.5-turn strip UNWINDS on a pull. In the open position each pair is
already biased by PRELOAD. X/Y match the screw-end view. The sleeve is on Z.
This is a first-order motion and bending screen, not a material qualification.
"""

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
    mirrored,
    post,
    rot,
)

PRELOAD = 26.0
WIDTH, DEPTH = 0.90, 3.0
R0, R1, TURNS = 6.35, 10.85, 2.50
TIP = 72.0
ROOT = TIP + PRELOAD - 360 * TURNS
HUB = 5.75
Q = np.linspace(0, 2 * np.pi * TURNS, 401)
SLOPE = (R1 - R0) / Q[-1]
R = R0 + Q * SLOPE
SPEED = np.hypot(R, SLOPE)
LENGTH = np.trapezoid(SPEED, Q)
BASELINE = np.vstack((R * np.cos(Q), R * np.sin(Q), np.zeros((4, len(Q)))))


def _beam(q, state):
    # Planar inextensible Euler-Bernoulli rod expressed in free polar angle q.
    # A is the change in tangent angle, K the change in curvature. F and G are
    # constant end reactions divided by EI. Arc length is the independent
    # coordinate for the physics, with ds/dq = hypot(r,dr/dq).
    r = R0 + SLOPE * q
    _, _, a, k, f, g = state
    theta = q + np.arctan2(r, SLOPE) + a
    c, s = np.cos(theta), np.sin(theta)
    return np.array([c, s, k, -f * s + g * c, 0 * f, 0 * g]) * np.hypot(r, SLOPE)


@lru_cache(maxsize=256)
def profile(deg):
    """Follow the physical branch from the unloaded print in small steps."""
    if deg == 0:
        return BASELINE
    assert 0 < deg < 180
    previous = 15 * int(np.ceil(deg / 15) - 1)
    state = profile(previous)
    a = -np.radians(deg)
    target = np.array([R1 * np.cos(Q[-1] + a), R1 * np.sin(Q[-1] + a), a])

    def bc(first, last):
        return np.r_[first[:3] - [R0, 0, 0], last[:3] - target]

    solution = solve_bvp(_beam, bc, Q, state, tol=2e-5, max_nodes=2200)
    if not solution.success:
        raise RuntimeError(solution.message)
    return solution.sol(Q)


def centerline(deg):
    """Neutral axis at the specified total end rotation, hub held fixed."""
    return profile(deg)[:2].T @ rot(ROOT).T


def sector(r0, r1, a, b):
    p = np.radians(np.linspace(a, b, 33))
    v = np.column_stack([np.cos(p), np.sin(p)])
    return Polygon(np.vstack([v * r1, v[::-1] * r0]))


def hub_key():
    # The driving sector on the outer lobe enters the gap in the C-shaped hub.
    return sector(4.02, 5.56, 114, 185).buffer(-0.26).buffer(0.26)


def tip_key():
    # This smaller raised sector on the spring enters the inner lobe.
    return sector(10.55, 12.05, TIP + 3, TIP + 25).buffer(-0.3).buffer(0.3)


def lobe_driver(inner):
    """Return feature in world-open XY, positive Z directed outboard."""
    if inner:
        return cut(tip_key().buffer(0.22), THICK - 2.45, THICK + 0.2)
    land = post(5.74, -0.6, 0.12) - post(BEARING_R, -0.7, 0.2)
    return land + cut(hub_key(), -2.6, -0.5)


@lru_cache(maxsize=150)
def spring(deg):
    """Return one front spring. Z=0 is the bottom of the inter-lobe gap.

    The outer lobe carries a 0.6 mm land. A 3.6 mm central hub carries the
    rest of the 4.2 mm stack; the strip has 0.60 mm of relief on each side.
    Print with the +Z face on the plate. The unloaded part is spring(0).
    """
    points = centerline(deg)
    tip_angle = TIP + PRELOAD - deg
    rim = sector(R1 - 0.45, 12.42, tip_angle - 0.55, tip_angle + 28.5)
    # The rigid flared root and rim merge into the strip tangentially.
    root = sector(5.35, R0 + 0.45, ROOT - 32, ROOT + 0.5)
    hub = Point(0, 0).buffer(HUB, quad_segs=32)
    strip = LineString(points).buffer(WIDTH / 2, quad_segs=8)
    flat = unary_union([hub, root, strip, rim])
    assert flat.geom_type == "Polygon" and len(flat.interiors) == 0
    blank = cut(flat, 0.6, 3.6) + post(HUB, 0, 0.7, sides=128)
    blank -= post(BEARING_R, -0.2, 4)
    # Break the socket out into the bore and through the outside of the hub.
    # A residual 0.04 mm lip at the bore would disappear in the slicer.
    socket = sector(3.40, 5.98, 114, 185).buffer(0.22)
    blank -= cut(socket, -0.2, 3.8)
    key = cut(tip_key(), -2.0, 0.72).rotate((0, 0, PRELOAD - deg))
    return blank + key


def free_outline():
    return spring(0).translate((0, 0, 11.0))


def installed(angle):
    return spring(PRELOAD + 2 * angle).rotate((0, 0, angle))


def printable(side):
    a = mirrored(spring(0), z=side)
    if side > 0:
        a = a.rotate((180, 0, 0))
    return level(a)
