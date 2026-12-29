"""Blue .3 thumb joint with a nut-driven sliding wedge.

World X increases from the screw head to the nut. Station s = -Y increases
from the head of the cam to the loop. One millimetre of inward nut travel
draws the stem one millimetre down the matching ramp. Units are mm.
"""

import json
from functools import lru_cache
from math import sqrt

from shapely.geometry import Polygon, box

from design.components.hardware import screw
from design.core.geometry import circle, mesh_of, post, prism

from ...toytem.interfaces import HEAD_POCKET_R, TRIGGER_SCREW
from ...toytem.parts.axle import fastener
from .. import model as m
from ..fit import cam as stem
from ..fit import grip
from . import cam
from . import direct_lock as old

OUT = cam.OUT.parent / "draw-lock"
BACK, FRONT, MOUTH = old.BACK, old.FRONT, old.MOUTH
STATION, TIP, SEAT = old.STATION, old.TIP, old.SEAT
WITHDRAW = old.WITHDRAW
OFFSET = 2.90
SAMPLE_START = 88.55
DRAW = 0.40
RAMP = 2.30
# Match the standalone wedge to the group layer grid.
TOE = 0.69  # 2.36 mm thick = 0.20 mm first layer plus 24 at 0.09 mm.
SIDE = 4.20
R = 2.05
PAST = TRIGGER_SCREW - 2 * SEAT - screw.NUT_H
FLOOR = -0.33


def seat(g):
    return g.rotate((0, -90, 0)).translate((0, -STATION, OFFSET))


def face(shape, lo, hi):
    """Extrude in X. The sketch uses world Z and station relative to the screw."""
    return (
        prism(shape, hi - lo, lo)
        .rotate((0, 90, 0))
        .rotate((180, 0, 0))
        .translate((0, -STATION, 0))
    )


def side(shape, lo=-12, hi=12):
    """Extrude the X versus station profile in Z."""
    return prism(Polygon([(x, -ds) for x, ds in shape]), hi - lo, lo).translate(
        (0, -STATION, 0)
    )


def shank_relief():
    # Clearance during the pull-in stroke plus a 45 degree printable roof.
    t = R / sqrt(2)
    extra = 0.46
    notch = circle(2 * R) | circle(2 * R, 0, -extra) | box(-R, -extra, R, 0)
    roof = Polygon(
        [(0, -extra), (t, -extra - t), (0, -extra - 2 * t), (-t, -extra - t)]
    )
    return seat(prism(notch | roof, 16, -8))


@lru_cache(None)
def rail(sample=False, *, upper_pin=True):
    if sample:
        g = m.rail(stem.slide(), SAMPLE_START, TIP)
        g += m.rail(m.rr(9, 12, 1.5), SAMPLE_START, SAMPLE_START + 2.4)
    else:
        g = cam.bridge(TIP, False, upper_pin=upper_pin)
    # Leave the uncut back as a bearing datum. The pocket floor stays
    # clear of the wedge toe even if the ramps seat deeper than nominal.
    cut = side([(0.27, 2.48), (0.27, RAMP + 0.27), (3, RAMP + 3), (3, 2.48)])
    return g - shank_relief() - cut


def outline(pocket):
    # The parallel sides capture the nut across its flats. The pointed
    # side keys the wedge. The loaded wall at -SIDE is common to both.
    c = 0.23 if pocket else 0.0
    dn = SIDE + (0.34 if pocket else 0)
    a = 2.21 + c
    peak = OFFSET + 4.80 + c * 1.16
    return Polygon(
        [
            (-a + 0.48, -SIDE),
            (peak - SIDE / sqrt(3), -SIDE),
            (peak, 0),
            (peak - dn / sqrt(3), dn),
            (-a + 0.48, dn),
            (-a, dn - 0.48),
            (-a, 0.48 - SIDE),
        ]
    )


@lru_cache(None)
def wedge():
    # Print the broad flat nut seat down. The thick spine lies outside
    # the rail. The toe has a 45 degree bearing face on its loop side.
    g = face(outline(False), TOE, SEAT)
    g -= side([(-1, -8), (2.28, -8), (2.28, 2.72), (-1, 2.72)], -8, 3.17)
    g -= side([(-1, RAMP - 1), (5, RAMP + 5), (5, 9), (-1, 9)])
    g -= seat(post(4.38, 18, -9))
    return g.simplify(0.0001)


@lru_cache(None)
def loop(sample=False):
    g = old.blank(sample)
    # The rail bears on the flat back at X = -1.9 in the tightened state.
    guide = m.rail(stem.slide(grip.RAIL_CLEAR), MOUTH - 1, TIP).translate(
        (grip.RAIL_CLEAR, 0, 0)
    )
    g -= guide
    g -= seat(post(2 * R, 24, -12))
    g -= seat(post(2 * HEAD_POCKET_R, 10, SEAT))
    g -= face(outline(True), FLOOR, 10)
    w = R + 0.01
    # Bridge the downward-facing round pocket in two steps.
    g -= face(box(OFFSET - 2.95, -w, OFFSET + 2.95, w), -3.15, -2.94)
    g -= face(box(OFFSET - w, -w, OFFSET + w, w), -3.15, -2.82)
    g -= grip._badge(grip.number(), 1, FRONT - 0.6, 2).translate((0, 0, -5.25))
    return g.simplify(0.0002)


@lru_cache(None)
def hardware():
    bolt, nut = fastener(TRIGGER_SCREW, SEAT)
    return seat(bolt), seat(nut.rotate((0, 0, -30)))


def export():
    for folder in ("checks", "stl", "viewer"):
        (OUT / folder).mkdir(exist_ok=True, parents=True)
    metrics = {}
    for n, label, g, rot in [
        (1, "draw_rail", rail(), (-90, 0, 0)),
        (2, "draw_loop", loop(), (0, -90, 0)),
        (22, "draw_socket", loop(True), (0, -90, 0)),
        (23, "draw_sample", rail(True), (-90, 0, 0)),
        (26, "draw_wedge", wedge(), (0, 90, 0)),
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
        "wedge": wedge(),
    }
    d = {k: data(g) for k, g in models.items()}
    for k, g in models.items():
        for prefix, z in (("section", 0), ("cross", OFFSET)):
            part = g.trim_by_plane((0, 0, 1), z)
            d[prefix + k.title()] = (
                data(part) if not part.is_empty() else {"v": [], "f": []}
            )
    d["params"] = {
        "station": STATION,
        "offset": OFFSET,
        "seat": SEAT,
        "length": TRIGGER_SCREW,
        "headHeight": screw.HEAD_HEIGHT,
        "nutHeight": screw.NUT_H,
        "nutAF": screw.NUT_AF,
        "thread": screw.THREAD,
        "tip": TIP,
        "mouth": MOUTH,
        "withdraw": WITHDRAW,
        "draw": DRAW,
        "slope": 1,
        "rampStart": RAMP,
    }
    (OUT / "viewer/model.json").write_text(json.dumps(d, separators=(",", ":")))


if __name__ == "__main__":
    export()
