"""Rear-mounted Blue .3 click spring retained by one #6-32 x 3/8 inch screw.

+X is the size face. The screw enters from side 06 (+Z). Its square drive
faces out. The opposing pocket prevents the plain nut from rotating.
"""

import json
from functools import lru_cache

import numpy as np
from shapely.geometry import Polygon, box

from design.components.hardware import screw
from design.core.geometry import circle, hexagon, mesh_of, prism

from ...toytem.interfaces import HEAD_POCKET_R, NUT_POCKET_AF, TRIGGER_SCREW
from ...toytem.parts.axle import fastener
from .. import model as m
from ..fit import cam as stem
from ..fit import grip
from . import cam, click_checks
from . import click as c

OUT = cam.OUT.parent / "bolt-loop"
S = c.KEY_CENTER
X = 0.55
SEAT = 3.05
RISE = 1.90
HEEL = 3.20
SIDE_CLEAR = 0.18
FLOOR = 3.95
BORE = 4.10
SLIDE = 1.88
TIP_R = 1.04
MAX_LIFT = 1.30
ANGLE = 30
PAST = TRIGGER_SCREW - 2 * SEAT - screw.NUT_H


def position(g):
    return g.translate((X, -S, 0))


def passage(radius, top):
    # Short 45-degree crown. The top flat bridges the last few tracks.
    k = radius / np.sqrt(2)
    roof = Polygon([(0, 0), (k, k), (2 * k, 0), (k, -k)])
    return (circle(2 * radius) | roof) & box(-radius - 1, -radius - 1, top, radius + 1)


def bore():
    return position(prism(passage(BORE / 2, 2.42), 32, -16))


@lru_cache(None)
def blank():
    return grip._boot(front_rise=RISE) + grip._loop() + c.cheeks()


@lru_cache(None)
def body(sample=False):
    b = blank()
    if sample:
        b = b.trim_by_plane((0, 1, 0), -135.00)
    b -= m.rail(stem.slide(grip.RAIL_CLEAR), c.MOUTH - 1, c.SEAT)
    # Shallower engraving retains a wall over both side-access pockets.
    front = 4.50 + RISE
    b -= grip._badge(grip.panel() - grip.island(), 1, front - 0.50, 2)
    b -= grip._badge(grip.panel(), 1, front - 0.30, 2)
    b -= grip._badge(grip.number(), 1, front - 0.90, 2)
    b -= c.block(102.5, 124.55, 2.98, 7, c.WIDTH + 0.54)
    b -= c.block(108.03, 112.46, 1.36, 5, 2.02)
    b -= c.block(102.5, 106.15, 2.88, 6, 4.26)
    b -= c.block(122.78, 133.72, -FLOOR, 7, HEEL + 2 * SIDE_CLEAR)
    # The tongue enters behind the socket. Slide it toward the rail under
    # the lip before installing the bolt so the heel cannot freely rock.
    b -= c.side(
        [
            (120.99, -1.55),
            (120.99, 0.80),
            (121.73, 0.80),
            (122.80, 2.13),
            (123.30, 2.13),
            (123.30, -1.55),
        ],
        HEEL + 2 * SIDE_CLEAR,
    )
    b -= c.block(122.02, 123.30, 1.90, 7, c.WIDTH + 0.54)
    b -= bore()
    b -= position(prism(passage(HEAD_POCKET_R, 4.28), 18, SEAT))
    b -= position(hexagon(NUT_POCKET_AF, 18, -SEAT - 18).rotate((0, 0, ANGLE)))
    return b.simplify(0.0003)


@lru_cache(None)
def leaf():
    root = c.block(123, 131.60, -FLOOR, c.ARM_R, HEEL)
    root += c.side(
        [
            (123.10, 2.10),
            (121.84, 0.65),
            (121.51, 0.65),
            (121.51, 0.56),
            (121.18, 0.56),
            (121.18, -1.30),
            (123.10, -1.30),
        ],
        HEEL,
    )
    arm, tooth = c.blade(TIP_R)
    return ((root + arm + tooth) - bore()).simplify(0.0001)


@lru_cache(None)
def hardware():
    bolt, nut = fastener(TRIGGER_SCREW, SEAT)
    return position(bolt), position(nut)


@lru_cache(None)
def spring():
    return leaf().refine_to_length(0.55)


def paths():
    """The deeper catch needs more lift than the slide-key version."""
    return click_checks.paths(
        approach=8.19, raised_at=7.48, ride=0.985, release=MAX_LIFT
    )


def raised(data):
    return {
        "v": c.bend(np.reshape(data["v"], (-1, 3)), MAX_LIFT).round(5).ravel().tolist(),
        "f": data["f"],
    }


def export():
    for sub in ("stl", "checks", "viewer"):
        (OUT / sub).mkdir(exist_ok=True, parents=True)
    table = {}
    for n, name, g, rot in [
        (2, "bolt_loop", body(), (0, -90, 0)),
        (20, "bolt_leaf", leaf(), (0, -90, 0)),
        (22, "bolt_socket", body(True), (0, -90, 0)),
        (23, "rail_sample", c.rail_sample(), (-90, 0, 0)),
    ]:
        f = f"{n:02}_{name}_x1.stl"
        obj = mesh_of(g.rotate(rot))
        obj.apply_translation(-obj.bounds[0])
        obj.export(OUT / "stl" / f)
        table[f] = {
            "dimensions_mm": obj.extents.round(4).tolist(),
            "triangles": len(obj.faces),
            "volume_mm3": round(obj.volume, 3),
        }
    (OUT / "checks/parts.json").write_text(json.dumps(table, indent=2) + "\n")
    print(table, flush=True)
    bolt, nut = hardware()
    models = {
        "body": body(),
        "spring": spring(),
        "rail": cam.bridge().trim_by_plane((0, -1, 0), 68),
        "screw": bolt,
        "nut": nut,
    }
    d = {k: c.data(g) for k, g in models.items()}
    for k, g in models.items():
        if k != "nut":
            d["section" + k.title()] = c.data(g.trim_by_plane((0, 0, -1), 0))
        if k != "rail":
            d["cross" + k.title()] = c.data(g.trim_by_plane((0, -1, 0), S))
    for k in ["spring", "sectionSpring"]:
        d[k + "Up"] = raised(d[k])
    d["params"] = {
        "toeSlide": SLIDE,
        "station": S,
        "x": X,
        "seat": SEAT,
        "length": TRIGGER_SCREW,
        "nutHeight": screw.NUT_H,
        "headHeight": screw.HEAD_HEIGHT,
        "nutAF": screw.NUT_AF,
    }
    (OUT / "viewer/model.json").write_text(json.dumps(d, separators=(",", ":")))
    (OUT / "viewer/trajectory.json").write_text(json.dumps(paths()))


if __name__ == "__main__":
    export()
