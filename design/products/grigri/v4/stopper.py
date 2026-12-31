"""Shared mushroom head and matching entry port for all six elastic posts.

Heights run from the visible face of the slotted plate toward the tip.
The first 0.2 mm of overhang gives the loop a ledge. The remainder
flares at 45 degrees so the upright heads need no support underneath.
"""

import manifold3d as md

from design.core.geometry import circle

from .band import POST

LIP = 0.60
HEAD = POST + LIP
NECK = 1.60
HEIGHT = 2.40
ENTRY_PLAY = 0.35
CAM_ENTRY, HANDLE_ENTRY = 20.0, 30.0


def port(band, angle):
    return circle(2 * (HEAD + ENTRY_PLAY), *band.moving(angle))


def pin(p, root, deck, direction=1, *, shoulder=False):
    """Solid post. The anchor has a full-size locating land inside the frame."""
    base = direction * (root - deck)
    assert base < 0
    profile = [(0, base)]
    if shoulder:
        profile += [(HEAD, base), (HEAD, -0.15), (POST, -0.15)]
    else:
        profile += [(POST, base)]
    profile += [
        (POST, NECK),
        (POST + 0.20, NECK),
        (HEAD, NECK + 0.40),
        (HEAD, HEIGHT - 0.12),
        (HEAD - 0.12, HEIGHT),
        (0, HEIGHT),
    ]
    solid = md.Manifold.revolve(md.CrossSection([profile]), 96)
    if direction == -1:
        solid = solid.mirror((0, 0, 1))
    return solid.translate((*p, deck))
