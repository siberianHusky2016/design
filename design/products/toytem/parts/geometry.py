"""Exact Toytem CAD primitives. All post dimensions here use radii."""

from math import sqrt

import manifold3d as md
import numpy as np
from manifold3d import Manifold as M
from scipy.interpolate import CubicSpline
from shapely import LineString

from design.products.toytem.interfaces import (
    BED,
)
from shared.cams.contours import rounded_plate


def post(radius, lo, hi, x=0, y=0, sides=64):
    return M.cylinder(hi - lo, radius, radius, sides).translate((x, y, lo))


def along_y(radius, bottom, top, x, z, end=None):
    return (
        M.cylinder(top - bottom, radius, radius if end is None else end, 40)
        .rotate((-90, 0, 0))
        .translate((x, bottom, z))
    )


def cut(shape, lo, hi):
    contours = []
    for polygon in getattr(shape, "geoms", [shape]):
        for i, ring in enumerate([polygon.exterior, *polygon.interiors]):
            forward = ring.is_ccw == (i == 0)
            contours.append(np.asarray(ring.coords)[:-1][:: 1 if forward else -1])
    return md.CrossSection(contours).extrude(hi - lo).translate((0, 0, lo))


def yz(solid):
    # Sketch XY -> assembly -Z,Y. Local print Z -> assembly X.
    return solid.rotate((0, 90, 0))


def smooth(points, n=120):
    points = np.asarray(points)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    return CubicSpline(d, points, bc_type="natural")(np.linspace(0, d[-1], n))


def mirrored(solid, x=1, z=1):
    return solid.scale((x, 1, z))


def _body(profile, depth, top, foot):
    # Common bed plane. The moving trigger straddles the slim slotted rails.
    return yz(rounded_plate(profile, depth, top, foot).translate((0, 0, BED)))


def _capsule(points, radius, depth, fillet):
    shape = LineString(points).buffer(radius, quad_segs=16)
    return _body(shape, depth, fillet, fillet)


def _ease(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def loft(rings):
    """Join equal, counterclockwise XY sections in ascending Z."""
    rings = np.asarray(rings, dtype="f4")
    n, k, _ = rings.shape
    a = np.arange(n * k).reshape(n, k)[:-1]
    b = np.roll(a, -1, axis=1)
    caps = [
        md.triangulate([rings[i, :, :2].astype(float)], allow_convex=False)
        for i in (0, -1)
    ]
    faces = np.vstack(
        [
            np.stack([a, b, a + k], axis=-1).reshape(-1, 3),
            np.stack([b, b + k, a + k], axis=-1).reshape(-1, 3),
            caps[0][:, ::-1],
            caps[1] + (n - 1) * k,
        ]
    )
    solid = M(md.Mesh(rings.reshape(-1, 3), faces.astype("u4")))
    assert solid.status() == md.Error.NoError and solid.volume() > 0
    return solid


def hex_post(flats, lo, hi):
    return post(flats / sqrt(3), lo, hi, sides=6).rotate((0, 0, 30))


def rot(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[c, -s], [s, c]])


def level(solid):
    return solid.translate((0, 0, -solid.bounding_box()[2]))
