"""Two-piece Blue .3 joint. A short cross screw traps a solid notched stem.

Coordinates are in mm. The screw enters from the flat back (-X). The head
is at +Y, station increases toward the loop and side 06 is +Z.
"""

import json
from functools import lru_cache
from math import sqrt

from shapely.geometry import Polygon, box

from design.components.hardware import screw
from design.core.geometry import circle, hexagon, mesh_of, post, prism

from ...toytem.interfaces import HEAD_POCKET_R, NUT_POCKET_AF, TRIGGER_SCREW
from ...toytem.parts.axle import fastener
from .. import model as m
from ..fit import cam as stem
from ..fit import grip
from . import cam

OUT = cam.OUT.parent / "direct-lock"
BACK = -6.15
FRONT = 6.90
MOUTH = grip.STOP
STATION = 125.50
TIP = 131.60
OFFSET = 3.30
R = 2.05
SEAT = 3.05
WITHDRAW = 34.0
SAMPLE_START = 88.60
PULL = 0.416  # Animated withdrawal, just short of nominal shoulder contact.
ENGAGEMENT = 2.7 + screw.THREAD / 2 - OFFSET
PAST = TRIGGER_SCREW - 2 * SEAT - screw.NUT_H


def seat(g):
    """A positive local Z points out of the drive recess."""
    return g.rotate((0, -90, 0)).translate((0, -STATION, OFFSET))


@lru_cache(None)
def notch():
    # The stem prints from head to tip. A 45 degree tangent replaces the
    # unsupported upper arc. The opposite side of the stem stays continuous.
    k = R / sqrt(2)
    roof = Polygon([(0, 0), (k, -k), (0, -2 * k), (-k, -k)])
    return seat(prism(circle(2 * R) | roof, 16, -8))


@lru_cache(None)
def rail(sample=False):
    if sample:
        g = m.rail(stem.slide(), SAMPLE_START, TIP)
        g += m.rail(m.rr(9, 12, 1.5), SAMPLE_START, SAMPLE_START + 2.4)
    else:
        g = cam.bridge(TIP, False)
    return g - notch()


@lru_cache(None)
def blank(sample=False):
    boot = grip._boot(front_rise=FRONT - 4.5, back=BACK)
    if sample:
        return boot.trim_by_plane((0, 1, 0), -134.0)
    return boot + grip._loop().translate((BACK - grip.BACK, 0, 0))


def relief(profile, x1, x2):
    """Cut between two X stations in the socket, relative to the screw axis."""
    return seat(prism(profile, x2 - x1, -x2))


@lru_cache(None)
def loop(sample=False):
    g = blank(sample)
    g -= m.rail(stem.slide(grip.RAIL_CLEAR), MOUTH - 1, TIP)
    g -= seat(post(2 * R, 24, -12))
    g -= seat(post(2 * HEAD_POCKET_R, 10, SEAT))
    g -= seat(hexagon(NUT_POCKET_AF, 10, -SEAT - 10).rotate((0, 0, 30)))
    # Two steps bridge the downward-facing counterbore with straight lines.
    # Keep bearing lands on the outer rim of the screw head. Leave no film
    # to punch through and no support trapped inside the stem socket.
    w = R + 0.01
    g -= relief(box(-2.95, -w, 2.95, w), -3.15, -2.94)
    g -= relief(box(-w, -w, w, w), -3.15, -2.82)
    # Carry the slot roof across the notch in short straight spans as well.
    g -= relief(box(-OFFSET - 1.90, -w, 0.06, w), 1.68, 2.25)
    g -= relief(box(-OFFSET - 0.26, -w, 0.06, w), 1.96, 2.35)
    # Keep the size readable on the smooth face, beside the hexagonal well.
    g -= grip._badge(grip.number(), 1, FRONT - 0.60, 2).translate((0, 0, -4.80))
    return g.simplify(0.0002)


@lru_cache(None)
def hardware():
    bolt, nut = fastener(TRIGGER_SCREW, SEAT)
    return seat(bolt), seat(nut)


def export():
    for folder in ("checks", "stl", "viewer"):
        (OUT / folder).mkdir(exist_ok=True, parents=True)
    metrics = {}
    for n, label, g, rot in [
        (1, "lock_rail", rail(), (-90, 0, 0)),
        (2, "lock_loop", loop(), (0, -90, 0)),
        (22, "lock_socket", loop(True), (0, -90, 0)),
        (23, "lock_sample", rail(True), (-90, 0, 0)),
    ]:
        mesh = mesh_of(g.rotate(rot))
        mesh.apply_translation(-mesh.bounds[0])
        name = f"{n:02}_{label}_x1.stl"
        mesh.export(OUT / "stl" / name)
        metrics[name] = {
            "dimensions_mm": mesh.extents.round(4).tolist(),
            "volume_mm3": round(float(mesh.volume), 4),
            "faces": len(mesh.faces),
        }
    (OUT / "checks/parts.json").write_text(json.dumps(metrics, indent=2) + "\n")
    print(metrics, flush=True)

    def data(g):
        obj = mesh_of(g)
        return {
            "v": obj.vertices.round(5).ravel().tolist(),
            "f": obj.faces.ravel().tolist(),
        }

    bolt, nut = hardware()
    models = {
        "body": loop(),
        "rail": rail().trim_by_plane((0, -1, 0), 60),
        "screw": bolt,
        "nut": nut,
    }
    d = {k: data(g) for k, g in models.items()}
    for k, g in models.items():
        if k != "nut":
            d["section" + k.title()] = data(g.trim_by_plane((1, 0, 0), 0))
        d["cross" + k.title()] = data(g.trim_by_plane((0, -1, 0), STATION))
    d["params"] = {
        "station": STATION,
        "offset": OFFSET,
        "z": OFFSET,
        "seat": SEAT,
        "length": TRIGGER_SCREW,
        "headHeight": screw.HEAD_HEIGHT,
        "nutHeight": screw.NUT_H,
        "nutAF": screw.NUT_AF,
        "engagement": ENGAGEMENT,
        "thread": screw.THREAD,
        "notchR": R,
        "tip": TIP,
        "mouth": MOUTH,
        "withdraw": WITHDRAW,
        "railOffset": WITHDRAW,
        "pull": PULL,
    }
    (OUT / "viewer/model.json").write_text(json.dumps(d, separators=(",", ":")))


if __name__ == "__main__":
    export()
