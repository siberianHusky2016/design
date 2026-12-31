"""Wide, grooved white casting for the PRETZL desk model. Dimensions in mm."""

import numpy as np
from shapely import LineString, Polygon
from shapely.geometry.polygon import orient

from design.core.geometry import hexagon, turn
from design.products.toytem.parts.geometry import loft

from . import markings
from . import model as m

FRONT = 28.6
BACK = 16.2
GULLY = 2.6


def letters():
    """Keep the joined black inlay flush with the bed-facing surface."""
    return m.Part(
        "06 PRETZL",
        m.slab(markings.pretzl(), FRONT - 0.6, FRONT),
        "#141414",
        "rotor",
        24,
    )


def _casting(plan):
    # Follow the normal to the original silhouette. Taper the channel out
    # near the solid heel, so the drive pin keeps a broad attachment.
    path = orient(plan.simplify(0.006))
    xy = np.array(path.exterior.coords)[:-1]
    sides = np.roll(xy, -1, axis=0) - xy
    normals = sides[:, ::-1] * [-1, 1] / np.linalg.norm(sides, axis=1)[:, None]
    previous = np.roll(normals, 1, axis=0)
    inset = (previous + normals) / (1 + (previous * normals).sum(1)[:, None])
    t = np.clip((xy[:, 1] - 20) / 17, 0, 1)
    depth = GULLY * t * t * (3 - 2 * t)

    # Each lip rolls into the groove. The front round ends in a 45-degree
    # tangent at the bed. The reverse slope out of the groove stays below
    # 0.8 mm of horizontal travel per mm of build height.
    rings = []

    def add(z, amount):
        points = xy + inset * np.broadcast_to(amount, len(xy))[:, None]
        assert Polygon(points).is_valid
        rings.append(np.c_[points, np.full(len(xy), z)])

    radius = 1.1
    for a in np.linspace(np.pi / 2, 0, 9)[:-1]:
        add(BACK + radius * (1 - np.sin(a)), radius * (1 - np.cos(a)))
    for t in np.linspace(0, 1, 41):
        z = BACK + radius + t * (FRONT - BACK - 2 * radius)
        add(z, depth * np.sin(np.pi * t) ** 2)
    for a in np.linspace(0, np.pi / 4, 5)[1:]:
        add(FRONT - radius * (1 - np.sin(a)), radius * (1 - np.cos(a)))
    add(FRONT, radius * (2 - np.sqrt(2)))
    return loft(rings)


def cam(plan):
    """Keep the original bearing heights and drive key inside the wider rim."""
    body = _casting(plan)
    # The central land and O-ring retain their original axial clearance.
    body -= m.cylinder(m.C, 25.6, 15.8, 17.4)
    body -= m.cylinder(m.C, 9.7, 16, 29)
    # Recess the M3 washer into the new face. The existing screw and
    # washer sit at the same height on the fixed axle as in the flat cam.
    dish = turn([(0, 25.4), (6.45, 25.4), (6.45, 28.1), (7.05, 28.7), (0, 28.7)])
    body -= dish.translate((*m.C, 0))
    body += m.cylinder(m.C + m.band.peg(1, 0), 2.2, 16.0, 17.6)
    body += m.cylinder(m.xy(m.C, m.PIN_RADIUS, m.PIN_ANGLE), m.PIN_D, 13, 17.6)
    body += m.cylinder(m.H, 13.4, 11.4, 17.6)
    body += m.slab(m.drive_key(), 9.8, 11.6)
    body -= m.cylinder(m.H, 3.55, 9, 29)
    body -= hexagon(5.95, FRONT - 22.8 + 0.2, 22.8).translate((*m.H, 0))
    body -= m.slab(markings.pretzl(), FRONT - 0.6, FRONT + 0.2)
    outline = plan.buffer(-2.7) - plan.buffer(-3.8)
    body -= m.slab(outline, FRONT - 0.6, FRONT + 0.2)
    heel = LineString([(7.1, 23), (8.1, 18.8), (14, 17)]).buffer(1.3)
    return body - m.slab(heel, FRONT - 0.9, FRONT + 0.2)
