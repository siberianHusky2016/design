"""Idealized rubber loop on the outer tangent envelope of three circular seats.

The centerline is an offset of the contact perimeter. Constant rubber volume
and uniform extension give a round section at each position. This geometry
does not predict local strain, friction, material aging or return force.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import acos, pi, radians, sin, sqrt

import manifold3d as md
import numpy as np
import trimesh as tm

ID, CORD = 11.0, 1.0
Z = 0.80
AXLE_R, PEG_R, ARM = 4.60, 1.10, 8.50
CLOCK = 12.0
FREE = pi * (ID + CORD)
GAMMA = acos((AXLE_R - PEG_R) / ARM)
SIDE = sqrt(ARM**2 - (AXLE_R - PEG_R) ** 2)
ARC_STEPS = (48, 48, 128)
SECTION = 16


def unit(angle):
    return np.stack((np.cos(angle), np.sin(angle)), axis=-1)


def peg(sign, angle):
    return ARM * unit(radians(90.0 - sign * (CLOCK + angle)))


def length_base(total):
    half = radians(CLOCK + total / 2)
    assert half + GAMMA < pi
    return (
        2 * SIDE
        + 2 * ARM * sin(half)
        + 2 * PEG_R * (GAMMA + half)
        + 2 * AXLE_R * (pi - GAMMA - half)
    )


def section(base):
    radius = CORD / 2
    for _ in range(14):
        length = base + 2 * pi * radius
        radius = CORD / 2 * sqrt(FREE / length)
    return radius, length / FREE - 1


@dataclass(frozen=True)
class Path:
    points: np.ndarray
    normals: np.ndarray
    radius: float
    strain: float


@lru_cache(maxsize=128)
def pose(left=0, right=0):
    radius, strain = section(length_base(left + right))
    ar = radians(90 - CLOCK - right)
    al = radians(90 + CLOCK + left)
    mid = (ar + al) / 2
    spans = [
        (peg(1, right), PEG_R, ar - GAMMA, mid),
        (peg(-1, left), PEG_R, mid, al + GAMMA),
        (np.zeros(2), AXLE_R, al + GAMMA, ar - GAMMA + 2 * pi),
    ]
    centers, normals = [], []
    for (center, seat, start, end), steps in zip(spans, ARC_STEPS, strict=True):
        n = unit(np.linspace(start, end, steps + 1))
        centers.append(center + n * (seat + radius))
        normals.append(n)
    return Path(np.vstack(centers), np.vstack(normals), radius, strain)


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
