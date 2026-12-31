"""Printed handle return, in millimeters relative to the moving handle pivot.

The grip turns counterclockwise relative to the cam. Its pocket drives the
outer tab. The carrier keys the hub. Unlike the Toytem spring, this spiral
tightens on a pull. z=0 is the grip surface and z=3.8 the carrier underside.
"""

from functools import lru_cache
from math import cos, pi, radians, sin

import numpy as np
import shapely
from scipy.integrate import solve_bvp
from scipy.interpolate import CubicSpline
from shapely import LineString

from design.core.geometry import circle, mesh_of, prism
from design.products.toytem.parts.geometry import loft, rot
from design.products.toytem.parts.spring import sector

HEIGHT, BORE, OUTER = 3.8, 7.5, 11.9
MAX, PRELOAD = 174, 18
WIDTH, DEPTH, Z = 0.64, 3.4, 0.2
HUB, TURNS = 4.95, 2.31415
TIP = 78.5
START = TIP - PRELOAD - 360 * TURNS
Q = np.linspace(0, 2 * pi * TURNS, 401)
# Free centerline radii at equal polar intervals. The pitch changes near both
# anchors to keep the turns apart as the tip winds through 192 degrees.
RADII = [
    5.5651,
    5.7652,
    6.1846,
    6.7844,
    7.3353,
    7.8721,
    8.1671,
    7.8683,
    7.4574,
    7.3807,
    7.4870,
    7.8154,
    8.3011,
    8.7402,
    9.1692,
    9.6103,
    10.3270,
    10.6164,
    10.4396,
    10.7064,
    11.3890,
    11.5149,
    11.0625,
    10.3712,
    10.1731,
    10.8057,
]
RADIUS = CubicSpline(np.linspace(0, Q[-1], len(RADII)), RADII, bc_type="natural")
SPEED = np.hypot(RADIUS(Q), RADIUS(Q, 1))
LENGTH = float(np.trapezoid(SPEED, Q))
EI = 1700 * DEPTH * WIDTH**3 / 12


def _beam(q, state):
    # Inextensible planar rod, as in Toytem. The last two variables are
    # Cartesian end forces divided by EI. k is change of curvature.
    _, _, turn, k, fx, fy = state
    r, dr = RADIUS(q), RADIUS(q, 1)
    c, s = np.cos(q + turn), np.sin(q + turn)
    dx, dy = dr * c - r * s, dr * s + r * c
    return np.array([dx, dy, k * np.hypot(r, dr), fy * dx - fx * dy, 0 * fx, 0 * fy])


@lru_cache(maxsize=512)
def _state(twist):
    if not 0 <= twist <= MAX + PRELOAD:
        raise ValueError(f"Twist {twist} is outside 0 to {MAX + PRELOAD} degrees")
    if twist == 0:
        return np.vstack(
            (RADIUS(Q) * np.cos(Q), RADIUS(Q) * np.sin(Q), np.zeros((4, len(Q))))
        )
    a = radians(twist)
    end = [RADII[-1] * cos(Q[-1] + a), RADII[-1] * sin(Q[-1] + a), a]

    def boundary(first, last):
        return np.r_[first[:3] - [RADII[0], 0, 0], last[:3] - end]

    # Continue from a nearby state to stay on the same bending branch.
    previous = 12 * (int(np.ceil(twist / 12)) - 1)
    answer = solve_bvp(_beam, boundary, Q, _state(previous), tol=2e-5, max_nodes=2800)
    if not answer.success:
        raise ValueError(answer.message)
    return answer.sol(Q)


def profile(angle=0):
    """401 XY stations relative to the carrier. Use -PRELOAD for the free part."""
    return _state(float(angle) + PRELOAD)[:2].T @ rot(START).T


def _root():
    return sector(HUB - 0.35, RADII[0] + WIDTH / 2, START - 22, START + 0.25)


def _lead(z):
    # A narrow toe enters the unloaded hub at +18 degrees. The opening flank
    # then moves clockwise as the carrier descends. Its last 1 mm is straight.
    return 106.4 + 25.6 * np.clip((2.6 - z) / 2, 0, 1)


@lru_cache(None)
def hub_key():
    """Union this ramp with the carrier. Its flat underside remains at HEIGHT."""
    rings = []
    for z in [*np.linspace(0.6, 2.6, 11), 4.0]:
        profile = sector(3.78, 4.88, _lead(z), 170)
        xy = np.array(profile.exterior.coords)[:-1]
        rings.append(np.column_stack((xy, np.full(len(xy), z))))
    return loft(rings)


def _hub_plan():
    # Open the keyway into the bore and out across the rim to avoid slivers.
    notch = sector(3.3, 5.3, 108, 170).buffer(0.22)
    return (circle(2 * HUB) | _root()) - circle(BORE) - notch


@lru_cache(None)
def hub():
    return prism(_hub_plan(), Z + DEPTH)


def _rim(angle):
    return sector(10.375, OUTER, TIP + angle - 0.25, TIP + angle + 23.25)


def _tab(angle=0):
    return (
        sector(10.46, 11.66, TIP + angle + 1, TIP + angle + 22).buffer(-0.2).buffer(0.2)
    )


def tip_socket():
    """Cut this footprint into the folded grip from z=0 down to -2.2."""
    return _tab().buffer(0.22)


def lug(angle=0):
    return prism(_rim(angle), DEPTH, Z) + prism(_tab(angle), 2.2, -1.8)


def solid(angle=0):
    """Installed shape in the carrier frame. The hub does not follow the grip."""
    strip = LineString(profile(angle)).buffer(WIDTH / 2, quad_segs=8)
    return hub() + prism(strip, DEPTH, Z) + lug(angle)


def printable():
    """Free spring with its continuous flat face down and the tab up."""
    return solid(-PRELOAD).rotate((180, 0, 0)).translate((0, 0, Z + DEPTH))


def _insert():
    # The sleeve and grip stay still. The outer tab remains in the grip
    # pocket. The ramp turns only the hub as the carrier descends.
    key = hub_key()
    assert np.isclose(key.bounding_box()[2], 0.6)
    assert np.isclose(key.bounding_box()[5], 4.0)
    assert tip_socket().contains(_tab())
    assert tip_socket().boundary.distance(_tab()) > 0.215
    assert hub().min_gap(key, 0.5) > 0.06
    gaps = []
    for lift in np.linspace(3.2, 0, 33):
        # At the spring upper face the tongue has the smallest angle of any
        # engaged cross section. Measure the interference with the actual loft.
        z = Z + DEPTH - lift
        slip = min(PRELOAD, _lead(z) - _lead(HEIGHT))
        moving_key = key.translate((0, 0, lift))
        seated_hub = hub().rotate((0, 0, slip))
        assert (moving_key ^ seated_hub).volume() < 1e-7
        gaps.append(moving_key.min_gap(seated_hub, 1))
        if slip < PRELOAD - 2:
            unwound = hub().rotate((0, 0, slip + 2))
            assert (moving_key ^ unwound).volume() > 1e-6
        if np.isclose(lift, round(lift), atol=0.01):
            installed = solid(-slip).rotate((0, 0, slip))
            assert (installed ^ moving_key).volume() < 1e-7
    assert min(gaps) > 0.03
    print(
        f"33 axial positions. Minimum lead-in clearance {min(gaps):.3f} mm. "
        "The seated key blocks 2° of hub backoff."
    )


def check():
    """Screen the free print, assembly and full travel at one-degree intervals.

    As in Toytem, the beam calculation excludes print defects, friction, local
    stresses at the anchors, creep and fatigue. A bench test is still necessary.
    """
    _insert()
    angles = np.arange(-PRELOAD, MAX + 1)
    first, last = np.triu_indices(20, 2)
    gaps = np.full(4, np.inf)
    peak = radius = 0.0
    torque = []
    energy = []
    for angle in angles:
        state = _state(float(angle) + PRELOAD)
        p = profile(angle)
        path = LineString(p)
        assert path.is_simple
        assert abs(path.length - LENGTH) < 0.025
        assert np.allclose(p[0], rot(START) @ [RADII[0], 0])
        assert np.allclose(p[-1], rot(TIP + angle) @ [RADII[-1], 0])
        # Each subarc spans about 42 degrees. Pairwise segment distances
        # include the interior of each edge and exclude immediate neighbors.
        arcs = np.array([LineString(p[i : i + 21]) for i in range(0, 400, 20)])
        turns = shapely.distance(arcs[first], arcs[last]).min() - WIDTH
        gaps = np.minimum(
            gaps,
            [
                turns,
                path.distance(circle(2 * HUB)) - WIDTH / 2,
                LineString(p[20:]).distance(_root()) - WIDTH / 2,
                LineString(p[:-20]).distance(_rim(angle)) - WIDTH / 2,
            ],
        )
        radius = max(radius, np.linalg.norm(p, axis=1).max() + WIDTH / 2)
        peak = max(peak, WIDTH / 2 * np.abs(state[3]).max())
        x, y, _, k, fx, fy = state[:, -1]
        torque.append(EI * (k - x * fy + y * fx))
        energy.append(0.5 * EI * np.trapezoid(state[3] ** 2 * SPEED, Q))
    numerical = np.gradient(energy, np.radians(angles), edge_order=2)
    np.testing.assert_allclose(numerical, torque, atol=2e-4)
    assert np.all(np.diff(torque) > 0) and torque[PRELOAD] > 0.25
    print(
        f"{len(angles)} states, {LENGTH:.2f} mm neutral axis. Peak bending strain {peak:.3%}. "
        f"Minimum turn, hub, root and tab gaps {gaps.round(3)} mm. "
        f"Strip radius {radius:.3f} mm, lug radius {OUTER:.2f} mm. "
        f"Ideal return torque {torque[PRELOAD]:.3f}–{torque[-1]:.3f} N mm."
    )
    assert np.all(gaps > [0.30, 0.24, 0.25, 0.25]), gaps
    assert peak < 0.012 and radius <= OUTER
    for body in [printable(), hub_key(), solid(), solid(MAX / 2), solid(MAX)]:
        mesh_of(body)
    return {
        "strain": float(peak),
        "turn_gap": float(gaps[0]),
        "hub_gap": float(gaps[1]),
        "root_gap": float(gaps[2]),
        "tip_gap": float(gaps[3]),
        "radius": float(max(radius, OUTER)),
        "torque_closed": float(torque[PRELOAD]),
        "torque_open": float(torque[-1]),
    }


if __name__ == "__main__":
    check()
