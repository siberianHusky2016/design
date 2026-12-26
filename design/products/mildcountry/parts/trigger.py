"""Shared trigger and flush lettering. Local +Z faces the front of the cam."""

from functools import lru_cache

from shapely import affinity, box

from design.components.joints.rail import DEFAULT_RAIL
from design.core.geometry import post, prism, rounded_plate
from design.products.mildcountry import profiles as m

from .wires import trigger_ports, wing_tool

INLAY_DEPTH = 0.60


@lru_cache(None)
def trigger(rail=DEFAULT_RAIL):
    """Complete physical part. The flush letters do not change the envelope."""
    outline = m.trigger_profile()
    # Preserve the central profile and both stop faces while rounding the tips.
    profile = m.soften(outline, 2.2) | (outline & box(-21, -9, 21, 9))
    profile |= box(-7.8, -7, 7.8, -4)
    shell = rounded_plate(profile, 2 * m.TRIGGER, 2.0, 1.8)
    guide = rail.trigger_opening()
    shell -= prism(guide, 22).rotate((90, 0, 0)).translate((0, 11, m.TRIGGER))
    for side in (-1, 1):
        for h in (-1, 1):
            shell -= trigger_ports().transform(wing_tool(side, h)[:3])
        for x, y in [(23.5, 0.27), (26.5, 0.86), (29.5, 2.12)]:
            shell -= post(1.6, 19, -0.5).translate((side * x, y, 0))
    return shell


@lru_cache(None)
def trigger_materials(rail=DEFAULT_RAIL):
    """Two aligned volumes in one print. The wordmark fills the top three layers."""
    # Keep all 11 letters on the flat face, clear of the rounded wing edges.
    tag = affinity.translate(m.label("MILDCOUNTRY", 2.44, 1.44, 2.04, 0.56), yoff=-2.94)
    body = trigger(rail)
    # Use the exact top plane of the loft so the first material has no skin
    # over the second one after the mesh is converted to single precision.
    ink = prism(tag, INLAY_DEPTH, body.bounding_box()[-1] - INLAY_DEPTH)
    assert (ink - body).volume() < 1e-6
    return [
        ("Trigger", "White", body - ink),
        ("MILDCOUNTRY", "Black", ink),
    ]
