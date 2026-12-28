"""Generate an offline viewer with exact O-ring paths and four short cable loops."""

import json
from pathlib import Path

import numpy as np

from .. import model as m
from ..viewer import packed
from . import cam as c
from . import head


def geometry():
    parts, _ = c.build(0.0)
    static = []
    for p in parts:
        geo = None if p.motion in ("tube", "ring") else packed(p.geom)
        static.append([p.label, p.color, p.motion, p.side, p.sign, geo])
    frames = []
    for i in range(47):
        t = i / 46
        # Both faces of the shared cable slot are equidistant from its center.
        # Preserve the orientation of the crown loops from each handed solid.
        leads = {}
        for sign in m.SIDES:
            path, tubes = c.head_lead(t, 1, sign)
            leads[str(sign)] = [np.round(path, 5).tolist(), np.round(tubes, 5).tolist()]
        ring = packed(head.ring(t, 1, 1))
        frames.append(
            {
                "lead": leads,
                "hoop": ring,
                "travel": c.travel(t),
                "stretch": 100 * (head.path_length(t) / head.CENTER_LENGTH - 1),
                "length": head.path_length(t),
            }
        )
    return {
        "parts": static,
        "frames": frames,
        "half": m.HALF,
        "ringZ": head.GROOVES,
        "loop": np.round(c.loop()[0], 5).tolist(),
    }


def write():
    root = Path(__file__).resolve().parent
    vendor = root.parents[2] / "core" / "vendor"
    html = (
        (root / "viewer.html.in")
        .read_text()
        .replace("/* LIBRARY */", (vendor / "three.min.js").read_text())
        .replace("/* LICENSE */", (vendor / "three.LICENSE").read_text())
    )
    c.OUT.mkdir(parents=True, exist_ok=True)
    (c.OUT / "index.html").write_text(
        html.replace("/* STUDY */", json.dumps(geometry(), separators=(",", ":")))
    )


if __name__ == "__main__":
    write()
