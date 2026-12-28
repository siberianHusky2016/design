"""Generate an offline viewer with exact O-ring paths and four continuous leads."""

import json
from base64 import b64decode, b64encode
from pathlib import Path

import numpy as np

from design.core.geometry import mesh

from .. import model as m
from ..extend import viewer as previous
from ..rings import head
from ..viewer import packed
from . import cam as c


def geometry():
    parts, _ = c.build(0.0)
    static = []
    weights = None
    for p in c.display_parts(parts, 0):
        if p.label.startswith("18_"):
            paint = mesh(p.geom)
            geo = [
                b64encode(np.asarray(buf, dtype=dtype).tobytes()).decode("ascii")
                for buf, dtype in [(paint.vertices, "<f4"), (paint.faces, "<u2")]
            ]
        else:
            geo = None if p.motion in ("tube", "ring") else packed(p.geom)
        if p.motion == "helix":
            # Preserve the width of the winding. End rings are fully rigid.
            points = (
                np.frombuffer(b64decode(geo[0]), dtype="<f4")
                .reshape(-1, 3)
                .astype(float)
            )
            x, y, z = points.T
            factors = 1 - c.cover.offset_factors(np.c_[x, -z, y + c.BAR])
            assert (
                np.max(factors[y > -c.TOP - 1.9]) == 0
                and np.min(factors[y < -c.BAR + 1.9]) == 1
            )
            weights = b64encode(factors.astype("<f4").tobytes()).decode("ascii")
            # Confirm that the browser deformation matches the exported solid
            # even if the manifold library reorders the vertices.
            from scipy.spatial import cKDTree

            for stroke in [c.travel(0.5), c.travel(1)]:
                pose = points.copy()
                pose[:, 1] -= stroke * factors
                exact = mesh(
                    c.cover.sleeve(c.GUARD + stroke)
                    .rotate((-90, 0, 0))
                    .translate((0, -c.BAR - stroke, 0))
                )
                assert cKDTree(exact.vertices).query(pose)[0].max() < 0.001
        static.append([p.label, p.color, p.motion, p.side, p.sign, geo])
    frames = []
    for i in range(47):
        t = i / 46
        # Both faces of the shared cable slot are equidistant from its center.
        # Preserve the orientation of the crown loops from each handed solid.
        leads = {}
        for sign in m.SIDES:
            path, tubes = c.lead(t, 1, sign)
            # Trace one fixed distance along the material, not one fixed
            # point in the frame, to illustrate sliding through the nose.
            distance = np.r_[
                0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))
            ]
            dot = [np.interp(c.reach(0.0) + 7.5, distance, q) for q in path.T]
            leads[str(sign)] = [
                np.round(path, 5).tolist(),
                np.round(tubes, 5).tolist(),
                dot,
            ]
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
        "weights": weights,
        "free": c.cover.FREE,
        "seat": c.TOP,
        "bar": c.BAR,
        "entry": c.ENTRY,
        "active": c.cover.ACTIVE,
        "gap": c.cover.GAP_FREE,
        "frames": frames,
        "half": m.HALF,
        "ringZ": head.GROOVES,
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
    new = geometry()
    old = previous.geometry()
    for a, b in zip(old["frames"], new["frames"], strict=True):
        assert a.pop("hoop") == b["hoop"]
    (c.OUT / "index.html").write_text(
        html.replace("/* STUDY */", json.dumps([old, new], separators=(",", ":")))
    )


if __name__ == "__main__":
    write()
