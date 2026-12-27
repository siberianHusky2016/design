"""The common finger slide. Local +Z is the front, +Y points to the head."""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import affinity, box

from design.components.joints.rail import DEFAULT_RAIL
from design.core.geometry import prism
from design.products.mildcountry import profiles as m
from design.products.mildcountry.specs import LOWER_REACH, UPPER_REACH
from shared.cams.contours import legend

from .wires import trigger_ports, wing_tool

INLAY_DEPTH = 0.60
PAD_END = 31.2
TIP_RADIUS = 3.0
WINDOW_X = 25.4


def _ease(x, a, b):
    """Smooth tangent at both limits of a transition."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _sections():
    """Loft in X so both the span and the depth can taper around the wire saddles."""
    theta = np.linspace(0, np.pi / 2, 17)
    x = np.r_[np.linspace(0, PAD_END, 105)[:-1], PAD_END + TIP_RADIUS * np.sin(theta)]
    x = np.r_[-x[:0:-1], x]
    u = np.abs(x)
    # The central flats seat against the same bridge and stem on every size.
    # Keep the full thickness across both pairs of wire ports.
    shoulder = _ease(u, 5.7, 16.6)
    # Delay the upsweep to make a longer finger shelf. Keep full section
    # across the two cable saddles and round the lip at the same radius.
    pad = _ease(u, 22.6, PAD_END)
    roll = np.clip((u - PAD_END) / TIP_RADIUS, 0, 1)
    sag = TIP_RADIUS * (1 - np.sqrt(1 - roll**2))
    high = UPPER_REACH * (1 - shoulder) + 3.55 * pad - sag
    low = -LOWER_REACH + 0.60 * _ease(u, 7.2, 17.1) + 2.85 * pad + sag
    # Reflect the lettered face about the rail center. Each side turns in
    # 4.8 mm at the tip, leaving a 7.6 mm lip. Both wings need local supports.
    inset = 3.3 * pad + 0.5 * sag
    front = 2 * m.TRIGGER - inset
    # Ease the corners near the inlay to leave a flat under every letter.
    upper = 3.2 - 1.25 * shoulder + 1.1 * pad
    lower = 2.1 - 0.25 * shoulder + 1.2 * pad
    cap_scale = (high - low) / (high - low + 2 * sag)
    upper *= cap_scale
    lower *= cap_scale
    # Retain the 45° bed bevel through the hub and wire saddles. Blend it
    # into a full quarter round before the wing starts to taper at 22.6 mm.
    blend = _ease(u, 19.5, 22.5)[:, None]
    arc = np.linspace(0, np.pi / 2, 10)
    bevel = np.linspace(-np.pi / 4, 0, len(arc) - 1)
    back_y = np.r_[np.sqrt(2) - 1, np.cos(bevel)]
    back_z = np.r_[0, 1 + np.sin(bevel)]
    rear_y = (1 - blend) * back_y + blend * np.cos(arc[::-1])
    rear_z = (1 - blend) * back_z + blend * (1 - np.sin(arc[::-1]))
    rings = []
    for y, sign, r in ((high, 1, upper), (low, -1, lower)):
        center = y - sign * r
        # From the back face to the front, then return around the other edge.
        yy = np.column_stack(
            (
                center[:, None] + sign * r[:, None] * rear_y,
                center[:, None] + sign * r[:, None] * np.cos(arc),
            )
        )
        zz = np.column_stack(
            (
                inset[:, None] + r[:, None] * rear_z,
                front[:, None] - r[:, None] * (1 - np.sin(arc)),
            )
        )
        rings.append(
            np.stack((np.broadcast_to(x[:, None], yy.shape), yy, zz), axis=-1)[
                :, ::sign
            ]
        )
    return np.concatenate(rings, axis=1)


@lru_cache(None)
def _blank():
    sections = _sections()
    idx = np.arange(np.prod(sections.shape[:2])).reshape(sections.shape[:2])
    nxt = np.roll(idx, -1, axis=1)
    a, b, c, d = idx[:-1], nxt[:-1], nxt[1:], idx[1:]
    walls = np.stack([a, b, c, a, c, d], axis=-1).reshape(-1, 3)
    j = np.arange(1, sections.shape[1] - 1)
    cap = np.column_stack((0 * j, j, j + 1))
    triangles = np.vstack((walls, cap[:, ::-1], cap + idx[-1, 0]))
    return md.Manifold(md.Mesh64(sections.reshape(-1, 3), triangles.astype("u8")))


@lru_cache(None)
def trigger(rail=DEFAULT_RAIL):
    """One continuous printed slide. The lettering is flush with the hub."""
    guide = rail.trigger_opening()
    shell = _blank() - prism(guide, 22).rotate((90, 0, 0)).translate((0, 11, m.TRIGGER))
    # Center each window between the two curves, 1 mm inboard of V2.5.
    window = box(-0.60, -1.30, 0.60, 1.30).buffer(1.25, quad_segs=12)
    cutter = prism(window, 20, -10).rotate((90, 0, 0))
    for side in (-1, 1):
        for h in (-1, 1):
            shell -= trigger_ports().transform(wing_tool(side, h)[:3])
        shell -= cutter.translate((side * WINDOW_X, 0, m.TRIGGER))
    return shell


@lru_cache(None)
def trigger_materials(rail=DEFAULT_RAIL):
    """Two aligned volumes in one print. The wordmark fills the top three layers."""
    tag = affinity.translate(legend("MILDCOUNTRY", 2.44, 1.44, 2.04, 0.56), yoff=-2.94)
    body = trigger(rail)
    ink = prism(tag, INLAY_DEPTH, body.bounding_box()[-1] - INLAY_DEPTH)
    assert (ink - body).volume() < 1e-6
    return [
        ("Trigger", "Black", body - ink),
        ("MILDCOUNTRY", "White", ink),
    ]
