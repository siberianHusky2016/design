"""BlockDiamond sleeve. Millimeters, local Z from the fixed seat to the moving collar.

Only the unloaded sleeve is a print part. The shorter poses prescribe evenly
distributed closure for a motion study, not the solution of an elasticity model.
"""

from functools import lru_cache
from math import pi, sqrt

import manifold3d as md
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient

FREE = 28.4
INSTALLED = 27.0
STROKE = 3.9073
CLOSED = INSTALLED - STROKE
OD = 16.8
ID = 9.6
GUIDE = 8.0
BAND = 3.0
RIM = 2.2
TURNS = 4
MEAN_RADIUS = (OD + ID) / 4
BED_FLAT = 7.8
ROOF = 5.2
SHOULDER = 11.45
SECTION_COUNT = 144
GAP_FREE = (FREE - 2 * RIM - TURNS * BAND) / (TURNS + 1)
SOLID = FREE - TURNS * GAP_FREE


def gap(length: float) -> float:
    """Clear axial slit in the regular winding. End slots taper to a radius."""
    return GAP_FREE - (FREE - length) / TURNS


@lru_cache(maxsize=1)
def _annulus():
    # Print horizontally on the -Y flat. The shoulders add at most one mm
    # laterally per mm of build height. The bore closes with a short flat bridge.
    r = OD / 2
    inner = ID / 2 / np.cos(pi / SECTION_COUNT)
    blank = Point(0, 0).buffer(r, quad_segs=SECTION_COUNT // 4)
    flat = SHOULDER - BED_FLAT
    mask = Polygon(
        [
            (-r, r),
            (-r, r - SHOULDER),
            (-flat, -BED_FLAT),
            (flat, -BED_FLAT),
            (r, r - SHOULDER),
            (r, r),
        ]
    )
    shoulder = inner / sqrt(2)
    bridge = inner * sqrt(2) - ROOF
    roof = Polygon(
        [(-shoulder, shoulder), (-bridge, ROOF), (bridge, ROOF), (shoulder, shoulder)]
    )
    hole = Point(0, 0).buffer(inner, quad_segs=SECTION_COUNT // 4).union(roof)
    outline = orient(blank.intersection(mask).difference(hole))
    return md.CrossSection(
        [np.asarray(r.coords)[:-1] for r in (outline.exterior, *outline.interiors)]
    )


def _slit(length):
    """Sweep a through-slot. Round both dead ends in the developed mean surface."""
    half = gap(length) / 2
    # Stop just short of a mathematically coincident pair of vertices at each cap.
    cap = np.linspace(0, pi / 2 - 0.002, 17)[1:]
    tail = half * np.sin(cap) / MEAN_RADIUS
    sweep = 2 * pi * TURNS
    t = np.r_[
        -tail[::-1], np.linspace(0, sweep, SECTION_COUNT * TURNS + 1), sweep + tail
    ]
    dz = (
        half * np.r_[np.cos(cap[::-1]), np.ones(SECTION_COUNT * TURNS + 1), np.cos(cap)]
    )
    z = RIM + GAP_FREE / 2 + t * (BAND + 2 * half) / (2 * pi)
    # Offset the seam from the angular facets of the outside wall.
    a = t[:, None] + pi / SECTION_COUNT
    radii = np.array([ID / 2 - 1, OD / 2 + 1, OD / 2 + 1, ID / 2 - 1])
    xyz = np.stack(
        (
            np.cos(a) * radii,
            np.sin(a) * radii,
            z[:, None] + dz[:, None] * [-1, -1, 1, 1],
        ),
        axis=-1,
    )
    i = np.arange(4 * (len(t) - 1)).reshape(-1, 4)
    j = np.roll(i, -1, axis=1)
    faces = np.vstack(
        (
            np.stack((i, i + 4, j + 4), axis=-1).reshape(-1, 3),
            np.stack((i, j + 4, j), axis=-1).reshape(-1, 3),
            [[0, 1, 2], [0, 2, 3]],
            np.array([[0, 2, 1], [0, 3, 2]]) + len(t) * 4 - 4,
        )
    )
    cut = md.Manifold(
        md.Mesh(xyz.reshape(-1, 3).astype("float32"), faces.astype("uint32"))
    )
    assert cut.status() == md.Error.NoError and cut.volume() > 0
    return cut


@lru_cache(maxsize=16)
def sleeve(length: float = FREE) -> md.Manifold:
    """Solid in its local coordinate frame. Both ends are flat seats."""
    if not CLOSED - 0.02 <= length <= FREE + 0.001:
        raise ValueError("Length lies outside the proposed sleeve travel.")
    body = _annulus().extrude(length) - _slit(length)
    assert body.status() == md.Error.NoError and not body.is_empty()
    return body


def mesh(length: float = FREE) -> trimesh.Trimesh:
    """Fresh triangle mesh for visualization or export."""
    raw = sleeve(length).to_mesh()
    result = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)
    assert result.is_volume and result.body_count == 1
    return result


def bed_mesh() -> trimesh.Trimesh:
    """Free spring on its long flat, local Z along the printer's X axis."""
    spring = mesh()
    spring.apply_transform(
        np.array(
            [[0, 0, 1, -FREE / 2], [1, 0, 0, 0], [0, 1, 0, BED_FLAT], [0, 0, 0, 1]]
        )
    )
    return spring
