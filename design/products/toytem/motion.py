"""Cable-length solver for the fixed pull eyes and shared rocking grip."""

from functools import lru_cache

import numpy as np
from scipy.optimize import brentq

from design.products.toytem.interfaces import (
    ANCHOR_LANES,
    CRIMP_OFFSET,
    EXIT,
    GUIDE,
    LANES,
    LEAD_X,
    LEAD_Z,
    LOWER_MARK,
    MAX_TILT,
    PITCH,
    PIVOT_Y,
    PULL,
    PULL_X,
    PULL_Y,
    RADIUS,
    RAIL_X,
    RETURN_Y,
    RETURN_Z,
    ROWS,
    STROKE,
    UPPER_MARK,
    WIRE_SPACING,
)
from design.products.toytem.parts.geometry import (
    rot,
)


def reach(deg):
    return np.linalg.norm(rot(deg) @ PULL - [-PULL_X, GUIDE])


def rocker_point(point, t, tilt):
    pivot = np.array([0, PIVOT_Y, 0])
    result = np.asarray(point, dtype=float) - pivot
    result[..., 1:] = result[..., 1:] @ rot(tilt).T
    return result + pivot + [0, -STROKE * t, 0]


def rocker(solid, t, tilt):
    return (
        solid.translate((0, -PIVOT_Y, 0))
        .rotate((tilt, 0, 0))
        .translate((0, PIVOT_Y - t * STROKE, 0))
    )


def differential(tilt):
    return RADIUS * np.sin(np.radians(tilt))


def pin_travel(t, tilt, side):
    return STROKE * t + side * differential(tilt)


def tilt_limit(t):
    return min(MAX_TILT, np.degrees(np.arcsin(STROKE * min(t, 1 - t) / RADIUS)))


def port(j, side, t, tilt):
    h = ROWS[j][0]
    return rocker_point((RAIL_X - h * LEAD_X, PULL_Y, side * LEAD_Z), t, tilt)


def lower(t, tilt=0, side=1, j=0):
    return np.linalg.norm(
        port(j, side, t, tilt) - [-ROWS[j][0] * PULL_X, EXIT, side * LANES[j]]
    )


def _eye_legs(a, d):
    # Distance from the two rotating lobe holes to parallel legs at the
    # crimp. d is measured along the live wire from the midpoint of the eye.
    mat = rot(a)
    u = np.array([-PULL_X, GUIDE]) - mat @ PULL
    u /= np.linalg.norm(u)
    v = np.array([-u[1], u[0]])
    h = PITCH / 2 * mat[:, 0]
    return np.linalg.norm(d * u + h - WIRE_SPACING * v) + np.linalg.norm(d * u - h)


EYE_LENGTH = _eye_legs(0, UPPER_MARK - CRIMP_OFFSET)


@lru_cache(maxsize=32768)
def top_distance(a):
    # Two nearly collinear legs. Newton corrections use the tangent
    # projected on the line, then the loop length is checked independently.
    mat = rot(a)
    u = np.array([-PULL_X, GUIDE]) - mat @ PULL
    u /= np.linalg.norm(u)
    c = PITCH / 2 * (u @ mat[:, 0])
    b = PITCH / 2 * (u[0] * mat[1, 0] - u[1] * mat[0, 0])
    d = UPPER_MARK - CRIMP_OFFSET
    for _ in range(3):
        p = np.hypot(d + c, b - WIRE_SPACING)
        q = np.hypot(d - c, b)
        d -= (p + q - EYE_LENGTH) / ((d + c) / p + (d - c) / q)
    return d + CRIMP_OFFSET


def _leg_projections(t, tilt, side, j):
    v = port(j, side, t, tilt) - [-ROWS[j][0] * PULL_X, EXIT, side * LANES[j]]
    out = np.array(
        [0.0, -side * np.sin(np.radians(tilt)), side * np.cos(np.radians(tilt))]
    )
    down = np.array([0.0, -np.cos(np.radians(tilt)), -np.sin(np.radians(tilt))])
    delta = (RETURN_Z - LEAD_Z) * out + (PULL_Y - RETURN_Y) * down
    c = v @ delta / np.linalg.norm(v)
    return c, np.sqrt(delta @ delta - c * c) - WIRE_SPACING


@lru_cache(None)
def eye_length(j):
    u, v = _leg_projections(0, 0, 1, j)
    d = LOWER_MARK - CRIMP_OFFSET
    return d + np.hypot(d + u, v)


def bottom_distance(t, tilt, side, j):
    # Solve d + hypot(d + u, v) = fixed length of both legs above the wing.
    u, v = _leg_projections(t, tilt, side, j)
    total = eye_length(j)
    return CRIMP_OFFSET + (total * total - u * u - v * v) / (2 * (total + u))


def upper_span(a, j):
    # The straight free run after the crimp can move inboard. Leave both
    # strands inside the ferrule parallel to one another on the lobe side.
    return np.hypot(
        reach(a) - top_distance(a) - CRIMP_OFFSET, ANCHOR_LANES[j] - LANES[j]
    )


@lru_cache(maxsize=4096)
def angles(t, tilt, side):
    # All three segments (two eyes and the span between crimps) must
    # retain their lengths. Solve each of the four leads independently.
    values = []
    for j in range(2):
        extra = lower(t, tilt, side, j) - lower(0, 0, side, j)
        extra += LOWER_MARK - bottom_distance(t, tilt, side, j)
        values.append(
            brentq(
                lambda a, change=extra, lane=j: (
                    upper_span(0, lane) - upper_span(a, lane) - change
                ),
                -8,
                79,
            )
        )
    return tuple(values)


def angle(t):
    return np.mean(angles(t, 0, 1))
