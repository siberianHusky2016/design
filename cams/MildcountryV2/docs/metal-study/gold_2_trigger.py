"""MildCountry V2.2 Gold #2 trigger, silver wire paths and wire gauge marks.

The trigger is in bed coordinates, with the front on top. Use
m.front(m.TRIGGER, -spec.pull(t)) to place it. Wire paths use assembly axes.
All dimensions are in mm. Tabletop toy only.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import affinity
from shapely.geometry import box

import mechanism as a

m = a.m
LEVEL = 16.0  # Trigger port pair center, measured along the axles.
EYE_LEVEL = 17.4
INNER_FACE = 15.3
OUTER_FACE = 19.5
UPPER = 10.0
LOWER = 12.0
INLAY_DEPTH = 0.60


def wing_tool(side, h):
    """Map the standard saddle tool into a trigger wing, including its entry."""
    mat = a.wing_tool(side, h)
    mat[0, 3] = side * LEVEL
    return mat


@lru_cache(None)
def _ports():
    """Extend the two flared entrances through the sloping wing root."""
    cutter = a.ports(a.WING_TURN)
    lead = md.Manifold.cylinder(9, 1.55, 1.55, 56).translate((0, 0, -9.31))
    for sign in (-1, 1):
        cutter += lead.translate((sign * a.PAIR, 0, 0))
    return cutter


@lru_cache(None)
def trigger():
    """Complete physical part. The flush letters do not change the envelope."""
    outline = m.trigger_profile()
    # Preserve the central profile and both stop faces while rounding the tips.
    profile = m.soften(outline, 2.2) | (outline & box(-21, -9, 21, 9))
    profile |= box(-7.8, -7, 7.8, -4)
    shell = a.rounded_plate(profile, 2 * m.TRIGGER, 2.0, 1.8)
    # 9.5 mm bore with a 2.6 mm rib in the 3 mm rear channel of the rail.
    guide = box(-1.3, -1.3, 1.3, 1.3).buffer(3.45, quad_segs=18)
    guide -= box(-1.3, -5, 1.3, -3.75)
    shell -= a.prism(guide, 22).rotate((90, 0, 0)).translate((0, 11, m.TRIGGER))
    for side in (-1, 1):
        for h in (-1, 1):
            shell -= _ports().transform(wing_tool(side, h)[:3])
        for x, y in [(23.5, 0.27), (26.5, 0.86), (29.5, 2.12)]:
            shell -= a.post(1.6, 19, -0.5).translate((side * x, y, 0))
    return shell


def trigger_materials():
    """Two aligned volumes in one print. The wordmark fills the top three layers."""
    # Keep all 11 letters on the flat face, clear of the rounded wing edges.
    tag = affinity.translate(m.label("MILDCOUNTRY", 2.44, 1.44, 2.04, 0.56), yoff=-2.94)
    body = trigger()
    # Use the exact top plane of the loft so the first material has no skin
    # over the second one after the mesh is converted to single precision.
    ink = a.prism(tag, INLAY_DEPTH, body.bounding_box()[-1] - INLAY_DEPTH)
    assert (ink - body).volume() < 1e-6
    return [
        ("Trigger", "White", body - ink),
        ("MILDCOUNTRY", "Black", ink),
    ]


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
            a.axes_matrix(
                across, np.cross(down, across), down, u + a.STRANDS / 2 * across
            ),
            a.axes_matrix(
                lateral, np.cross(down, lateral), down, d + a.STRANDS / 2 * lateral
            ),
        )
    dx, dy = m.polar(1, a.PAIR_ANGLE - spec.sweep * t)
    axis = np.array([h * dx, dy, 0.0])
    normal = -h * z
    face = eye.copy()
    face[2] = side * (inner if h == -1 else outer)
    crown = face - normal * a.HEAD_TURN
    r = a.TUBE[2] / 2
    b = r + a.TAIL
    up_tag = u + a.STRANDS * across
    low_tag = d + a.STRANDS * lateral
    top_loop = a.arc(crown, axis, -normal)
    bot_loop = a.arc(wing + np.array([0, -a.WING_TURN, 0]), -z, np.array([0, -1, 0]))
    return np.array(
        [
            up_tag + b * down,
            up_tag - r * down,
            *a.upper_leg(face + a.ARCH * axis, normal, up_tag - r * down)[::-1],
            *top_loop,
            *a.upper_leg(face - a.ARCH * axis, normal, u - r * down),
            u - r * down,
            u + r * down,
            d - r * down,
            d + r * down,
            wing - a.ARCH * z,
            *bot_loop,
            wing + a.ARCH * z,
            low_tag + r * down,
            low_tag - b * down,
        ]
    )


def marks(p, blank=a.BLANK):
    """Mark tube centers on both passes. Split extra blank length equally."""
    assert p.shape == (102, 3)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    b = a.TUBE[2] / 2 + a.TAIL
    # The upper end pass goes from the tail to the inner face (0→1).
    # The main passes are full tube lengths (65→66 and 67→68).
    # The lower return goes from the inner face to the tail (100→101).
    stations = np.array([b, (s[65] + s[66]) / 2, (s[67] + s[68]) / 2, s[-1] - b])
    return stations + (blank - s[-1]) / 2, s[-1]
