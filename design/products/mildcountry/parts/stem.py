"""Print one black rail and loop with two paint recesses. Local +Z faces front."""

from functools import lru_cache

from design.components.joints.keyed import StemJoint, along_y
from design.components.joints.rail import DEFAULT_RAIL
from design.core.geometry import prism

from . import thumb_loop

SIDE = thumb_loop.SIDE
PANEL = 3.2  # Distance from center plane to the floor of the triangular panel
DEPTH = 0.60
FLOOR = PANEL - DEPTH


def profiles(spec):
    """Engraving outlines in the stem's print coordinates."""
    return thumb_loop.marks(spec)[1:]


def _marks(spec, height):
    """Extrude outwards from each engraving floor."""
    logo, size = profiles(spec)
    return prism(logo, height, SIDE + FLOOR) + prism(
        size, height, SIDE - FLOOR - height
    )


@lru_cache(None)
def _blank(spec, rail):
    """Cache the unengraved solid separately to preserve V2.3 triangulation."""
    joint = StemJoint.for_spec(spec, center=SIDE)
    body = along_y(rail.stem_outline(), -joint.stop, -joint.shoulder - 0.5, SIDE)
    body += joint.tongue()
    body += thumb_loop.loop(spec)
    body -= joint.rail_bore() + joint.nut_trap()
    badge = thumb_loop.marks(spec)[0]
    body -= prism(badge, 1, SIDE + PANEL) + prism(badge, 1, SIDE - PANEL - 1)
    return body


@lru_cache(None)
def stem(spec, rail=DEFAULT_RAIL):
    return _blank(spec, rail) - _marks(spec, DEPTH + 0.2)


@lru_cache(None)
def paint(spec):
    """Optional finish in the viewer. The print has no extra filament volumes."""
    return _marks(spec, 0.08)
