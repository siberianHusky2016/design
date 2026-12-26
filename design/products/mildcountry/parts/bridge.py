"""Two bearing seats, a neck and a socket for the axial stem screw."""

from functools import lru_cache
from math import pi

import manifold3d as md
import numpy as np

from design.components.joints.keyed import StemJoint
from design.core.geometry import pose, post, rounded_plate, turn

from . import head

SIDE = head.FIT.bridge_half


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
    return np.column_stack([x, np.full(len(x), -distance), z + SIDE])


def _neck(stop):
    theta = np.arange(96) * (2 * pi / 96)
    rays = np.column_stack([np.cos(theta), np.sin(theta)])
    sections = np.r_[
        np.linspace(4, 15, 23), np.linspace(23, 30, 15), max(62.4, stop + 1)
    ]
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
    blank = md.Manifold(md.Mesh(vertices.astype("f4"), faces.astype("u4")))
    return blank.trim_by_plane((0, 1, 0), -stop)


@lru_cache(None)
def bridge(spec):
    """Prepare a size-specific bridge. The cylindrical bosses turn in the seats."""
    joint = StemJoint.for_spec(spec, center=SIDE)
    bar = head.backing(5.95)
    neck = _neck(joint.stop)
    # Blend additional wall thickness around the long screwdriver passage.
    sleeve = turn(
        [(0, 16.4), (4.95, 16.4), (5.65, 21), (5.65, 25), (5.18, 32), (0, 32)]
    )
    neck += sleeve.rotate((90, 0, 0)).translate((0, 0, SIDE))
    body = rounded_plate(bar, 2 * SIDE, 0.65, 0.45) + neck
    for side in (-1, 1):
        face = SIDE * (1 + side)
        pocket = head.bearing_pocket()
        body -= pocket.transform(pose(head.HALF, 0, face, side=-side)[:3])
        body -= post(head.FIT.shaft + 0.25, 2 * SIDE + 3.6, -1).translate(
            (side * head.HALF, 0, 0)
        )
        floor = 0 if side < 0 else 2 * SIDE - head.SEAT
        body -= post(
            round(head.FIT.collar + 2 * head.FIT.radial_clearance, 8),
            head.FIT.collar_depth,
        ).transform(pose(side * head.HALF, 0, floor, side=-side)[:3])
    body -= joint.bore(joint.tunnel, -8, joint.head_seat)
    body -= joint.bore(joint.passage, joint.head_seat - 0.2, joint.stop + 1)
    return body - joint.socket()
