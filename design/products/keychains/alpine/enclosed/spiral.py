"""Enclosed planar return for the right-hand Alpine rocker. Dimensions in mm.

The fixed hub has two flats. The outer lug unwinds clockwise as the right
paddle closes. Reflect X to obtain the left spring. Both parts print flat.
The planar elastica excludes friction, print variation, local effects at
the attachments, and long-term changes in material properties.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, pi, radians, sin

import numpy as np
from scipy.integrate import solve_bvp
from scipy.spatial.distance import cdist
from shapely import LineString, box

from design.core.geometry import circle, mesh_of, prism
from design.products.toytem.parts.geometry import rot
from design.products.toytem.parts.spring import sector

MAX = 28
PRELOAD = 16.0
WIDTH, DEPTH = 0.84, 3.20
HUB = 7.25
SOCKET_R = 6.15
SOCKET_HALF = 5.50
R0, R1 = 8.10, 10.28
TURNS = 1.20
EXPONENT = 2.7
TIP = 50.0
TIP_R = 11.80
TIP_HALF = 11.0
TIP_INNER = R1 - WIDTH / 2
START = TIP - TIP_HALF + PRELOAD - TURNS * 360.0
Q = np.linspace(0, 2 * pi * TURNS, 241)
EI = 1700.0 * DEPTH * WIDTH**3 / 12


def _radial(q):
    # Increasing the pitch toward the rim gives the moving middle turn
    # space to expand and lets the free strip clear its own root.
    u = q / Q[-1]
    r = R0 + (R1 - R0) * (3 * u ** (2 * EXPONENT) - 2 * u ** (3 * EXPONENT))
    slope = (
        (R1 - R0) * (6 * EXPONENT) / Q[-1] * u ** (2 * EXPONENT - 1) * (1 - u**EXPONENT)
    )
    return r, slope


R, SLOPE = _radial(Q)
SPEED = np.hypot(R, SLOPE)
LENGTH = float(np.trapezoid(SPEED, Q))


@dataclass(frozen=True)
class Contact:
    points: np.ndarray
    torque_nmm: float
    strain: float
    energy_nmm: float


def _ode(q, state):
    # Toytem's inextensible rod equations with a variable radial pitch.
    # k is the change in curvature. End forces are normalized by EI.
    radius, slope = _radial(q)
    _, _, turn, k, fx, fy = state
    theta = q + np.arctan2(radius, slope) + turn
    c, s = np.cos(theta), np.sin(theta)
    return np.array([c, s, k, -fx * s + fy * c, 0 * fx, 0 * fy]) * np.hypot(
        radius, slope
    )


@lru_cache(maxsize=256)
def _state(twist):
    if twist == 0:
        return np.vstack([R * np.cos(Q), R * np.sin(Q), np.zeros((4, len(Q)))])
    previous = max(0, 10 * (int(np.ceil(twist / 10)) - 1))
    a = -radians(twist)
    end = np.array([R1 * cos(Q[-1] + a), R1 * sin(Q[-1] + a), a])

    def boundary(first, last):
        return np.r_[first[:3] - [R0, 0, 0], last[:3] - end]

    result = solve_bvp(_ode, boundary, Q, _state(previous), tol=2e-6, max_nodes=2500)
    if not result.success:
        raise ValueError(result.message)
    return result.sol(Q)


@lru_cache(maxsize=256)
def solve(deg):
    """Angles from the released stop. Use -PRELOAD for the print shape."""
    if not -PRELOAD <= deg <= MAX:
        raise ValueError(f"Spring position outside {-PRELOAD}..{MAX} degrees")
    state = _state(PRELOAD + deg)
    pts = state[:2].T @ rot(START).T
    # The end reaction includes the tip couple and the force moment.
    x, y, _, k, fx, fy = state[:, -1]
    torque = EI * (x * fy - y * fx - k)
    strain = WIDTH * 0.5 * np.max(np.abs(state[3]))
    energy = 0.5 * EI * np.trapezoid(state[3] ** 2 * SPEED, Q)
    return Contact(pts, float(torque), float(strain), float(energy))


def profile(deg):
    return solve(float(deg)).points.copy()


def free_profile():
    return profile(-PRELOAD)


def socket():
    return circle(2 * SOCKET_R) & box(-SOCKET_HALF, -7, SOCKET_HALF, 7)


def hub():
    return circle(2 * HUB) - socket()


def root_land():
    return sector(HUB - 0.25, R0 + WIDTH / 2, START - 14, START + 0.8)


def lug(deg=0):
    """Only the outer tab enters the pocket wall. Released angles 39° to 61°."""
    return sector(TIP_INNER, TIP_R, TIP - TIP_HALF - deg, TIP + TIP_HALF - deg)


def outline(deg=0):
    strip = LineString(profile(deg)).buffer(WIDTH / 2, quad_segs=8)
    shape = hub() | root_land() | strip | lug(deg)
    assert shape.is_valid and shape.geom_type == "Polygon" and len(shape.interiors) == 1
    return shape


def spring(deg=0, z=0):
    return prism(outline(deg), DEPTH, z)


def printable(z=0):
    return spring(-PRELOAD, z)


def check():
    angles = np.linspace(-PRELOAD, MAX, int(2 * (MAX + PRELOAD)) + 1)
    turns = np.abs(Q[:, None] - Q[None, :]) >= pi
    closest = np.full(4, np.inf)
    worst = 0.0
    radius = 0.0
    energy = []
    for deg in angles:
        contact = solve(float(deg))
        p = contact.points
        np.testing.assert_allclose(p[0], rot(START) @ [R0, 0], atol=1e-6)
        np.testing.assert_allclose(
            p[-1], rot(TIP - TIP_HALF - deg) @ [R1, 0], atol=1e-6
        )
        assert abs(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() - LENGTH) < 0.02
        assert LineString(p).is_simple
        distances = [
            cdist(p, p)[turns].min() - WIDTH,
            LineString(p).distance(hub()) - WIDTH / 2,
            LineString(p[10:]).distance(root_land()) - WIDTH / 2,
            LineString(p[:-10]).distance(lug(deg)) - WIDTH / 2,
        ]
        closest = np.minimum(closest, distances)
        worst = max(worst, contact.strain)
        radius = max(radius, np.linalg.norm(p, axis=1).max() + WIDTH / 2)
        assert deg == -PRELOAD or contact.torque_nmm > 0
        energy.append(contact.energy_nmm)
        outline(deg)
    numerical = np.gradient(energy, np.radians(angles), edge_order=2)
    analytic = np.array([solve(float(a)).torque_nmm for a in angles])
    np.testing.assert_allclose(numerical, analytic, atol=5e-5)
    assert min(closest) > 0.35 and worst < 0.01 and radius < 10.75
    assert solve(0).torque_nmm >= 0.70
    for a in (-PRELOAD, 0, MAX):
        mesh_of(spring(a))
    print(
        f"{len(angles)} poses, length {LENGTH:.3f} mm, peak nominal strain {worst:.3%}"
    )
    print(
        f"Strip extent {radius:.3f} mm, clearances (turn, hub, root, end) {closest.round(3)} mm"
    )
    print(
        f"Ideal return torque {solve(0).torque_nmm:.3f}–{solve(MAX).torque_nmm:.3f} N mm"
    )


if __name__ == "__main__":
    check()
