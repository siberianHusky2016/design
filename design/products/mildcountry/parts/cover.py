"""Removable screw access cover. The visible face prints against the bed."""

from functools import lru_cache

import manifold3d as md
import numpy as np

from design.components.joints.keyed import StemJoint
from design.core.geometry import turn

FACE = 1.2
RIM = 4.5
DEPTH = 4.8
GRIP = 0.08  # Nominal radial squeeze at the four spring fingers.
LAND = 3.6  # Start of the contact band, measured from the back of the face.


@lru_cache(None)
def cover(*, seated=False):
    """Print four split fingers. Use their compressed envelope for assembly."""
    bore = StemJoint.tunnel / 2
    # The flange stops at the bridge. A bevel below the edge admits a nail.
    disk = turn(
        [(0, 0), (RIM - 0.2, 0), (RIM, 0.2), (RIM, 0.8), (RIM - 0.4, FACE), (0, FACE)]
    )
    # The fingers flex toward the hollow center. A short contact band and
    # tapered nose keep the full pilot from dragging along the driver tunnel.
    sleeve = turn(
        [
            (2.30, -0.1),
            (3.62, -0.1),
            (3.62, 0),
            (3.50, 0.30),
            (3.50, LAND - 0.60),
            (bore + GRIP, LAND),
            (bore + GRIP, LAND + 0.4),
            (3.44, DEPTH),
            (2.50, DEPTH),
            (2.50, 0.30),
            (2.30, 0),
        ]
    )
    slot = md.Manifold.cube((2.8, 10, 12), center=True)
    fingers = sleeve - slot - slot.rotate((0, 0, 90))
    if seated:
        # Approximate the inward movement through the contact band. Allow
        # 0.01 mm for the different polygon facets of the bore and pilot.
        def compress(points):
            p = np.array(points)
            t = np.clip(p[:, 2] / LAND, 0, 1)
            travel = (GRIP + 0.01) * t**2 * (3 - t) / 2
            radii = np.linalg.norm(p[:, :2], axis=1)
            p[:, :2] *= (1 - travel / radii)[:, None]
            return p

        fingers = fingers.warp_batch(compress)
    return disk + fingers.translate((0, 0, FACE))
