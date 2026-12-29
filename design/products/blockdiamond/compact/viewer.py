"""Build a standalone three-size B4 viewer from the same parts as the GLBs."""

import json
from base64 import b64decode, b64encode
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely.affinity import rotate

from design.core.geometry import mesh

from ..viewer import packed
from . import cam as c
from . import stack


def sleeve_weights(geo, spec):
    # Keep the cuffs rigid and preserve the winding width. Verify the preview
    # against actual solids, independently of their Manifold vertex ordering.
    points = np.frombuffer(b64decode(geo[0]), dtype="<f4").reshape(-1, 3).astype(float)
    x, y, z = points.T
    factors = 1 - c.cover.offset_factors(np.c_[x, -z, y + c.stem.BAR])
    assert np.max(factors[y > -c.stem.TOP - 1.9]) == 0
    assert np.min(factors[y < -c.stem.BAR + 1.9]) == 1
    for stroke in (c.travel(spec, 0.5), c.travel(spec, 1)):
        pose = points.copy()
        pose[:, 1] -= stroke * factors
        exact = mesh(
            c.cover.sleeve(c.stem.GUARD + stroke)
            .rotate((-90, 0, 0))
            .translate((0, -c.stem.BAR - stroke, 0))
        )
        assert cKDTree(exact.vertices).query(pose)[0].max() < 0.001
    return b64encode(factors.astype("<f4").tobytes()).decode("ascii")


def frame(spec, i):
    t = i / 46
    leads = {}
    for sign in c.SIDES:
        path, tubes = c.lead(spec, t, 1, sign)
        # The dots track a station along each strand as it passes the guide.
        dist = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        dot = [np.interp(c.reach(spec, 0) + 7.5, dist, q) for q in path.T]
        leads[str(sign)] = [
            np.round(path, 5).tolist(),
            np.round(tubes, 5).tolist(),
            dot,
        ]
    profile = rotate(c.outline(spec), -spec.sweep * t, origin=(-stack.HALF, 0))
    return {
        "lead": leads,
        "hoop": packed(c.ring(spec, t, 1, 1)),
        "travel": c.travel(spec, t),
        "stretch": 100 * (c.path_length(spec, t) / c.NATURAL - 1),
        "angle": spec.sweep * t,
        "span": 2 * profile.bounds[2],
    }


def geometry():
    # Reuse mesh buffers across sizes and screw options in the single HTML file.
    ids, library, designs = {}, [], []

    def index(pair):
        key = tuple(pair)
        if key not in ids:
            ids[key] = len(library)
            library.append(pair)
        return ids[key]

    for spec in c.SIZES.values():
        static = []
        parts, _ = c.build(spec, 0)
        long = stack.build(True)
        weights = None
        for j, p in enumerate(c.display_parts(spec, parts, 0)):
            if p.label.startswith("18_"):
                paint = mesh(p.geom)
                geo = [
                    b64encode(np.asarray(buf, dtype=dtype).tobytes()).decode("ascii")
                    for buf, dtype in [(paint.vertices, "<f4"), (paint.faces, "<u2")]
                ]
            else:
                geo = None if p.motion in ("tube", "ring") else packed(p.geom)
            if p.motion == "helix":
                weights = sleeve_weights(geo, spec)
            other = None
            if p.label[:2] in ("11", "12", "14", "15"):
                assert long[j].label == p.label
                other = index(packed(long[j].geom))
            static.append(
                [
                    p.label,
                    p.color,
                    p.motion,
                    p.side,
                    p.sign,
                    None if geo is None else index(geo),
                    other,
                ]
            )
        assert weights and sum(p[-1] is not None for p in static) == 6
        designs.append(
            {
                "key": spec.key,
                "name": spec.label + " " + spec.size,
                "color": spec.color,
                "parts": static,
                "weights": weights,
                "frames": [frame(spec, i) for i in range(47)],
            }
        )
        print(spec.key, len(library), flush=True)
    return {
        "designs": designs,
        "library": library,
        "seat": c.stem.TOP,
        "free": c.stem.GUARD,
        "half": stack.HALF,
        "ringZ": stack.GROOVES,
        "barSpan": stack.PITCH + 2 * stack.BAR_R,
        "widths": [stack.checks(long)["width_mm"] for long in (False, True)],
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
    (c.OUT / "index.html").write_text(
        html.replace("/* STUDY */", json.dumps(new, separators=(",", ":")))
    )


if __name__ == "__main__":
    write()
