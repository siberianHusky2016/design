"""Frictionless contact between the right rocking pad and a PETG leaf.

Lengths in mm, angles in degrees from +Y toward +X, forces in N. Reflect X
for the left leaf. The inextensible planar elastica assumes a rigid clamp,
a straight stress-free strip and a round pad. It omits print variation,
friction, creep, stress concentrations and fatigue.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, degrees, radians, sin

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

ROOT = np.array([1.85, -42.5])
THICK = 0.84
WIDTH = 5.8
LENGTH = 34.30
ANGLE = 21.5
MAX = 32
RADIUS = 2.5 + THICK / 2
EI = 1700.0 * WIDTH * THICK**3 / 12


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


def _integrate(load, dense=False):
    # u runs backward from contact (0) to clamp (1). The unknown tangent
    # angle at contact is the reference direction. The bending moment is
    # zero at contact because the material beyond it is unloaded.
    def rhs(u, z):
        phi, slope, _, _ = z
        return slope, load * cos(phi), sin(phi), cos(phi)

    sol = solve_ivp(
        rhs,
        (0, 1),
        np.zeros(4),
        method="DOP853",
        dense_output=dense,
        rtol=2e-10,
        atol=1e-12,
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol


@lru_cache(maxsize=512)
def solve(deg):
    """Return the equilibrium shape, contact geometry and one-leaf estimates."""
    if not 0 <= deg <= MAX:
        raise ValueError(f"The rocker travel is 0 to {MAX} degrees.")
    a = radians(deg)
    pad = np.array([13.6 * cos(a) - 10.8 * sin(a), -13.6 * sin(a) - 10.8 * cos(a)])

    def boundary(sol):
        phi, slope, dn, dt = sol.y[:, -1]
        beta = radians(ANGLE) - phi
        normal = np.array([cos(beta), -sin(beta)])
        tangent = np.array([sin(beta), cos(beta)])
        point = pad - RADIUS * normal
        chord = point - ROOT
        arc = (chord @ tangent) / dt
        residual = chord @ normal - arc * dn
        return residual, beta, normal, tangent, point, arc, slope

    # The scalar load is F * arc² / EI. The tangent projection determines
    # the contact arclength. The normal projection closes the remaining gap.
    load = brentq(lambda q: boundary(_integrate(q))[0], 0.0, 1.5, xtol=1e-12)
    sol = _integrate(load, dense=True)
    err, beta, normal, tangent, point, arc, slope = boundary(sol)
    if abs(err) > 1e-7 or not 0 < arc < LENGTH:
        raise ValueError("Tangency falls outside the physical strip.")
    s = np.linspace(0.0, LENGTH, 41)
    dn, dt = sol.sol(np.maximum(0.0, 1 - s / arc))[2:]
    points = point - arc * (np.outer(dn, normal) + np.outer(dt, tangent))
    points += np.outer(np.maximum(0.0, s - arc), tangent)
    points[0] = ROOT
    force = EI * load / arc**2
    strain = THICK / 2 * slope / arc
    torque = -force * (pad @ tangent)
    return Contact(points, pad, point, arc, degrees(beta), force, strain, torque)


def profile(deg):
    """Return 41 XY centerline stations equally spaced in material arclength."""
    return solve(float(deg)).points.copy()


if __name__ == "__main__":
    sweep = [solve(float(d)) for d in np.linspace(0, MAX, MAX * 4 + 1)]
    for c in sweep:
        assert c.force_n > 0 and c.torque_nmm > 0
        assert LENGTH - c.arc >= 0.6
        assert np.min(np.linalg.norm(c.points - c.pad, axis=1)) >= RADIUS - 1e-7
        assert np.min(c.points[:, 0]) >= 1.8 and c.points[-1, 1] < -7.4
        assert np.allclose(
            np.linalg.norm(np.diff(c.points, axis=0), axis=1), LENGTH / 40, atol=4.5e-5
        )
    for d, c in zip([0, MAX / 2, MAX], sweep[:: MAX * 2]):
        print(
            f"{d:4.1f}°  s={c.arc:.3f} mm  tangent={c.tangent_deg:.3f}°  "
            f"force={c.force_n:.4f} N  root strain={100 * c.strain:.3f}%  "
            f"opening torque={c.torque_nmm:.3f} N mm"
        )
    tips = np.array([c.points[-1] for c in sweep])
    print(
        f"Tip X minimum {tips[:, 0].min():.3f} mm, Y maximum {tips[:, 1].max():.3f} mm"
    )
