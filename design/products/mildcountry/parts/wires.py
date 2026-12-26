"""Port locations and wire routing for the MildCountry sliding trigger.

Local Z points along the axles in the assembled head. In the trigger's local
print coordinates the same direction is X. All lengths are in millimeters.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np

from design.components.hardware import wire
from design.products.mildcountry import profiles as m

from . import head, lobe

FLARE_RADIUS = 1.55
LEVEL = 14.5  # Trigger port pair center, measured along the axles.
INNER_FACE, _, OUTER_FACE = (round(z, 8) for z in head.stack())
# The inward pull otherwise places the 2.4 mm crimp envelope too close to
# the inner lobe. Position the upper loop toward the outside of the gap.
EYE_OFFSET = 0.60
EYE_LEVEL = (INNER_FACE + OUTER_FACE) / 2 + EYE_OFFSET
UPPER = 10.0
LOWER = 12.0
marks = wire.marks
lobe_tool = lobe.lobe_tool


def wing_tool(side, h):
    # In trigger bed coordinates Z points toward the front, Y toward the head.
    # Along each lane the two through ports are spread left/right.
    return np.array(
        [
            [side, 0, 0, side * LEVEL],
            [0, 0, -1, 0],
            [0, 1, 0, m.TRIGGER - h * m.EYE_X],
            [0, 0, 0, 1.0],
        ]
    )


@lru_cache(None)
def trigger_ports():
    """Extend the two flared entrances through the sloping wing root."""
    cutter = wire.ports(wire.WING_TURN)
    lead = md.Manifold.cylinder(9, FLARE_RADIUS, FLARE_RADIUS, 56).translate(
        (0, 0, -9.31)
    )
    for sign in (-1, 1):
        cutter += lead.translate((sign * wire.PAIR, 0, 0))
    return cutter


def wire_path(
    spec,
    t,
    side,
    h,
    frames=False,
    level=LEVEL,
    upper=UPPER,
    lower=LOWER,
    eye_level=EYE_LEVEL,
    inner=INNER_FACE,
    outer=OUTER_FACE,
):
    """Return 102 local wire centerline samples, or two crimp transforms.

    side=-1 left, 1 right. h=-1 inner, 1 outer. t=0 open to 1 pulled.
    level is the trigger pair's axial offset from center.
    The crimp short transverse axis must be perpendicular to the tilted wire.
    To test lateral play, set inner/outer to current lobe-face Z magnitudes,
    then leave eye_level fixed or move it with the relevant lobe.
    """
    z = np.array([0.0, 0.0, side])
    x, y = spec.anchor(t)
    eye = np.array([h * x, y, side * eye_level])
    wing = np.array([h * m.EYE_X, -spec.pull(t), side * level])
    down = wing - eye
    down /= np.linalg.norm(down)
    across = np.array([-h * down[1], h * down[0], 0.0])
    across /= np.linalg.norm(across)
    lateral = z - np.dot(z, down) * down
    lateral /= np.linalg.norm(lateral)
    u = eye + upper * down
    d = wing - lower * down
    if frames:
        return (
            wire.axes_matrix(
                across, np.cross(down, across), down, u + wire.STRANDS / 2 * across
            ),
            wire.axes_matrix(
                lateral, np.cross(down, lateral), down, d + wire.STRANDS / 2 * lateral
            ),
        )
    dx, dy = m.polar(1, lobe.PAIR_ANGLE - spec.sweep * t)
    axis = np.array([h * dx, dy, 0.0])
    normal = -h * z
    face = eye.copy()
    face[2] = side * (inner if h == -1 else outer)
    crown = face - normal * wire.HEAD_TURN
    r = wire.TUBE[2] / 2
    b = r + wire.TAIL
    up_tag = u + wire.STRANDS * across
    low_tag = d + wire.STRANDS * lateral
    top_loop = wire.arc(crown, axis, -normal)
    bot_loop = wire.arc(
        wing + np.array([0, -wire.WING_TURN, 0]), -z, np.array([0, -1, 0])
    )
    return np.array(
        [
            up_tag + b * down,
            up_tag - r * down,
            *wire.upper_leg(face + wire.ARCH * axis, normal, up_tag - r * down)[::-1],
            *top_loop,
            *wire.upper_leg(face - wire.ARCH * axis, normal, u - r * down),
            u - r * down,
            u + r * down,
            d - r * down,
            d + r * down,
            wing - wire.ARCH * z,
            *bot_loop,
            wing + wire.ARCH * z,
            low_tag + r * down,
            low_tag - b * down,
        ]
    )
