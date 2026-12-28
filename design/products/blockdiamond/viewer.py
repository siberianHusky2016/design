"""Pack the actual assembly, sampled spring shapes and four cable routes for local use."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np

from . import model as m
from . import spring
from .assembly import OUT, build, mesh_of, routed
from .checks import kinematics


def packed(solid):
    obj = mesh_of(solid)
    assert len(obj.vertices) < 65535
    return [
        b64encode(np.asarray(data, dtype=dtype).tobytes()).decode("ascii")
        for data, dtype in [(obj.vertices, "<f4"), (obj.faces, "<u2")]
    ]


def data():
    items, _ = build(0)
    parts = []
    for i in items:
        parts.append(
            [
                i.label,
                i.color,
                i.motion,
                i.side,
                i.sign,
                packed(i.geom) if i.motion not in ["spring", "tube"] else None,
            ]
        )
    motion = []
    for t in np.linspace(0, 1, 47):
        metrics = kinematics(t)
        helix = (
            spring.sleeve(metrics["sleeve_mm"])
            .rotate((-90, 0, 0))
            .translate((0, -m.SEAT, 0))
        )
        row = {
            "values": {k: round(float(v), 5) for k, v in metrics.items()},
            "helix": packed(helix),
            "cables": {},
        }
        for side in m.SIDES:
            for sign in m.SIDES:
                path, tubes = routed(t, side, sign)
                row["cables"][f"{side},{sign}"] = [
                    np.round(path, 4).tolist(),
                    np.round(tubes, 5).tolist(),
                ]
        motion.append(row)
    # A display-only section isolates the front outer finger at the collar.
    cut = m.M.cube([30, 40, 46]).translate([-15, -m.COLLAR + 5.4, -30])
    return {
        "parts": parts,
        "steps": motion,
        "half": m.HALF,
        "cut": packed(items[2].geom - cut),
        "lever": m.PIN,
        "pinZ": m.LAYERS[1][0] + m.THICK + 3.4,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    vendor = root.parents[1] / "core/vendor"
    html = (root / "viewer.html.in").read_text()
    html = html.replace("/* THREE */", (vendor / "three.min.js").read_text()).replace(
        "/* LICENSE */", (vendor / "three.LICENSE").read_text()
    )
    (OUT / "index.html").write_text(
        html.replace("/* ASSEMBLY */", json.dumps(data(), separators=(",", ":")))
    )
