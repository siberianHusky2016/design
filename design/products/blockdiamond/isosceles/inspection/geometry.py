"""Project the actual screw-side ring and stud through a complete trigger pull.

All dimensions are in mm. This is a shape check, not a prediction of O-ring
retention. The stud lip is wider than the shank. Both are within the same disk.
"""

import json
from functools import lru_cache
from math import pi

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from design.core.geometry import prism

from ... import model as m
from ...rings import head as h
from ...sculpt import cam as drive
from .. import cam, trim

OUT = cam.OUT / "inspection"
AXLE = (-m.HALF, 0.0)
ANCHOR = (m.HALF, 0.0)
N = 185


def lobe(t):
    return affinity.rotate(h.outline(), -m.SWEEP * t, origin=AXLE)


def ring(t):
    return LineString(h.ring_path(t, 1, 1)[:, :2]).buffer(h.RING_D / 2, quad_segs=24)


def lip(t):
    return Point(*h.stud(t)).buffer(h.LIP_D / 2, quad_segs=64)


@lru_cache(None)
def trail(samples=N):
    u = np.linspace(0.0, 1.0, samples)
    band = unary_union([ring(t) for t in u])
    studs = LineString([h.stud(t) for t in u]).buffer(h.LIP_D / 2, quad_segs=64)
    return band | studs


def axial():
    z = h.LAYERS[1][0] + h.THICK
    return {
        "lobe_face": z,
        "stud_tip": z + h.STUD_H,
        "guard_inner_face": h.CAP,
        "ring_center": h.GROOVES[1],
        "ring_outer_face": h.GROOVES[1] + h.RING_D / 2,
        "nominal_lip_gap": h.CAP - z - h.STUD_H,
        "lip_gap_with_play": [
            h.CAP - z - h.STUD_H - h.PLAY,
            h.CAP - z - h.STUD_H + h.PLAY,
        ],
        "nominal_ring_face_gap": h.CAP - h.GROOVES[1] - h.RING_D / 2,
    }


def fastener_check():
    """The hypothetical short version keeps every screw and nut seating face."""
    volumes = []
    for nut in (False, True):
        cap = trim.cap(nut)
        bar = cap ^ prism(trim.crown(), 12, -1)
        # Compare against a two-hole bar made directly from the original
        # seat dimensions, with no lower flange at all.
        height = m.HEAD_SEAT - h.CAP + (4.15 if nut else 3.10)
        plain = m.main_holes(prism(trim.crown(), height)) - trim.prior.pockets(nut)
        assert (bar - plain).volume() + (plain - bar).volume() < 1e-5
        volumes.append(float((cap - bar).volume()))
    assert abs(volumes[0] - volumes[1]) < 1.0e-4
    return volumes


def measure():
    extension = trim.shield() - trim.crown()
    swept = trail()
    reach = -swept.bounds[1]
    area = (swept & extension).area
    assert trim.shield().covers(swept)
    assert abs((trail(2 * N - 1) & extension).area - area) < 0.04
    assert abs(reach - 15.9) < 0.002
    assert min(axial()["lip_gap_with_play"]) > 0
    assert h.ring(0, 1, 1).bounding_box()[5] < h.CAP
    for t in np.linspace(0, 1, 47):
        for e in (-h.PLAY, h.PLAY):
            parts = cam.head_parts(t, e)
            cap = next(k.geom for k in parts if k.label == "11_head_cap")
            for item in parts:
                if item.sign != 1 or item.side != 1:
                    continue
                assert (cap ^ item.geom).volume() < 1.0e-5
    return {
        "side": "screw-head side, one of two outer rings",
        "poses": N,
        "projection_scope": "Union of the projected 1 mm O-ring and 4.8 mm stud lip over the full stroke. The two-hole bar is excluded from both areas. No tolerance or safety margin added.",
        "extension_area_mm2": extension.area,
        "swept_area_under_extension_mm2": area,
        "fraction_of_extension_over_sweep": area / extension.area,
        "furthest_sweep_below_axles_mm": reach,
        "tip_below_axles_mm": -extension.bounds[1],
        "tip_beyond_sweep_mm": -extension.bounds[1] - reach,
        "stud_xy_open_mm": h.stud(0).tolist(),
        "stud_xy_closed_mm": h.stud(1).tolist(),
        "axial_stack_mm": axial(),
        "extra_guard_volume_each_mm3": fastener_check(),
        "trigger_mm": drive.travel(1),
        "ring_length_mm": [h.path_length(t) for t in (0, 1)],
        "ring_stretch_pct": [
            100 * (h.path_length(t) / (pi * (h.RING_ID + h.RING_D)) - 1) for t in (0, 1)
        ],
        "limitations": "Static CAD envelope. No measurement of rubber deformation, retention, bond strength, wear, snagging or off-axis handling.",
    }


def svg_path(g, epsilon=0.025):
    """Cartesian CAD points, flipped in Y by the browser. Paths use even-odd fill."""
    geom = g.simplify(epsilon, preserve_topology=True)
    loops = []
    for piece in getattr(geom, "geoms", [geom]):
        for r in [piece.exterior, *piece.interiors]:
            loops.append(
                "M" + " ".join(f"{x:.3f},{y:.3f}" for x, y in list(r.coords)[:-1]) + "Z"
            )
    return "".join(loops)


def ring_marker(t):
    a, b = h.ring_path(t, 1, 1)[84:86, :2]
    return np.round(0.57 * a + 0.43 * b, 4).tolist()


def widget_data():
    return {
        "lobe": svg_path(h.outline()),
        "outline": svg_path(trim.shield()),
        "bar": svg_path(trim.crown()),
        "extra": svg_path(trim.shield() - trim.crown()),
        "sweep": svg_path(trail()),
        "half": m.HALF,
        "frames": [
            {
                "marker": ring_marker(i / m.SWEEP),
                "stud": np.round(h.stud(i / m.SWEEP), 4).tolist(),
                "ring": svg_path(ring(i / m.SWEEP), 0.009),
                "pull": round(drive.travel(i / m.SWEEP), 2),
                "length": round(h.path_length(i / m.SWEEP), 2),
            }
            for i in range(47)
        ],
    }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    stats = measure()
    (OUT / "measurements.json").write_text(json.dumps(stats, indent=2) + "\n")
    (OUT / "qa").mkdir(exist_ok=True)
    (OUT / "qa" / "widget-data.json").write_text(
        json.dumps(widget_data(), separators=(",", ":"))
    )
    print(json.dumps(stats, indent=2))
