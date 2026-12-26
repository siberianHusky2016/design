"""Shared silver wire, crimp tubes and paired return ports. Units are millimeters.

The cutting tool and the centerline use the same pitch, depth and bend radius.
The tube envelope allows for deformation after crimping.
"""

from functools import lru_cache
from math import cos, pi, sin

import manifold3d as md
import numpy as np
from shapely import LineString

from design.core.geometry import post, prism

WIRE = 0.61
BLANK = 180.0
PAIR = 2.18  # half the distance between the centers of two ports
PORT = 1.6
ARCH = 1.85
HEAD_TURN = 3.4
WING_TURN = 3.5
STRANDS = 0.63
TAIL = 1.0
TUBE = (1.8, 1.3, 2.0)  # outside diameter, bore and length of a #2 crimp
ENVELOPE = (2.4, 2.6)  # assumed maximum diameter and length after crimping


@lru_cache(None)
def ports(turn):
    """Subtractive tool. Wire enters at Z=0, U-turn is on the far face."""
    cutter = prism(
        LineString([(-PAIR, 0), (PAIR, 0)]).buffer(PORT / 2, quad_segs=10), 6, turn
    )
    # Preserve the cylindrical crown underneath the turn.
    crown = (
        post(2 * (PAIR - PORT / 2), 6, -3).rotate((90, 0, 0)).translate((0, 0, turn))
    )
    cutter -= crown
    for sign in (-1, 1):
        bore = post(PORT, turn + 1.2, -1)
        lead = md.Manifold.cylinder(1.0, 1.55, PORT / 2, 56).translate((0, 0, -0.32))
        cutter += (bore + lead).translate((sign * PAIR, 0, 0))
    return cutter


def axes_matrix(x, y, z, p):
    result = np.eye(4)
    result[:3, :] = np.column_stack([x, y, z, p])
    return result


def arc(centre, lateral, inward, r=ARCH):
    # From the positive leg, over the rounded saddle to the negative leg.
    return [
        centre + r * (cos(t) * lateral + sin(t) * inward)
        for t in np.linspace(0, pi, 29)
    ]


def upper_leg(point, normal, end):
    """Travel into the lobe from a barrel through a quarter turn in the gap."""
    delta = end - point
    rise = np.dot(delta, normal)
    direction = delta - rise * normal
    direction /= np.linalg.norm(direction)
    return [
        point + rise * ((1 - cos(t)) * direction + sin(t) * normal)
        for t in np.linspace(0, pi / 2, 17)
    ]


def marks(p, blank=BLANK):
    """Mark tube centers on both passes. Split extra blank length equally."""
    assert p.shape == (102, 3)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    b = TUBE[2] / 2 + TAIL
    # The upper end pass goes from the tail to the inner face (0→1).
    # The main passes are full tube lengths (65→66 and 67→68).
    # The lower return goes from the inner face to the tail (100→101).
    stations = np.array([b, (s[65] + s[66]) / 2, (s[67] + s[68]) / 2, s[-1] - b])
    return stations + (blank - s[-1]) / 2, s[-1]
