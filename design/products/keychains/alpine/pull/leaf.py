"""Right PETG return leaf for the pull trigger. Mirror X for the left leaf.

Distances are millimeters. Leaf angles run from +Y toward +X. The free strip
is straight. The installed follower bends it even at the open stop. These
are frictionless elastic estimates, without fatigue, print error or creep.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, degrees, radians, sin, sqrt

import numpy as np
from scipy.optimize import brentq

ROOT = np.array([1.85, -42.50])
THICK, WIDTH = 0.84, 3.20
LENGTH, ANGLE = 35.0, 19.5
PX, PY, R = 11.50, -9.50, 1.80
MAX = 30
RADIUS = R + THICK / 2
EI = 1700.0 * WIDTH * THICK**3 / 12  # nominal modulus in N/mm²
_S = np.linspace(0.0, LENGTH, 41)
_U, _W = np.polynomial.legendre.leggauss(12)
_U, _W = (_U + 1) / 2, _W / 2


@dataclass(frozen=True)
class Contact:
    points: np.ndarray
    pad: np.ndarray
    contact: np.ndarray
    arc: float
    tangent_deg: float
    force_n: float
    strain: float
    torque_nmm: float


def free_profile():
    """Print this unloaded centerline. No assembly preload in the STL."""
    a = radians(ANGLE)
    return ROOT + np.outer(_S, [sin(a), cos(a)])


def _integrals(u):
    # Same planar elastica as Poppy. With phi measured back from contact,
    # (dphi/ds)² = 2 F sin(phi) / EI. Substitute u = sqrt(phi) to remove
    # the singularity at the moment-free contact. Length scale sqrt(2 EI / F).
    v = np.asarray(u)[..., None] * _U
    length = u * ((1 / np.sqrt(np.sinc(v**2 / np.pi))) @ _W)
    normal = u * ((v * np.sqrt(np.sin(v**2))) @ _W)
    tangent = np.sqrt(np.sin(u**2))
    return length, normal, tangent


@lru_cache(maxsize=512)
def solve(deg):
    """Solve for the sliding point of contact on the right leaf."""
    if not 0 <= deg <= MAX:
        raise ValueError(f"Rocker angle must be between 0 and {MAX} degrees.")
    a = radians(deg)
    pad = np.array([PX * cos(a) + PY * sin(a), PY * cos(a) - PX * sin(a)])

    def boundary(u):
        beta = radians(ANGLE) - u**2
        n = np.array([cos(beta), -sin(beta)])
        t = np.array([sin(beta), cos(beta)])
        point = pad - RADIUS * n
        chord = point - ROOT
        distance, dn, dt = _integrals(u)
        scale = (chord @ t) / dt
        return chord @ n - scale * dn, beta, point, n, t, distance * scale, scale

    u = brentq(lambda v: boundary(v)[0], 1e-6, 1.12, xtol=1e-13)
    _, beta, point, n, t, arc, scale = boundary(u)
    if not 0 < arc < LENGTH:
        raise ValueError("The follower misses the leaf.")

    # Equally spaced material stations allow the viewer to bend the strip
    # without stretching it. The overhang past the contact stays straight.
    target = np.maximum(0.0, arc - _S) / scale
    stations = u * target / target[0]
    for _ in range(4):
        error = _integrals(stations)[0] - target
        stations -= error * np.sqrt(np.sinc(stations**2 / np.pi))
    _, dn, dt = _integrals(stations)
    points = point - scale * (np.outer(dn, n) + np.outer(dt, t))
    points += np.outer(np.maximum(0.0, _S - arc), t)
    assert np.linalg.norm(points[0] - ROOT) < 1e-7
    points[0] = ROOT
    force = 2 * EI / scale**2
    strain = THICK * sqrt(sin(u**2)) / scale
    torque = -force * (pad @ t)
    return Contact(points, pad, point, arc, degrees(beta), force, strain, torque)


def profile(deg):
    """Return 41 XY centerline stations from the clamp to the free tip."""
    return solve(float(deg)).points.copy()


if __name__ == "__main__":
    sweep = [solve(float(v)) for v in np.linspace(0, MAX, MAX * 4 + 1)]
    assert sweep[0].torque_nmm > 0.3
    for c in sweep:
        assert c.force_n > 0 and c.torque_nmm > 0
        assert LENGTH - c.arc > 0.6
        assert c.points[-1, 0] > 1.9 and c.points[-1, 1] < -6.6
        assert np.min(np.linalg.norm(c.points - c.pad, axis=1)) >= RADIUS - 1e-7
        assert np.allclose(
            np.linalg.norm(np.diff(c.points, axis=0), axis=1), LENGTH / 40, atol=4.5e-5
        )
    for d, c in zip([0, MAX / 2, MAX], sweep[:: MAX * 2]):
        print(
            f"{d:.1f}°: force {c.force_n:.4f} N, strain {100 * c.strain:.3f}%, torque {c.torque_nmm:.3f} N mm"
        )
