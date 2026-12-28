"""Two-return spring for Alpine Compact. Mirror X for the opposite side.

A planar, initially curved, inextensible strip ends in a rigid eye. The
frictionless circular seat allows the eye to turn and shift radially until
its wall touches the post. Lengths in mm, force in N. Material and clamp
assumptions exclude print defects, stress concentrations, creep and fatigue.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import cos, pi, radians, sin

import numpy as np
from scipy.optimize import root

ROOT = np.array([8.0, -5.2])
ANGLE = 0.0  # Root tangent points up.
THICK, WIDTH = 0.84, 3.2
PX, PY, R = 11.5, -9.5, 1.8
MAX = 28
BORE, EYE_R = 3.96, 3.10
CLEARANCE = BORE / 2 - R
PRELOAD = 2.0
OUTER, TOP, LOW = 16.0, 5.0, -23.5
EI = 1700 * WIDTH * THICK**3 / 12
ARM = EYE_R - 0.25  # Strip enters the boss by 0.25 mm.


def post_center(deg):
    a = radians(deg)
    return np.array([PX * cos(a) + PY * sin(a), PY * cos(a) - PX * sin(a)])


FREE_EYE = post_center(-PRELOAD)


def _free():
    # Both bends are tangent semicircles. Sample the straights as well,
    # preserving the same material stations for each deformed solution.
    r = (OUTER - ROOT[0]) / 2
    b = (OUTER - FREE_EYE[0]) / 2
    t = np.linspace(pi, 0, 28)
    u = np.linspace(0, -pi, 17)
    top = np.c_[OUTER - r + r * np.cos(t), TOP - r + r * np.sin(t)]
    base = np.c_[OUTER - b + b * np.cos(u), LOW + b + b * np.sin(u)]
    foot = FREE_EYE - [0, ARM]
    path = np.vstack(
        (
            np.linspace(ROOT, top[0], 15)[:-1],
            top,
            np.linspace(top[-1], base[0], 41)[1:-1],
            base,
            np.linspace(base[-1], foot, 16)[1:],
        )
    )
    # Curve the lower return inward under the paddle. Both end segments
    # stay straight, so the clamp tangent and the rigid eye stay unchanged.
    tuck = np.clip((-path[:, 1] - 12.7) / 7.3, 0, 1)
    path[:, 0] -= 3 * tuck**2 * (3 - 2 * tuck)
    assert np.allclose(path[-2:, 0], FREE_EYE[0])
    return path


FREE = _free()
_edges = np.diff(FREE, axis=0)
_lens = np.linalg.norm(_edges, axis=1)
LENGTH = float(_lens.sum())
_phi = np.r_[np.arctan2(_edges[:, 1], _edges[:, 0]), pi / 2]
_ds = np.r_[_lens, ARM]
_N = len(_lens)
# Each change in segment angle accumulates through the strip. Apply half
# a segment's angle at its midpoint and all of it at the rigid end.
_H = np.tril(np.ones((_N + 1, _N))) - 0.5 * np.eye(_N + 1, _N)
_D = _H.T * _ds
_K = EI / _lens


@dataclass(frozen=True)
class Contact:
    points: np.ndarray
    pad: np.ndarray
    eye: np.ndarray
    strain: float
    torque_nmm: float
    force_n: float


def free_profile():
    """Relaxed strip from the anchor to just inside the eye wall."""
    return FREE.copy()


@lru_cache(maxsize=512)
def solve(deg, clearance=CLEARANCE):
    """Right spring equilibrium. Zero clearance centers the bore for assembly."""
    if not 0 <= deg <= MAX:
        raise ValueError(f"Use a grip rotation from 0 to {MAX} degrees.")
    pad = post_center(deg)

    # Unknowns are additional section turns (rad) and post force on the
    # spring. Minimize bending energy subject to the circular contact.
    def evaluate(x, derivative=False):
        turn, F = x[:-2], x[-2:]
        mag = max(np.linalg.norm(F), 1.0e-12)
        normal = F / mag
        theta = _phi + _H @ turn
        dirs = np.c_[np.cos(theta), np.sin(theta)]
        J = _D @ np.c_[-dirs[:, 1], dirs[:, 0]]
        if derivative:
            A = np.zeros((_N + 2, _N + 2))
            A[:_N, :_N] = np.diag(_K) + np.einsum(
                "ij,j,jk->ik", _D, dirs @ F, _H, optimize=True
            )
            A[:_N, _N:] = -J
            A[_N:, :_N] = J.T
            A[_N:, _N:] = clearance / mag * (np.eye(2) - np.outer(normal, normal))
            return A
        residual = ROOT + _ds @ dirs + normal * clearance - pad
        return np.r_[_K * turn - J @ F, residual]

    x0 = np.r_[np.zeros(_N), -0.01 - deg * 0.01, -0.08 - deg * 0.02]
    sol = root(evaluate, x0, jac=lambda x: evaluate(x, True), tol=1.0e-10)
    if np.max(np.abs(evaluate(sol.x))) > 1.0e-7:
        raise ValueError(f"Spring equilibrium failed at {deg} degrees.")
    turn, F = sol.x[:-2], sol.x[-2:]
    theta = _phi + _H @ turn
    path = ROOT + np.cumsum(_ds[:, None] * np.c_[np.cos(theta), np.sin(theta)], axis=0)
    points = np.vstack([ROOT, path[:-1]])
    strain = float(np.max(abs(turn) / _lens) * THICK / 2)
    torque = float(pad[1] * F[0] - pad[0] * F[1])
    return Contact(points, pad, path[-1], strain, torque, float(np.linalg.norm(F)))


def profile(deg):
    return solve(float(deg)).points.copy()


if __name__ == "__main__":
    for deg in np.linspace(0, MAX, MAX * 4 + 1):
        c = solve(float(deg))
        assert c.torque_nmm > 0 and c.strain < 0.015
        assert abs(np.linalg.norm(c.eye - c.pad) - CLEARANCE) < 1.0e-7
        assert np.allclose(
            np.linalg.norm(np.diff(c.points, axis=0), axis=1), _lens, atol=1.0e-8
        )
        if deg in [0, MAX / 2, MAX]:
            print(deg, c.eye, c.strain, c.torque_nmm, c.force_n)
    centered = solve(0, clearance=0.0)
    assert np.linalg.norm(centered.eye - centered.pad) < 1.0e-7
