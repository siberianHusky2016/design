"""Offline inspection of the Study 12 cam, with Study 11 as a fixed reference."""

import json
from base64 import b64decode, b64encode
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely.affinity import rotate

from design.core.geometry import mesh_of

from ...fit import cam as stem
from ...viewer import packed
from .. import cam, stack
from . import body, head, model, protector


def sleeve_weights(geo):
    """Move only the helical section. Check both extended cuffs against CAD."""
    points = np.frombuffer(b64decode(geo[0]), dtype="<f4").reshape(-1, 3).astype(float)
    y = points[:, 1]
    factors = protector.offset_factors(points)
    assert np.max(factors[y > -stem.TOP - 1.9]) == 0
    assert np.min(factors[y < -stem.BAR + 1.9]) == 1
    for stroke in (head.travel(0.5), head.travel(1)):
        posed = points.copy()
        posed[:, 1] -= stroke * factors
        exact = mesh_of(protector.sleeve(stroke)).vertices
        assert cKDTree(exact).query(posed)[0].max() < 0.001
        assert cKDTree(posed).query(exact)[0].max() < 0.001
    return b64encode(factors.astype("<f4").tobytes()).decode("ascii")


def frame(i):
    t = i / 46
    leads = {}
    for sign in cam.SIDES:
        path, crimp = head.lead(t, 1, sign)
        leads[sign] = [np.round(path, 5).tolist(), np.round(crimp, 5).tolist()]
    angle = head.BLUE.sweep * t
    profile = rotate(cam.outline(head.BLUE), -angle, origin=(-stack.HALF, 0))
    ring = cam.ring(head.BLUE, t, 1, 1).translate((0, 0, -stack.GROOVES[1]))
    return {
        "leads": leads,
        "angle": angle,
        "travel": head.travel(t),
        "span": 2 * profile.bounds[2],
        "hoop": packed(ring),
    }


def stop_details(current, poses):
    """Measure the installed stop and show only the overlapping face area."""
    collar = body.loop()
    crimps = [p.geom for p in current if p.label == "16_splice"]
    assert len(crimps) == 2
    for pose in poses:
        stroke = pose["travel"]
        pose["gap"] = body.CONTACT - stem.BASE - stroke
        pose["crimpGap"] = min(
            collar.min_gap(tube.translate((0, -stroke, 0)), 20) for tube in crimps
        )
    assert abs(poses[-1]["gap"]) < 0.0001
    # Sections just inside each solid avoid ambiguous coplanar boundaries.
    fixed = collar.rotate((-90, 0, 0)).slice(body.CONTACT + 0.0001)
    moving = protector.trigger().rotate((-90, 0, 0)).slice(stem.BASE - 0.0001)
    patch = fixed ^ moving
    assert not patch.is_empty()
    # A thin colored overlay is for the viewer only. Keep the two outer
    # faces exactly on their respective planes, even at full travel.
    return {
        "faces": [
            packed(g.rotate((90, 0, 0))) for g in patch.extrude(0.06).decompose()
        ],
        "contact": body.CONTACT,
        "base": stem.BASE,
        "tip": body.TIP,
        "insertion": body.INSERTION,
        "rest": body.REST,
        "width": body.REST_WIDTH,
        "depth": body.REST_DEPTH,
        "dish": body.DISH,
    }


def data():
    current, paths = model.build()
    old, old_paths = model.prior()
    weights = None

    def part(p, move):
        nonlocal weights
        mode = p.motion if move else "fixed"
        geo = None if mode in ("tube", "ring") else packed(p.geom)
        if mode == "helix":
            weights = sleeve_weights(geo)
        return [p.label, p.color, mode, p.side, p.sign, geo]

    parts = [part(p, True) for p in current]
    # In the exploded view, the tongues stay with the guide and trigger.
    # The window rims stay with the sleeve, including its moving lower cuff.
    guard = protector.sleeve()
    for end in (protector.GUIDE, protector.TRIGGER):
        for side in cam.SIDES:
            motion = "trigger" if end == protector.TRIGGER else "fixed"
            shape = protector.place(protector.finger(end, side), end, side)
            parts.append(["99_hook", "#ff862d", motion, 0, 0, packed(shape)])
            rim = guard ^ protector.receiver(end, side, extra=0.23)
            parts.append(["98_socket", "#00b4a5", motion, 0, 0, packed(rim)])
    assert weights
    poses = [frame(i) for i in range(47)]
    for (side, sign), path in paths.items():
        assert np.allclose(
            path, np.array(poses[0]["leads"][sign][0]) * [1, 1, side], atol=1e-5
        )
    return {
        "current": parts,
        "old": [part(p, False) for p in old],
        "oldPaths": [np.round(p, 5).tolist() for p in old_paths.values()],
        "weights": weights,
        "poses": poses,
        "stop": stop_details(current, poses),
        "grooves": head.GROOVES,
        "half": stack.HALF,
        "bar": protector.FACE[protector.TRIGGER],
        "seat": protector.FACE[protector.GUIDE],
        "reach": protector.REACH,
        "window": [protector.WINDOW_Z, protector.WINDOW],
        "tread": head.THICK,
        "depth": body.DEPTH,
        "socket": body.FRONT - body.BACK,
    }


def write(payload):
    root = Path(__file__).resolve().parent
    vendor = root.parents[3] / "core/vendor"
    html = (
        (root / "viewer.html.in")
        .read_text()
        .replace("/* LIBRARY */", (vendor / "three.min.js").read_text())
        .replace("/* LICENSE */", (vendor / "three.LICENSE").read_text())
        .replace("/* STUDY */", json.dumps(payload, separators=(",", ":")))
    )
    model.OUT.mkdir(exist_ok=True, parents=True)
    dest = model.OUT / "Blue-03.html"
    dest.write_text(html)
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    write(data())
