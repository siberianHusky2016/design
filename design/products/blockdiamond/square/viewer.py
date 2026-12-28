"""Reuse all Study 08 poses and switch the one moving spiral mesh in place."""

import json
from base64 import b64decode, b64encode
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from design.core.geometry import mesh_of

from ..bars import viewer as previous
from ..sculpt import cam as core
from ..sculpt import cover as old
from ..viewer import packed
from . import cam, cover


def svg(poly):
    return " ".join(
        "M" + " ".join(f"{x:.4f},{y:.4f}" for x, y in loop) + "Z"
        for loop in poly.to_polygons()
    )


def geometry():
    data = previous.geometry()
    spring = next(p for p in cam.build(0)[0] if p.motion == "helix")
    geo = packed(spring.geom)
    points = np.frombuffer(b64decode(geo[0]), dtype="<f4").reshape(-1, 3).astype(float)
    x, y, z = points.T
    factors = 1 - cover.offset_factors(np.c_[x, -z, y + cam.BAR])
    assert np.allclose(factors[y > -cam.TOP - 1.35], 0) and np.allclose(
        factors[y < -cam.BAR + 1.2], 1
    )
    for t in [0.5, 1.0]:
        d = cam.travel(t)
        pose = points.copy()
        pose[:, 1] -= d * factors
        actual = mesh_of(
            cover.sleeve(cover.FREE + d)
            .rotate((-90, 0, 0))
            .translate((0, -cam.BAR - d, 0))
        )
        assert cKDTree(actual.vertices).query(pose)[0].max() < 0.001
    data["squareMesh"] = geo
    data["squareWeights"] = b64encode(factors.astype("<f4").tobytes()).decode("ascii")
    data["cross"] = [svg(old.sleeve().slice(0.4)), svg(cover.body_section())]
    data["spine"] = svg(core.bridge().rotate((90, 0, 0)).slice(-54))
    assert data["spine"]
    for frame in data["frames"]:
        h = cover.FREE + frame["travel"]
        frame["sections"] = [svg(obj.sleeve(h).slice(h / 2)) for obj in (old, cover)]
    return data


def write():
    root = Path(__file__).resolve().parent
    vendor = root.parents[2] / "core/vendor"
    page = (root / "viewer.html.in").read_text()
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
