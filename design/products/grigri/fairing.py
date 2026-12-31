"""Black rear housing and captive white pivot seat for the desk model.

The rear face prints flat on the bed. The offset peg locates the housing on
the chassis. The same 25 mm M3 screw size now fits all three pivots.
"""

from functools import lru_cache

from shapely import LineString
from shapely.affinity import rotate, scale, translate

from design.core.geometry import circle, hexagon, turn

from . import markings
from . import model as m

PEG = (50.5, 35.5)
PILOT = (51.45, 29.7)
FACE = 2.8
# Clearance follows the full folded handle sweep at the cam stop. Keep the
# left edge outside the rotational envelope of the lower spring cartridge.
PLAN = m.outline(
    [
        (54.0, 24.45),
        (56.6, 25.6),
        (57.35, 30.75),
        (54.45, 43.9),
        (49.6, 56.2),
        (42.65, 64.5),
        (34.65, 69.1),
        (29.5, 69.0),
        (24.6, 66.0),
        (20.25, 61.25),
        (17.3, 55.6),
        (16.55, 50.25),
        (18.5, 45.4),
        (23.7, 40.9),
        (30.8, 35.75),
        (39.6, 30.6),
        (47.25, 26.4),
    ],
    196,
)


def logo():
    # A rear observer sees X reversed. Make P the top letter as on the back
    # of the reference, using the connected six-letter mark from the cam.
    word = translate(markings.pretzl(), -18.68, -45.44)
    word = rotate(word, -186, origin=(0, 0))
    return translate(scale(word, -1.16, 1.16, origin=(0, 0)), 41.1, 43.9)


def locate(chassis):
    return chassis - m.cylinder(PEG, 4.5, 11.4, 14.65)


@lru_cache(None)
def shell():
    body = m.slab(PLAN, FACE, 11.8, 1.02, 2.55)
    # Molded panel seam, screw recess and dark-on-dark maker's mark.
    seam = PLAN.buffer(-2.7) - PLAN.buffer(-3.53)
    button = circle(5.15, *PILOT)
    seam -= button.buffer(0.62)
    rim = button - button.buffer(-0.59)
    slot = LineString([(-1.44, 0), (1.44, 0)]).buffer(0.34)
    cross = translate(rotate(slot | rotate(slot, 90), -20), *PILOT)
    body -= m.slab(seam | rim | cross, 2.4, 3.4)
    body -= m.slab(logo(), 2.4, 3.4)
    # The white insert has a circular flange and a keyed inner face.
    body -= m.cylinder(m.C, 12.0, 2.4, 4.2)
    body -= hexagon(8.92, 3.8, 2.6).translate((*m.C, 0))
    body -= m.cylinder(m.C, 3.6, 6.1, 12)
    body += m.cylinder(PEG, 4.0, 11.4, 14.0)
    body += m.md.Manifold.cylinder(0.4, 2, 1.6, 64).translate((*PEG, 14))
    return m.Part("11 Rear housing", body, "#141414", lift=-18)


@lru_cache(None)
def insert():
    # The rim stands proud of the screw tip. The M3 nut seats at Z=5.4.
    rim = turn(
        [
            (0, 1.6),
            (4.88, 1.6),
            (5.4, 2.12),
            (5.66, 2.55),
            (5.75, 3.1),
            (5.75, 4.2),
            (0, 4.2),
        ]
    ).translate((*m.C, 0))
    rim += hexagon(8.46, 2.4, 4).translate((*m.C, 0))
    rim -= hexagon(5.95, 4, 1.4).translate((*m.C, 0))
    rim -= m.cylinder(m.C, 3.6, 5.2, 7)
    return m.Part("13 Rear pivot seat", rim, "#ffffff", lift=-32)
