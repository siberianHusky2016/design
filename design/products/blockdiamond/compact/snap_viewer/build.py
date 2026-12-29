"""Build the offline B4 snap-axle comparison and section viewer.

From the checkout run python -m design.products.blockdiamond.compact.snap_viewer.build.
"""

import json
from pathlib import Path

import numpy as np

from design.core.geometry import mesh

from ...assembly import tubing
from .. import cam, stack
from .. import print_axle as snap

HERE = Path(__file__).resolve().parent


def packed(obj, color, flex=0):
    """Use assembled coordinates. Keep indices fixed between relaxed and flexed tips."""
    result = {
        "v": obj.vertices.round(5).ravel().tolist(),
        "f": obj.faces.ravel().tolist(),
        "color": color,
    }
    if flex:
        xyz = np.array(obj.vertices)
        if flex == 1:
            pressed = snap.bend(xyz, snap.SQUEEZE)
        else:
            pressed = snap.bend(snap.bend(xyz, snap.SQUEEZE), snap.SQUEEZE, side=-1)
        result["press"] = pressed.round(5).ravel().tolist()
    return result


def make():
    items, paths = cam.build(cam.SIZES["blue"], 0, long=False)
    common, old = [], []
    for item in items:
        n = int(item.label[:2])
        if n in (2, 5, 13, 18) or item.label in ("04_dowel", "16_splice"):
            continue
        g = item.geom
        if n == 1:
            g = g.trim_by_plane((0, 1, 0), -36)
        color = {
            1: "white",
            3: "blue",
            4: "bar",
            6: "blue",
            7: "blue",
            8: "white",
            9: "spacer",
            10: "white",
            11: "bar",
            12: "bar",
            14: "steel",
            15: "steel",
            16: "steel",
            19: "ring",
        }[n]
        (old if n in [11, 12, 14, 15] else common).append(
            packed(mesh(g.simplify(0.009)), color)
        )
    for path in paths.values():
        common.append(packed(tubing(path[:128]), "wire"))
    caps = snap.caps()
    bars = [packed(mesh(g), "bar") for g in caps]
    shafts = []
    for g, x in zip(snap.pair(), (-stack.HALF, stack.HALF), strict=True):
        # The two shafts are identical and move along Z. Bend in shaft coordinates.
        shaft = g.translate((-x, 0, 0)).refine_to_length(0.35)
        part = packed(mesh(shaft), "pin", 2)
        part["x"] = x
        shafts.append(part)
    cutshaft = (
        snap.flex_mesh()
        .trim_by_plane((0, -1, 0), 0)
        .trim_by_plane((0, 0, 1), snap.ROOT - 1.0)
    )
    cap = (
        caps[0]
        .translate((-stack.HALF, 0, 0))
        .trim_by_plane((1, 0, 0), -snap.BOSS)
        .trim_by_plane((0, -1, 0), 0)
    )
    detail = [packed(mesh(cutshaft), "pin", 1), packed(mesh(cap), "bar")]
    whole = snap.flex_mesh().trim_by_plane((0, 0, 1), snap.ROOT - 1.0)
    solid = [
        packed(mesh(whole), "pin", 1),
        packed(
            mesh(
                caps[0]
                .translate((-stack.HALF, 0, 0))
                .trim_by_plane((1, 0, 0), -snap.BOSS)
            ),
            "bar",
        ),
    ]
    p = {
        "half": stack.HALF,
        "floor": snap.FLOOR,
        "shoulder": snap.SHOULDER,
        "nose": snap.NOSE,
        "radius": snap.R,
        "seat": stack.CAP,
        "throat": snap.THROAT,
        "land": snap.LAND,
        "end": snap.END,
        "play": snap.PLAY,
        "plate": snap.PLATE,
        "squeeze": snap.SQUEEZE,
        "root": snap.ROOT,
        "well": snap.WELL,
        "short": round(stack.checks(False)["width_mm"], 2),
        "snap": round(caps[0].bounding_box()[5] - caps[1].bounding_box()[2], 2),
    }
    return {
        "common": common,
        "old": old,
        "bars": bars,
        "pins": shafts,
        "detail": detail,
        "solid": solid,
        "params": p,
    }


def build():
    data = make()
    cpu = (HERE.parent / "click_viewer" / "cpu.js").read_text()
    code = (HERE / "snap.js").read_text().replace("/*RENDER*/", cpu)
    doc = (
        (HERE / "snap.html.in")
        .read_text()
        .replace("/*ENGINE*/", code)
        .replace("__MODEL__", json.dumps(data, separators=(",", ":")))
    )
    dest = snap.OUT / "Blue-03-snap.html"
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_text(doc)
    print(dest, dest.stat().st_size, data["params"])


if __name__ == "__main__":
    build()
