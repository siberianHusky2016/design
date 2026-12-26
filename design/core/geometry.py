"""Product-independent CAD primitives. Distances in millimeters, angles in degrees."""

from dataclasses import dataclass
from math import cos, pi, radians, sin

import manifold3d as md
import numpy as np
import trimesh
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from shared.cams.contours import rounded_plate  # noqa: F401


def circle(d, x=0, y=0):
    return Point(x, y).buffer(d / 2, quad_segs=24)


def slot(x, y0, y1, d):
    return LineString([(x, y0), (x, y1)]).buffer(d / 2, quad_segs=24)


def prism(shape, h, z=0):
    """Extrude one or more closed planar regions, including through holes."""
    shape = shape.simplify(0.002, preserve_topology=True)
    if shape.geom_type == "MultiPolygon":
        return md.Manifold.batch_boolean(
            [prism(poly, h, z) for poly in shape.geoms], md.OpType.Add
        )
    assert shape.is_valid and not shape.is_empty, shape.geom_type
    shape = orient(shape)
    paths = [np.asarray(r.coords)[:-1] for r in (shape.exterior, *shape.interiors)]
    return md.CrossSection(paths).extrude(h).translate((0, 0, z))


def post(d, h, z=0, hole=0):
    p = circle(d)
    if hole:
        p -= circle(hole)
    return prism(p, h, z)


def mesh(solid):
    """Triangulate a solid or a multibody inlay without resampling."""
    assert solid.status() == md.Error.NoError and not solid.is_empty()
    raw = solid.to_mesh()
    out = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)
    assert out.is_watertight and out.is_volume and out.is_winding_consistent
    return out


def mesh_of(solid):
    """A printed part must be a single body."""
    out = mesh(solid)
    assert out.body_count == 1
    return out


def pose(x=0.0, y=0.0, z=0.0, a=0.0, side=1, mirror=1):
    """Planar angle in degrees, optional reflections to mount a part underside up."""
    c, s = cos(radians(a)), sin(radians(a))
    return np.array(
        [
            [mirror * c, -mirror * s, 0.0, x],
            [s, c, 0.0, y],
            [0.0, 0.0, side, z],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )


@dataclass
class Item:
    name: str
    solid: object
    matrix: np.ndarray
    color: str
    group: str

    def placed(self):
        return mesh_of(self.solid).apply_transform(self.matrix)


def turn(vertices):
    """Revolve a radius/height profile about local Z."""
    return md.Manifold.revolve(md.CrossSection([np.asarray(vertices, dtype=float)]), 64)


def hexagon(af, h, z=0):
    """Hexagonal prism specified by its width across flats."""
    r = af / (3**0.5)
    return prism(
        Polygon([(r * cos(i * pi / 3), r * sin(i * pi / 3)) for i in range(6)]), h, z
    )
