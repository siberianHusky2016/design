"""Display hardware and checks for the desk model. No clip is in the print files."""

from functools import lru_cache

import manifold3d as md
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq
from shapely import Point

from design.core.geometry import mesh_of, turn

from . import model as m

BAR = 10.0
MID = (11.8 + 34.8) / 2
ORIGIN = np.array([*m.E, MID])
ANGLE = np.deg2rad(26)
DOWN = np.array([np.sin(ANGLE), -np.cos(ANGLE), 0.0])
THROUGH = np.array([0.0, 0.0, 1.0])
SIDE = np.cross(THROUGH, DOWN)
NOSE, FOOT = np.array([24.0, 23.0]), np.array([17.0, 65.0])


def point(p):
    return ORIGIN + p[0] * THROUGH + p[1] * DOWN


def tube(path, radii):
    """Circular sections perpendicular to the curved spine of the display clip."""
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    left = tangent[:, :1] * DOWN - tangent[:, 1:] * THROUGH
    theta = np.arange(64) * np.pi / 32
    positions = np.array([point(x) for x in path])
    xyz = positions[:, None, :] + np.asarray(radii)[:, None, None] * (
        np.cos(theta)[None, :, None] * left[:, None, :]
        + np.sin(theta)[None, :, None] * SIDE
    )
    idx = np.arange(len(path) * len(theta)).reshape(len(path), -1)
    a, b = idx[:-1], idx[1:]
    c, d = np.roll(a, -1, axis=1), np.roll(b, -1, axis=1)
    faces = np.stack([a, c, d, a, d, b], axis=-1).reshape(-1, 3)
    for loop in (idx[0, ::-1], idx[-1]):
        faces = np.vstack(
            [faces, np.column_stack([np.full(62, loop[0]), loop[1:-1], loop[2:]])]
        )
    shape = md.Manifold(md.Mesh(xyz.reshape(-1, 3).astype("f4"), faces.astype("u4")))
    assert shape.status() == md.Error.NoError and shape.volume() > 0
    return shape


def bend(knots, tangents):
    knots = np.array(knots)
    t = np.r_[0, np.linalg.norm(np.diff(knots, axis=0), axis=1).cumsum()]
    return CubicSpline(t, knots, bc_type=tuple((1, np.array(v)) for v in tangents))(
        np.linspace(0, t[-1], 128)
    )


def spine():
    # The straight section crosses both moving and fixed faces. The bends,
    # gate and collar outside the opening also take part in the clearance test.
    top = bend(
        [NOSE, (24, 14), (21, 6), (16, 1.2), (11.7, 0)], [(0.165, -0.986), (-1, 0)]
    )
    back = bend(
        [
            (-11.7, 0),
            (-18, 1.7),
            (-24, 8),
            (-26, 18),
            (-24.8, 38),
            (-21, 64),
            (-15, 78),
            (-6, 83),
            (6, 82),
            (14, 76),
            FOOT,
        ],
        [(-1, 0), (0.165, -0.986)],
    )
    path = np.vstack([top, [0.0, 0.0], back])
    return tube(path, np.full(len(path), BAR / 2))


def gate(profile):
    direction = point(FOOT) - point(NOSE)
    direction /= np.linalg.norm(direction)
    v = np.cross(SIDE, direction)
    frame = np.column_stack([v, SIDE, direction, point(NOSE)])
    return turn(profile).transform(frame)


@lru_cache(None)
def parts():
    length = np.linalg.norm(FOOT - NOSE)
    stem = gate(
        [
            (0, 0),
            (4.6, 0),
            (4.6, 0.8),
            (4.1, 1.3),
            (4.1, length - 1.3),
            (4.6, length - 0.8),
            (4.6, length),
            (0, length),
        ]
    )
    collar = [(4.15, 5), (6.4, 5), (7, 5.65), (7, 8.2)]
    for i in range(8):
        z = 8.2 + 1.7 * i
        collar.extend([(6.6, z + 0.4), (6.6, z + 0.7), (7, z + 1.1), (7, z + 1.7)])
    collar.extend([(7, 24.2), (6.25, 25), (4.15, 25)])
    return [
        m.Part("10 mm display clip", spine(), "#84939e", "clip"),
        m.Part("Clip gate", stem, "#39424c", "clip"),
        m.Part("Clip collar", gate(collar), "#eb7629", "clip"),
    ]


def records():
    return [
        {
            "name": p.name,
            "mesh": mesh_of(p.body),
            "color": p.color,
            "group": p.group,
            "material": "metal",
            "explode": [0, 0, 0],
            "inside": False,
        }
        for p in parts()
    ]


def check(kit=None, hardware=None, *, unfold=m.UNFOLD, cam_limit=m.cam_limit):
    """Check both plates, the entire example clip and cover retention."""
    if kit is None:
        kit = m.kit()
    chassis, cover = kit[0], kit[7]
    assembly = [*kit, *(m.hardware() if hardware is None else hardware)]
    gauge = m.cylinder(m.E, 12.0, -3, 47)
    gap = min(gauge.min_gap(p.body, 3) for p in [chassis, cover])
    assert gap > 0.80
    # A bent section must clear the center of the long opening too. A
    # circular arc can feed along its own radius in the indicated plane.
    # This is a clearance gauge, not a fit claim for every gate or nose.
    theta = np.deg2rad(np.linspace(-76, 76, 141))
    path = np.c_[20 * np.sin(theta), 20 * (1 - np.cos(theta)) - 2.75]
    hook = tube(path, np.full(len(theta), BAR / 2))
    hook = hook.translate(-ORIGIN).rotate((0, 0, 69)).translate(ORIGIN)
    bend_gap = min(hook.min_gap(p.body, 3) for p in assembly)
    assert bend_gap > 0.6, bend_gap
    clip_clearance = 10.0
    for element in parts():
        mesh_of(element.body)
        for part in assembly:
            clip_clearance = min(clip_clearance, element.body.min_gap(part.body, 10))
    assert clip_clearance > 0.6, clip_clearance
    # Exercise the lever in both frames while the example clip stays fixed.
    # Other moving components travel with the cam around the main axle.
    handle = kit[1].body
    for h in np.linspace(0, unfold, 30):
        arm = handle.translate((*-m.H, 0)).rotate((0, 0, h)).translate((*m.H, 0))
        for a in (0, cam_limit(h) / 2, cam_limit(h)):
            placed = arm.translate((*-m.C, 0)).rotate((0, 0, -a)).translate((*m.C, 0))
            for element in parts():
                assert (placed ^ element.body).volume() < 1e-5

    # In the rotating plate frame the clip bar moves counterclockwise.
    # Solve for the first tangency to the unflared section of the aperture.
    def clearance(angle):
        x, y = m.E - m.P
        c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
        pt = Point(m.P + [c * x - s * y, s * x + c * y])
        return m.EYE.boundary.distance(pt) - BAR / 2 if m.EYE.contains(pt) else -BAR / 2

    angle = brentq(clearance, 0, 10)
    assert 0 < angle < 4.0
    for delta, collision in [(-0.12, False), (0.12, True)]:
        swept = (
            cover.body.translate((*-m.P, 0))
            .rotate((0, 0, -angle - delta))
            .translate((*m.P, 0))
        )
        volume = (swept ^ parts()[0].body).volume()
        assert (volume > 1e-4) == collision, (angle, delta, volume)
    print(
        f"12 mm gauge clearance {gap:.2f} mm. Curved gauge clearance {bend_gap:.2f} mm. Display clip clearance {clip_clearance:.2f} mm. "
        f"Centered {BAR:g} mm bar stops cover at {angle:.2f}°."
    )


if __name__ == "__main__":
    check()
