"""Rigid finger gauges for the trigger. Millimeters, in the front view.

The gauges pass through the full depth of the part. Their center height is
the first tangent to the actual printed surface when lowered toward the
loop. Cable and crimp gaps use conservative projected capsules.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from design.components.hardware import wire
from design.components.joints.rail import DEFAULT_RAIL
from design.products.mildcountry.parts import trigger, wires

DIAMETERS = (18, 20, 22)
CENTER = 28.5  # gauge center either side of the stem axis


@dataclass(frozen=True)
class Seat:
    diameter: int
    height: float
    contact: float


def seat(solid, side, diameter, center=CENTER):
    """Maximize contact height along each projected edge of the trigger mesh."""
    mesh = solid.to_mesh()
    vertices = mesh.vert_properties[:, :2].astype(float)
    vertices[:, 0] *= side
    edges = mesh.tri_verts
    a = vertices[edges.ravel()]
    b = vertices[np.roll(edges, -1, axis=1).ravel()]
    radius = diameter / 2
    # The end points include vertical edges. For sloping edges the extremum
    # can be in the interior, at the point tangent to the circle.
    x, y = vertices.T
    mask = abs(x - center) <= radius
    x, y = x[mask], y[mask]
    dx, dy = (b - a).T
    valid = abs(dx) > 1e-9
    m = dy[valid] / dx[valid]
    tx = center + radius * m / np.hypot(1, m)
    u = (tx - a[valid, 0]) / dx[valid]
    ty = a[valid, 1] + u * dy[valid]
    inside = (u > 0) & (u < 1)
    x, y = np.r_[x, tx[inside]], np.r_[y, ty[inside]]
    heights = y + np.sqrt(np.maximum(0, radius**2 - (x - center) ** 2))
    i = heights.argmax()
    return Seat(diameter, float(heights[i]), float(x[i]))


@lru_cache(None)
def seats(rail=DEFAULT_RAIL):
    return tuple(seat(trigger.trigger(rail), 1, d) for d in DIAMETERS)


def shelf():
    """Distance from the outer edge of the flared port to the rounded tip."""
    return (
        trigger.PAD_END
        + trigger.TIP_RADIUS
        - (wires.LEVEL + wire.PAIR + wires.FLARE_RADIUS)
    )


def clearance(seated, center_y, routes, tubes):
    """Lower bound per diameter for clearance to any wire or formed crimp."""
    points = np.array(
        [(s * CENTER, center_y + g.height) for g in seated for s in (-1, 1)]
    )
    starts, ends, radii = [], [], []
    for name, route in routes.items():
        path = route[:, [2, 1]]
        starts.extend(path[:-1])
        ends.extend(path[1:])
        radii.extend([wire.WIRE / 2] * (len(path) - 1))
        for frame in tubes[name]:
            center = frame[[2, 1], 3]
            half = frame[[2, 1], 2] * (wire.ENVELOPE[1] / 2)
            starts.append(center - half)
            ends.append(center + half)
            radii.append(wire.ENVELOPE[0] / 2)
    start = np.array(starts)
    delta = np.array(ends) - start
    offset = points[:, None, :] - start
    t = np.sum(offset * delta, axis=2) / np.maximum(1e-15, (delta**2).sum(axis=1))
    gap = np.linalg.norm(offset - np.clip(t, 0, 1)[:, :, None] * delta, axis=2) - radii
    return gap.min(axis=1).reshape(-1, 2).min(axis=1) - np.array(
        [g.diameter / 2 for g in seated]
    )
