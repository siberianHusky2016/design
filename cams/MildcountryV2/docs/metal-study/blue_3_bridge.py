"""Fixed upper stem for the MildCountry V2.1 Blue #3 design study, in mm.

The bridge spans Z along the axles. The trigger travels down the negative Y
axis. Keep the axle faces, socket and stop independent of the outer profile.
"""

from math import pi

import manifold3d as md
import numpy as np
from shapely.geometry import box

# isort: split
from cams.MildcountryV2.src import model
from shared.cams.model import pose, post, prism, rounded_plate

STOP = 62.4
HALF = 5.2
PITCH = 14.6
DEPTH = 1.2


def profile(distance):
    """Half depth, half width and corner radius of a section below the axles."""
    if distance < 15:
        # Curve off the bearing block and join the circular neck tangentially.
        t = np.clip((15 - distance) / 11, 0, 1)
        return 5 + 6.2 * t**2, 5 + 0.2 * t**2, 5 - 3.9 * t**2
    t = np.clip((distance - 23) / 7, 0, 1)
    blend = t * t * (3 - 2 * t)
    return 5 + 1.3 * blend, 5 + 0.2 * blend, 5 - blend


def _section(distance, rays):
    """Sample the boundary along common rays, including at the circular neck."""
    hx, hz, radius = profile(distance)
    corner = np.array([hx, hz]) - radius
    # Intersect a ray with the flat faces or the circular corner between them.
    uv = np.abs(rays)
    extent = np.array([hx, hz])
    flat = np.min(extent / np.maximum(uv, 1e-12), axis=1)
    arc = np.all(flat[:, None] * uv > corner, axis=1)
    along = uv[arc] @ corner
    flat[arc] = along + np.sqrt(np.maximum(0, radius**2 - corner @ corner + along**2))
    x, z = (rays * flat[:, None]).T
    return np.column_stack([x, np.full(len(x), -distance), z + HALF])


def _neck():
    theta = np.arange(96) * (2 * pi / 96)
    rays = np.column_stack([np.cos(theta), np.sin(theta)])
    sections = np.r_[np.linspace(4, 15, 23), np.linspace(23, 30, 15), STOP]
    vertices = np.concatenate([_section(d, rays) for d in sections])
    count = len(rays)
    layer = np.arange(len(sections) - 1)[:, None] * count
    a = layer + np.arange(count)
    b = np.roll(a, -1, axis=1)
    c, d = b + count, a + count
    caps = np.arange(1, count - 1)
    cap = np.c_[caps * 0, caps, caps + 1]
    faces = np.vstack(
        [
            np.stack([a, b, c], -1).reshape(-1, 3),
            np.stack([a, c, d], -1).reshape(-1, 3),
            cap[:, ::-1],
            cap + len(vertices) - count,
        ]
    )
    return md.Manifold(md.Mesh(vertices.astype("f4"), faces.astype("u4")))


def bridge(*, fit=0.15):
    """One body with an unmarked neck, two release windows and two B seats."""
    x = PITCH / 2
    bar = model.stroke([(-x, 0), (x, 0)], 5.95)
    body = rounded_plate(bar, 2 * HALF, 0.65, 0.45) + _neck()
    y = -STOP
    body -= prism(box(-3.3, y + 3, 3.3, y + 29.8), 7.6, HALF - 3.8)
    depth = 3 + fit
    width = 3.55 + fit
    body -= prism(box(-depth, y - 1, depth, y + 3.01), 2 * width, HALF - width)
    window = model.soften(box(-3.85, y + 22.25, 3.85, y + 31.55), 0.52)
    body -= prism(window, 2 * HALF + 1, -0.5)
    for direction in (-1, 1):
        # B carries the inner lobe on both sides. A has no lobe seats here.
        face = 0 if direction == 1 else 2 * HALF
        pocket = post(8.7, DEPTH) + md.Manifold.cylinder(0.15, 4.5, 4.35, 64)
        body -= pocket.transform(pose(x, 0, face, side=direction)[:3])
    for side in (-1, 1):
        body -= post(6.05, 14, -1).translate((side * x, 0, 0))
        floor = 0 if side < 0 else 2 * HALF - DEPTH
        body -= post(7.9, 1.15).transform(pose(side * x, 0, floor, side=-side)[:3])
    return body
