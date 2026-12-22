"""Single-piece Red #2 stem and thumb loop, before their mating features.

Dimensions in mm in assembly coordinates. The head is at +Y and the logo at +Z.
"""

import numpy as np
from shapely.geometry import Polygon, box

from cams.Toytem.src import toytem as t
from shared.cams import model as m
from shared.cams.contours import bezier, rounded, rounded_plate, symmetric

SHOULDER_Y = -109.5
SIDE_RADIUS = 1.14


def rail_base():
    """Open the stepped guide to the lower end so both triggers slide in."""
    window = t.outer_window()
    axle = m.circle(8.6)
    outline = t.press_ext()

    # Retain the running profiles at the upper stop. A peaked roof closes
    # the 11.8 mm channel on the upright print. The 6.6 mm neck slots keep
    # a short flat at Y = -61 so the trigger centres stop at Y = -64.
    track = rounded(-5.9, -125, 5.9, -57.6, 4.9)
    vault = Polygon(
        [(-5.9, -65), (5.9, -65), (5.9, -61.48), (0, -55.58), (-5.9, -61.48)]
    )
    neck = m.slot(0, -64.3, -125, 6.6)
    flat = Polygon(
        [(-3.3, -65), (3.3, -65), (3.3, -63.3), (1, -61), (-1, -61), (-3.3, -63.3)]
    )

    web = outline & box(-30, SHOULDER_Y, 30, 10)
    rail = m.prism(web - track - window, 5.6, -2.8)
    # Round the outer edges before trimming to keep the shoulder flat.
    face = rounded_plate(outline & box(-30, -119.5, 30, 10), 3.6, SIDE_RADIUS)
    face = face.trim_by_plane((0, 1, 0), SHOULDER_Y)
    cutter = m.prism(window, 5, -1)
    for j in range(1, 6):
        dh = 0.8 * j / 6
        cutter += m.prism(window.buffer(0.8 - np.sqrt(0.8**2 - dh**2)), 0.9, 2.8 + dh)
    face -= cutter + m.prism(neck, 4, -0.2) + m.prism(t.ribbing(), 0.55, 3.2)
    front = face.translate((0, 0, 2.8))
    rail += front + front.mirror((0, 0, 1))
    rail -= m.prism(vault, 5.6, -2.8)
    return rail - m.prism(axle | flat, 16, -8)


def eye(side):
    # Local X is world depth. Transverse aperture ends in a peaked roof.
    right = [(0, -124.8)]
    right.extend(bezier(right[-1], (7.9, -124.8), (10.4, -127.3), (10.4, -133)))
    right.append((10.4, -150.0))
    right.extend(bezier(right[-1], (10.4, -155.0), (4.8, -161.0), (0, -161.0)))
    hole = [(0, -138.7)]
    hole.extend(bezier(hole[-1], (4.6, -138.7), (6.2, -140.1), (6.2, -144.1)))
    hole.append((6.2, -149.5))
    hole.extend(bezier(hole[-1], (6.2, -150.55), (6.03, -150.87), (5.4, -151.5)))
    hole.append((1.25, -155.65))
    hole.extend(bezier(hole[-1], (0.83, -156.07), (0.55, -156.25), (0, -156.25)))
    part = rounded_plate(symmetric(right) - symmetric(hole), 4.8, 1.04, 1.4)
    return part.transform(t.side_pose(side)[:3])


def saddle_base():
    # Continue the stem flare and both edge rounds across the shoulder.
    # Trimming after rounding keeps the contact face flat with no raised ledge.
    edge = [(0, -94)]
    edge.extend(
        (x, y) for x, y in t.press_ext().exterior.coords if x > 0 and -125.2 <= y <= -94
    )
    edge.extend(bezier(edge[-1], (19.1, -127.06), (20.0, -128.5), (21.2, -128.6)))
    edge.append((21.2, -137.4))
    edge.extend((x, t.arc_y(x)) for x in np.linspace(19.1, 0, 33))
    half = rounded_plate(symmetric(edge), 6.4, SIDE_RADIUS)
    half = half.trim_by_plane((0, -1, 0), -SHOULDER_Y)
    bridge = half + half.mirror((0, 0, 1))
    for side in (-1, 1):
        bridge += eye(side)
    bridge -= m.prism(t.marking(), 0.85, 5.8)
    # This central tab closes the guide at the 18 mm travel limit.
    return bridge + m.prism(box(-3, -112, 3, -103), 8, -4)


def inlays():
    """Paint fills for the viewer, excluded from the printed part count."""
    accent = m.prism(t.marking(), 0.56, 5.8)
    letters = sorted(accent.decompose(), key=lambda p: p.bounding_box()[0])
    return [(f"TOYTEM inlay {i}", "ink", p) for i, p in enumerate(letters, 1)]
