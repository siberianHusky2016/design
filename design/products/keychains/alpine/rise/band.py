"""One shared O-ring on mirrored eccentric elliptical cams.

Support angles are measured counterclockwise from +X. The two lobes turn
oppositely. In a symmetric pose their upper tangent is horizontal, even
though the contact rolls along each ellipse. The contact perimeter is
the integral of the support function of the three-part convex hull.
"""

from functools import lru_cache
from math import cos, pi, radians

import manifold3d as md
import numpy as np
import trimesh as tm
from scipy.optimize import brentq

from design.products.toytem.parts.geometry import rot

from ..oring_b import band as b

ID, CORD, Z, FREE, AXLE_R = b.ID, b.CORD, b.Z, b.FREE, b.AXLE_R
unit, section, Path = b.unit, b.section, b.Path
CENTER = np.array([3.50, 7.50])
AXES = np.array([2.45, 1.35])
TILT = 8.0
S = rot(TILT) @ np.diag(AXES**2) @ rot(TILT).T
ARC_STEPS = (88, 88, 128)
SECTION = b.SECTION
MODULUS = 5.0  # MPa, illustrative small-strain Young's modulus
NODES, WEIGHTS = np.polynomial.legendre.leggauss(32)


def support(angle):
    n = unit(angle)
    return n @ CENTER + np.sqrt(((n @ S) * n).sum(axis=-1))


def contact(angle):
    """Point on the released right cam with the given outward normal."""
    n = unit(angle)
    v = n @ S
    return CENTER + v / np.sqrt(np.sum(n * v, axis=-1, keepdims=True))


# The lower straight strand touches the axle and the ellipse along this
# common normal. It turns rigidly with the corresponding lobe.
START = brentq(lambda a: support(a) - AXLE_R, -pi / 2, pi / 2)


def bridge(total):
    return pi / 2 + radians(total) / 2


def length_base(total):
    # Integrate the excess over the axle around one shoulder, then mirror.
    delta = bridge(total) - START
    samples = START + (NODES + 1) * delta / 2
    return 2 * pi * AXLE_R + delta * (WEIGHTS @ (support(samples) - AXLE_R))


def lever(total):
    return support(bridge(total)) - AXLE_R


def ideal_torque(base, arm):
    # Differentiate incompressible neo-Hookean extension energy, allowing
    # the round cord to get thinner as the neutral axis gets longer.
    radius, strain = section(base)
    stretch = 1 + strain
    tension = MODULUS * pi * CORD**2 / 12 * (stretch - stretch**-2)
    return tension * arm / (1 + pi * radius / (FREE * stretch))


def torque(total):
    """Return torque magnitude in N mm per grip, including preload."""
    return ideal_torque(length_base(total), lever(total))


def torque_b(total):
    arm = b.ARM * cos(radians(b.CLOCK + total / 2)) - b.AXLE_R + b.PEG_R
    return ideal_torque(b.length_base(total), arm)


def energy(total):
    stretch = 1 + section(length_base(total))[1]
    return MODULUS * FREE * pi * CORD**2 / 24 * (stretch**2 + 2 / stretch - 3)


@lru_cache(maxsize=256)
def pose(left=0, right=0):
    total = left + right
    radius, strain = section(length_base(total))
    angles = np.linspace(START, bridge(total), ARC_STEPS[0] + 1)
    n = unit(angles)
    p = contact(angles) + radius * n
    reflect = np.array([-1.0, 1.0])
    axle = unit(
        np.linspace(
            pi - START + radians(left),
            2 * pi + START - radians(right),
            ARC_STEPS[-1] + 1,
        )
    )
    points = np.vstack(
        [p @ rot(-right).T, (p[::-1] * reflect) @ rot(left).T, (AXLE_R + radius) * axle]
    )
    normals = np.vstack([n @ rot(-right).T, (n[::-1] * reflect) @ rot(left).T, axle])
    return Path(points, normals, radius, strain)


def mesh(left=0, right=0):
    curve = pose(left, right)
    # Offset the display surface by 1 micron to keep inside chords of
    # the polygonal contact arcs clear of the nominal contact radii.
    r = curve.radius
    phi = np.arange(SECTION) * (2 * pi / SECTION)
    xy = curve.points[:, None, :] + curve.normals[:, None, :] * (
        0.001 + r * np.cos(phi)[None, :, None]
    )
    z = np.broadcast_to(Z + r * np.sin(phi), xy.shape[:2])
    vertices = np.dstack((xy, z)).reshape(-1, 3)
    a = np.arange(len(vertices)).reshape(-1, SECTION)
    b = np.roll(a, -1, axis=0)
    c, d = np.roll(b, -1, axis=1), np.roll(a, -1, axis=1)
    faces = np.stack([a, b, c, a, c, d], axis=2).reshape(-1, 3)
    return tm.Trimesh(vertices, faces, process=False)


@lru_cache(maxsize=128)
def local(total):
    body = mesh(0, total)
    solid = md.Manifold(md.Mesh(body.vertices.astype("f4"), body.faces.astype("u4")))
    assert solid.status() == md.Error.NoError and solid.volume() > 0
    return solid


def ring(left=0, right=0):
    return local(left + right).rotate((0, 0, left))
