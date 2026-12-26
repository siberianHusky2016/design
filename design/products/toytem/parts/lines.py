"""Beadalon cable paths for the Toytem tabletop family, in assembly mm.

The pull line is a single continuous path with a short tail at each end.
Use sight lines through the guide mouths. The exact shape at the edge of a
hole, crimp deformation and friction are unknown.
"""

import manifold3d as md
import numpy as np

from design.components.hardware.wire import ENVELOPE as CRIMP
from design.components.hardware.wire import WIRE
from design.products.toytem.interfaces import (
    ANCHOR_LANES,
    BASE,
    CRIMP_OFFSET,
    EXIT,
    GAP,
    GUIDE,
    LANES,
    LEAD_Z,
    PITCH,
    PULL,
    PULL_X,
    PULL_Y,
    RETURN_Y,
    RETURN_Z,
    RING,
    ROWS,
    SIDE,
    STEEL,
    THICK,
    TURN_Y,
    WIRE_SPACING,
)
from design.products.toytem.motion import (
    angles,
    bottom_distance,
    port,
    top_distance,
)
from design.products.toytem.parts.geometry import (
    rot,
)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def tube(points, diameter, n=10):
    """Closed, parallel-transport tube, half-angle tangents at the bends."""
    points = np.array(points, dtype=float)
    d = unit(np.diff(points, axis=0))
    tangents = np.vstack((d[0], unit(d[:-1] + d[1:]), d[-1]))
    u = np.empty_like(tangents)
    u[0] = unit(np.cross(tangents[0], np.eye(3)[np.argmin(abs(tangents[0]))]))
    for i in range(1, len(points)):
        a, b = tangents[i - 1], tangents[i]
        u[i] = u[i - 1] - (u[i - 1] @ b) / (1 + a @ b) * (a + b)
    v = np.cross(tangents, u)
    theta = np.arange(n) * 2 * np.pi / n
    rings = points[:, None, :] + diameter / 2 * (
        np.cos(theta)[None, :, None] * u[:, None, :]
        + np.sin(theta)[None, :, None] * v[:, None, :]
    )
    p = np.arange(len(points) * n).reshape(-1, n)[:-1]
    q = np.roll(p, -1, axis=1)
    ends = np.arange(1, n - 1)
    cap = np.c_[ends * 0, ends, ends + 1]
    triangles = np.vstack(
        (
            np.stack((p, q, p + n), axis=-1).reshape(-1, 3),
            np.stack((p + n, q, q + n), axis=-1).reshape(-1, 3),
            cap[:, ::-1],
            cap + n * (len(points) - 1),
        )
    )
    return md.Manifold(
        md.Mesh(rings.reshape(-1, 3).astype("f4"), triangles.astype("u4"))
    )


def route(t, j, side=1, inner_face=None, tilt=0.0):
    """One of two mirror-related lanes on each side of the axle.

    Line exits are on the exposed side of each lobe. A U through a recessed
    bridge on the opposite face keeps the neighbouring lobe clear. Each lead
    stays in the eye plane up to its crimp, then runs to the guide.
    """
    h = ROWS[j][0]
    lane = LANES[j]
    # Work as though every cam were the +Z outer lobe. Reflect only at the end.
    reflect = np.array((h, 1, side))
    mat = rot(angles(t, tilt, side)[j])
    nominal = BASE + GAP + j * (THICK + RING + 2 * GAP)
    face = nominal if inner_face is None else inner_face
    # Both U-legs and their crimp move with the lobe during axial float.
    eye_lane = ANCHOR_LANES[j] + face - nominal
    anchor = np.r_[mat @ PULL, eye_lane]
    horizontal = np.r_[mat[:, 0], 0]
    z = np.array([0, 0, 1.0])
    mouth = np.array([-PULL_X, GUIDE, lane])
    exit = np.array([-PULL_X, EXIT, lane])
    apex = port(j, side, t, tilt) * reflect
    upper, lower = unit((mouth - anchor) * [1, 1, 0]), unit(apex - exit)
    # Two parallel passes inside each tube, 0.64 mm apart. The upper crimp
    # pivots with the lobe loop. The lower one follows the trigger.
    across = np.array([-upper[1], upper[0], 0])
    # Cable turns back in the wing plane. Tilt both through-holes with the bar.
    a = np.radians(tilt * side)
    out = np.array([0.0, -np.sin(a), np.cos(a)])
    down = np.array([0.0, -np.cos(a), -np.sin(a)])
    delta = (RETURN_Z - LEAD_Z) * out + (PULL_Y - RETURN_Y) * down
    left = unit(delta - lower * (delta @ lower))
    top = anchor + upper * top_distance(angles(t, tilt, side)[j])
    low = apex - lower * bottom_distance(t, tilt, side, j)
    top_axis = top - across * (WIRE_SPACING / 2)
    low_axis = low + left * (WIRE_SPACING / 2)

    def barrel(mid, axis):
        return [mid + axis * sign * CRIMP[1] / 2 for sign in (-1, 1)]

    lead = [
        top + upper * 2.3 - across * WIRE_SPACING,
        top - upper * CRIMP_OFFSET - across * WIRE_SPACING,
    ]
    # Wire runs from the short tail through the lobe, around the pocket, then
    # back along the actual tensile path. First drill is left in local XY.
    center = anchor + z * (face + 2.42 - eye_lane)
    lead.append(anchor - horizontal * (PITCH / 2))
    for a in np.linspace(0, np.pi, 13):
        lead.append(center - PITCH / 2 * (horizontal * np.cos(a) + z * np.sin(a)))
    lead += [
        anchor + horizontal * (PITCH / 2),
        top - upper * CRIMP_OFFSET,
        top + upper * CRIMP_OFFSET,
        mouth,
        exit,
        low - lower * CRIMP_OFFSET,
        low + lower * CRIMP_OFFSET,
        apex,
    ]
    # Both holes pass through the sloping shoulder. Their exits open into
    # a common underside trough. The return mouth sits lower on the slope.
    r = (RETURN_Z - LEAD_Z) / 2
    for a in np.linspace(0, np.pi, 13):
        lead.append(
            apex + out * (r - r * np.cos(a)) + down * (PULL_Y - TURN_Y + r * np.sin(a))
        )
    lead += [
        apex + delta,
        low + lower * CRIMP_OFFSET + left * WIRE_SPACING,
        low - lower * 2.3 + left * WIRE_SPACING,
    ]
    return {
        label: np.asarray(points) * reflect
        for label, points in (
            ("wire", lead),
            ("upper crimp", barrel(top_axis, upper)),
            ("lower crimp", barrel(low_axis, lower)),
        )
    }


def crimp_spacing(lane):
    """Open center-to-center length along the cable through the guide."""
    path = route(0, lane)["wire"]
    return float(
        np.linalg.norm(np.diff(path[18:22], axis=0), axis=1).sum() + 2 * CRIMP_OFFSET
    )


def parts(t, tilt=0):
    for sign, side in SIDE:
        for j, (_, row) in enumerate(ROWS):
            label = f"{side} {row}"
            paths = route(t, j, sign, tilt=tilt)
            for key, color, d in (
                ("wire", "#c8c9c7", WIRE),
                ("upper crimp", STEEL, CRIMP[0]),
                ("lower crimp", STEEL, CRIMP[0]),
            ):
                yield f"Line · {label} {key}", color, tube(paths[key], d), (0, 0, 0)
