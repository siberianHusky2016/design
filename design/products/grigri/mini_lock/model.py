"""Two printable halves. Coordinates in mm, face +Z, keyring at the low Y end.

Hold the back fixed. Lower the front with its eye 7.8 mm below the back's
eye, then move it in +Y until the eyes align. A short catch on the upper
socket resists reverse travel. The three rigid shoulders take the pull-off
load. Fit the ordinary metal split ring through both halves after locking.
"""

from functools import lru_cache

import numpy as np
from shapely import Point, box
from shapely.geometry.polygon import orient

from design.core.geometry import turn
from design.products.toytem.parts.geometry import loft

from .. import mini
from .. import model as m

SEAM = mini.SCALE_BASE
STUDS = ((7.5, 8.0), (20.35, 15.45), (11.45, 26.4))
TRAVEL = 7.8
STEM, HEAD, ENTRY = 1.90, 3.10, 3.45  # radii
NECK, TIP, DEPTH = 1.6, 3.6, 4.0
PLAY = 0.20
ARM_X, WIDTH, HEIGHT = 2.10, 1.30, 1.2
ROOT, END = -10.2, 2.85
TOOTH_X, TOOTH_Y, TOOTH_R = 2.18, 1.72, 0.85
OUTSIDE = 4.35
BLACK, WHITE, ORANGE = "#141414", "#FFFFFF", "#FF9016"


@lru_cache(None)
def split():
    back, cam, shell = m.miniature(projecting=True)
    # Keep the three rear pivot faces in the back, and the whole spine in
    # the white core. No seam relies on printing PLA directly onto PETG.
    black, white = (back.body + cam.body).split_by_plane((0, 0, -1), -SEAM)
    return black, white, shell.body


def stud():
    # A 0.16 mm lip followed by a printable flare instead of a flat shelf.
    return turn(
        [
            (0, -0.35),
            (STEM, -0.35),
            (STEM, NECK),
            (STEM + 0.16, NECK),
            (HEAD, 2.8),
            (HEAD, TIP - 0.2),
            (HEAD - 0.2, TIP),
            (0, TIP),
        ]
    )


def track():
    # Capsule sweeps the entire stud motion. The lower lip prints directly
    # on the bed. The roof bridges the 6.9 mm cavity, without trapped support.
    stations = [
        (-0.2, STEM + PLAY + 0.20),
        (0, STEM + PLAY + 0.20),
        (0.2, STEM + PLAY),
        (1.4, STEM + PLAY),
        (1.6, STEM + PLAY + 0.12),
        (2.8, HEAD + PLAY + 0.05),
        (DEPTH, HEAD + PLAY + 0.05),
    ]
    rings = []
    for z, radius in stations:
        arc = np.linspace(0, np.pi, 41)
        xy = np.c_[np.cos(arc), np.sin(arc)] * radius
        xy = np.vstack([xy + [0, TRAVEL], -xy])
        rings.append(np.c_[xy, np.full(len(xy), z)])
    return loft(rings) + m.cylinder((0, TRAVEL), 2 * ENTRY, -0.2, DEPTH)


def relief():
    # Clearance behind, beside and above the leaf. Rounded cuts at the
    # fixed end avoid a sharp slit. Keep a broad anchor behind the root.
    plan = box(1.07, ROOT, OUTSIDE, END + 0.95).buffer(-0.44).buffer(0.44)
    return m.slab(plan, -0.2, HEIGHT + 1.0)


def catch(deflection=0.0):
    # The short in-plane leaf flexes across X. Only its round nose touches
    # the stem. Its free end faces the large port.
    arm = box(ARM_X, ROOT - 0.5, ARM_X + WIDTH, END)
    nose = Point(TOOTH_X, TOOTH_Y).buffer(TOOTH_R, quad_segs=24)
    plan = (arm | nose).buffer(0.25).buffer(-0.45).buffer(0.2)
    xy = np.array(orient(plan.segmentize(0.35)).exterior.coords)[:-1]
    # Euler-Bernoulli cantilever shape for the contact check and the viewer.
    t = np.maximum(0, (xy[:, 1] - ROOT) / (TOOTH_Y - ROOT))
    shape = np.where(t < 1, t * t * (3 - t) / 2, 1 + 1.5 * (t - 1))
    xy[:, 0] += deflection * shape
    return loft([np.c_[xy, np.full(len(xy), z)] for z in (0, HEIGHT)])


def place(solid, point):
    return solid.translate((*point, SEAM))


@lru_cache(None)
def fixed_parts():
    black, white, orange = split()
    button, slot = stud(), track()
    for point in STUDS:
        black += place(button, point)
        white -= place(slot, point)
    white -= place(relief(), STUDS[-1])
    return black, white, orange


def halves():
    black, white, orange = fixed_parts()
    return black, white + place(catch(), STUDS[-1]), orange


def flex(offset):
    """Approximate travel of the catch nose as the round stem passes."""
    d = (TOOTH_R + STEM) ** 2 - (offset - TOOTH_Y) ** 2
    return max(0.0, float(np.sqrt(max(0, d))) - TOOTH_X + 0.03)
