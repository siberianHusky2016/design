"""Contact curves for the two smaller Study 12 heads.

All points are local to the left pivot until the final translation. Blue
retains its original logarithmic tread. Red and Orange use the same opening
and closing spans as Study 11 over a longer angular sweep.
"""

from functools import lru_cache

import numpy as np
from scipy.interpolate import CubicHermiteSpline
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon

from design.components.hardware import wire
from design.core.geometry import circle

from ... import model as m
from .. import cam


def contact_curve(spec):
    # D is distance from pivot to the vertical tangent after a clockwise
    # rotation theta. Its envelope in the rotor frame is D*n + D'*tangent.
    # The gentler initial narrowing on Red leaves stock around the upper port.
    t = np.linspace(0, 1, 151)
    sweep = np.deg2rad(spec.sweep)
    theta = sweep * t
    start = spec.span / 2 + cam.H
    end = spec.closed_span / 2 + cam.H
    power = spec.contact_power
    distance = start - (start - end) * t**power
    derivative = -power * (start - end) * t ** (power - 1) / sweep
    normal = np.c_[np.cos(theta), np.sin(theta)]
    tangent = np.c_[-np.sin(theta), np.cos(theta)]
    return distance[:, None] * normal + derivative[:, None] * tangent


def tread(spec, contact):
    # Continue with a round toe below the released tangent and a smooth
    # transition from the closing tangent to the original crown at 104°.
    start = spec.span / 2 + cam.H
    toe = np.linspace(np.deg2rad(-21.5), 0, 45)
    x, y = contact[-1]
    crown = np.linspace(np.arctan2(y, x), np.deg2rad(104), 181)
    slope = 0.28
    radius = (
        start * np.hypot(1, slope) * np.exp(-slope * (crown[-1] + np.arctan(slope)))
    )
    turn = np.deg2rad(spec.sweep) - crown[0]
    blend = CubicHermiteSpline(
        crown[[0, -1]], np.log([np.hypot(x, y), radius]), [-np.tan(turn), -slope]
    )
    return np.vstack(
        (
            start * np.c_[np.cos(toe), np.sin(toe)][:-1],
            contact,
            (np.exp(blend(crown))[:, None] * np.c_[np.cos(crown), np.sin(crown)])[1:],
        )
    )


@lru_cache(None)
def outline(spec):
    if spec.contact_power is None:
        return cam.outline(spec)
    contact = contact_curve(spec)
    arc = tread(spec, contact)
    rotor = Polygon(np.vstack(([0.0, 0.0], arc)))
    tip = cam.stud(spec, 0) + [cam.H, 0]
    tab = LineString([tip, 0.42 * tip + [1.05, 0]]).buffer(2.88, quad_segs=24)
    slot = cam.pitch_slot(spec)
    blank = (
        (rotor | tab | circle(10.2) | slot.buffer(1.38))
        .buffer(1.05, quad_segs=12)
        .buffer(-1.05, quad_segs=12)
    )
    blank = m.fillet(blank, 0.76)
    ports = LineString(
        [
            cam.eye(spec, 0) + s * wire.PAIR * cam.axis(spec, 0) + [cam.H, 0]
            for s in m.SIDES
        ]
    )
    edge = LineString(arc)
    # Leave both endpoint tangents, seat walls and the cable land intact.
    for d in np.linspace(1.5, edge.length - 1, spec.grooves):
        pt = np.array(edge.interpolate(d).coords[0])
        if min(np.linalg.norm(pt - p) for p in (contact[0], contact[-1])) < 1.2:
            continue
        pt += 0.15 * pt / np.linalg.norm(pt)
        center = Point(pt)
        if (
            center.distance(blank.exterior) < 0.4
            and center.distance(ports) > 2.18
            and center.distance(slot) > 1.73
        ):
            blank -= circle(1.13, *pt)
    # Keep the crown windows on the original bearing lands. Trim them inward
    # where the new tread approaches the old window wall.
    pivot = circle(6.46)
    base = blank - slot - pivot
    old = affinity.translate(cam.outline(spec), xoff=cam.H)
    for interior in old.interiors:
        hole = Polygon(interior)
        if hole.intersects(slot) or hole.intersects(pivot):
            continue
        window = hole.intersection(blank.buffer(-1.5)).buffer(-0.4).buffer(0.4)
        if window.area > 4:
            base -= window
    assert base.geom_type == "Polygon" and base.is_valid
    return affinity.translate(base, xoff=-cam.H)
