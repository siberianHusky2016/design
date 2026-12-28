"""The two revisions share every cable, pose, O-ring, guide and winding."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np

from design.core.geometry import mesh

from ..sculpt import viewer as study06
from . import cam, trim


def geometry():
    baseline = study06.geometry()
    updates = {}
    for p in cam.display_parts(cam.build(0.0)[0], 0.0):
        if p.label[:2] not in ("02", "11", "12") and p.label not in (
            "18_model",
            "18_pin_paint",
        ):
            continue
        part = mesh(p.geom)
        assert len(part.vertices) < 65536
        geo = [
            b64encode(np.asarray(arr, dtype=dtype).tobytes()).decode("ascii")
            for arr, dtype in [(part.vertices, "<f4"), (part.faces, "<u2")]
        ]
        updates[p.label] = [p.label, p.color, p.motion, p.side, p.sign, geo]
    assert len(updates) == 5
    return {
        "before": baseline,
        "updates": updates,
        "triangle": [trim.HALF_BASE, trim.BASE_Y, trim.TIP_Y],
    }


def write():
    folder = Path(__file__).parent.resolve()
    vendor = folder.parents[2] / "core/vendor"
    page = (folder / "viewer.html.in").read_text()
    for tag, value in [
        ("LIBRARY", (vendor / "three.min.js").read_text()),
        ("LICENSE", (vendor / "three.LICENSE").read_text()),
        ("STUDY", json.dumps(geometry(), separators=(",", ":"))),
    ]:
        page = page.replace("/* " + tag + " */", value)
    cam.OUT.mkdir(exist_ok=True, parents=True)
    (cam.OUT / "index.html").write_text(page)


if __name__ == "__main__":
    write()
