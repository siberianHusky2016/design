"""Blue .3 removable guide pin. All geometry is in assembly millimeters.

The tips enter from the rear (-X) and the arms close in Y, along the stem.
Both broad Z faces are flat for a horizontal print and uninterrupted arm walls.
The front ledges take the pull after both arms recover inside the service pocket.
"""

import json
from functools import lru_cache

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box

from design.core.geometry import circle, mesh_of, prism

from .. import model as m
from ..fit import cam as stem
from . import cam, draw_lock

OUT = cam.OUT.parent / "snap-guide"
A = stem.ANCHOR
FACE = 6.10
SEAT = -4.56
HEAD = -5.76
LEDGE = 4.20
PLAY = 0.12
SHOULDER = LEDGE + PLAY
LAND = 0.46
END = 5.80
ROOT = -3.74
GAP = 1.10
SHAFT = 1.70
TIP = 2.10
NOSE = 1.40
HEAD_HALF = 2.46
DEPTH = 2.18
CORNER = 0.29
THROAT = 1.82
RAIL_HALF = 1.88
HALF_Z = 1.26
HEAD_WELL = 2.69
TIP_WELL = 2.74
SQUEEZE = 0.375
SAMPLE_START = 21.95
SAMPLE_END = 42.35


def tunnel(half=THROAT):
    # Radiused corners and a flat, short bridge in the guide and rail.
    return cut(m.rr(2 * HALF_Z, 2 * half, CORNER), -8, 8)


def cut(profile, left, right):
    return prism(profile, right - left, left).rotate((0, 90, 0)).translate((0, -A, 0))


@lru_cache(None)
def guide():
    body = stem.guide_core() - stem.guide_channels()
    body -= tunnel()
    body -= cut(m.rr(2.80, 2 * HEAD_WELL, 0.36), -8, SEAT)
    body -= cut(m.rr(3.02, 2 * TIP_WELL, 0.40), LEDGE, 8)
    # The previous center badge would be cut in half by the service pocket.
    # Keep the orientation mark to one side, clear of the wire funnels.
    badge = affinity.scale(stem.badge(), 0.51, 0.51, origin=(0, 0))
    body -= cut(affinity.translate(badge, -3.30, 0), 5.55, 7)
    return body


@lru_cache(None)
def rail():
    return draw_lock.rail(upper_pin=False) - tunnel(RAIL_HALF)


def flat_profile():
    # Small external corner breaks keep the head seated on its flat shoulders.
    half = [
        (HEAD, HEAD_HALF - 0.21),
        (HEAD + 0.21, HEAD_HALF),
        (SEAT, HEAD_HALF),
        (SEAT, SHAFT),
        (SHOULDER, SHAFT),
        (SHOULDER, TIP),
        (SHOULDER + LAND, TIP),
        (END, NOSE),
    ]
    outer = Polygon(half + [(x, -y) for x, y in reversed(half)])
    relief = circle(GAP, ROOT, 0) | box(ROOT, -GAP / 2, END + 1, GAP / 2)
    return outer - relief


@lru_cache(None)
def pin():
    return prism(flat_profile(), DEPTH, -DEPTH / 2).translate((0, -A, 0))


def bend(pts, amount):
    """Prescribed cantilever shape for motion and clearance, no force model."""
    q = np.array(pts, dtype=float, copy=True)
    t = np.maximum(0, (q[:, 0] - ROOT) / (SHOULDER - ROOT))
    factor = np.where(t < 1, 0.5 * t * t * (3 - t), 1 + 1.5 * (t - 1))
    q[:, 1] -= np.sign(q[:, 1] + A) * amount * factor
    return q


def squeeze(distance):
    """Shoulder motion from contact of the ramp with the entrance.

    Use the loaded cantilever's tangent for the overhanging nose. The pin
    recovers in the last 0.07 mm after clearing the far ledge. SQUEEZE is
    the larger displacement checked for tight prints and deliberate release.
    """
    x = max(SHOULDER, SEAT + distance)
    y = np.interp(x, [SHOULDER + LAND, END], [TIP, NOSE])
    z_corner = max(0, DEPTH / 2 - (HALF_Z - CORNER))
    # The outer Z edges of the rectangular pin meet the throat fillet
    # first. Allow 0.005 mm beyond its tangent for mesh faceting.
    width = THROAT - CORNER + np.sqrt(CORNER**2 - z_corner**2) - 0.005
    contact = max(0.0, y - width) / (1 + 1.5 * (x - SHOULDER) / (SHOULDER - ROOT))
    return float(contact * np.clip((distance - PLAY + 0.07) / 0.07, 0, 1))


@lru_cache(None)
def flexible():
    return pin().refine_to_length(0.23)


def pressed(amount):
    return flexible().warp_batch(lambda p: bend(p, amount)) if amount else pin()


def export():
    for sub in ("checks", "stl", "viewer", "full"):
        (OUT / sub).mkdir(exist_ok=True, parents=True)
    metrics = {}
    for label, solid, rot in [
        ("01_snap_rail_x1", rail(), (-90, 0, 0)),
        ("03_snap_guide_x1", guide(), (-90, 0, 0)),
        ("04_snap_pin_x2", pin(), (0, 0, 0)),
    ]:
        obj = mesh_of(solid.rotate(rot))
        obj.apply_translation(-obj.bounds[0])
        obj.export(OUT / "stl" / (label + ".stl"))
        metrics[label] = {
            "dimensions_mm": obj.extents.round(5).tolist(),
            "volume_mm3": round(float(obj.volume), 4),
            "faces": len(obj.faces),
        }
    (OUT / "checks/parts.json").write_text(json.dumps(metrics, indent=2) + "\n")
    print(metrics, flush=True)


if __name__ == "__main__":
    export()
