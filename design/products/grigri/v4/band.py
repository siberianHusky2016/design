"""A single uncrossed elastic around two posts and one hub.

The loop follows the convex outer tangents. A uniform round cord conserves
volume as it stretches. No prediction of force, friction or fatigue.
"""

from dataclasses import dataclass
from math import acos, degrees, pi, radians

import manifold3d as md
import numpy as np
import trimesh as tm

from design.products.keychains.alpine.oring_b.band import section, unit

from .. import model as m

ORBIT, HUB, POST = 8.8, 3.4, 2.2
START = 41.0
GAMMA = acos((HUB - POST) / ORBIT)


@dataclass
class Band:
    center: np.ndarray
    fixed_angle: float
    sign: int
    z: float
    travel: float

    @property
    def fixed(self):
        return m.xy(self.center, ORBIT, self.fixed_angle)

    def moving(self, angle):
        return m.xy(self.center, ORBIT, self.fixed_angle + self.sign * (START + angle))

    def section(self, angle):
        # Above twice gamma the span between the posts touches the hub.
        # The path would then cease to lengthen, losing restoring torque.
        half = radians(START + angle) / 2
        assert 0 < half < GAMMA, (angle, 2 * degrees(GAMMA) - START)
        length = (
            2 * np.sqrt(ORBIT**2 - (HUB - POST) ** 2)
            + 2 * ORBIT * np.sin(half)
            + 2 * POST * (GAMMA + half)
            + 2 * HUB * (pi - GAMMA - half)
        )
        return section(length)

    def mesh(self, angle):
        f = radians(self.fixed_angle)
        b = f + self.sign * radians(START + angle)
        a0, a1 = sorted((f, b))
        mid = (a0 + a1) / 2
        radius, _ = self.section(angle)
        points, normals = [], []
        for center, r, start, end, steps in (
            (self.center + ORBIT * unit(a0), POST, a0 - GAMMA, mid, 56),
            (self.center + ORBIT * unit(a1), POST, mid, a1 + GAMMA, 56),
            (self.center, HUB, a1 + GAMMA, a0 - GAMMA + 2 * pi, 112),
        ):
            n = unit(np.linspace(start, end, steps))
            points.append(center + (r + radius + 0.0015) * n)
            normals.append(n)
        theta = np.arange(16) * (pi / 8)
        xy = np.vstack(points)[:, None] + np.vstack(normals)[:, None] * (
            radius * np.cos(theta)[None, :, None]
        )
        z = np.broadcast_to(self.z + radius * np.sin(theta), xy.shape[:2])
        vertices = np.dstack((xy, z)).reshape(-1, 3)
        a = np.arange(len(vertices)).reshape(-1, len(theta))
        b = np.roll(a, -1, axis=0)
        c, d = np.roll(b, -1, axis=1), np.roll(a, -1, axis=1)
        faces = np.stack([a, b, c, a, c, d], axis=2).reshape(-1, 3)
        return tm.Trimesh(vertices, faces, process=False)

    def solid(self, angle):
        mesh = self.mesh(angle)
        return md.Manifold(md.Mesh(mesh.vertices.astype("f4"), mesh.faces.astype("u4")))
