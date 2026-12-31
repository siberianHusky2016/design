"""Offline inspection of the Study 12 cam, with Study 11 as a fixed reference."""

import json
from base64 import b64decode, b64encode
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.spatial import cKDTree

from design.core.geometry import mesh_of

from ...fit import cam as stem
from ...viewer import packed
from .. import cam, stack
from . import body, head, model, protector
from .specs import BLUE, STROKE


@lru_cache(maxsize=1)
def sleeve_weights(positions):
    """Move only the helical section. Check both extended cuffs against CAD."""
    points = (
        np.frombuffer(b64decode(positions), dtype="<f4").reshape(-1, 3).astype(float)
    )
    y = points[:, 1]
    factors = protector.offset_factors(points)
    assert np.max(factors[y > -stem.TOP - 1.9]) == 0
    assert np.min(factors[y < -stem.BAR + 1.9]) == 1
    for stroke in (head.travel(0.5), STROKE):
        posed = points.copy()
        posed[:, 1] -= stroke * factors
        exact = mesh_of(protector.sleeve(stroke)).vertices
        assert cKDTree(exact).query(posed)[0].max() < 0.001
        assert cKDTree(posed).query(exact)[0].max() < 0.001
    return b64encode(factors.astype("<f4").tobytes()).decode("ascii")


def frame(i, spec, xy):
    # Equal increments of trigger travel do not give equal rotation angles.
    # Invert the wire path for each size so their trigger positions agree.
    target = (i / 46) * head.travel(1, spec=spec)
    t = brentq(lambda u: head.travel(u, spec=spec) - target, 0, 1)
    leads = {}
    for sign in cam.SIDES:
        path, crimp = head.lead(t, 1, sign, spec=spec)
        leads[sign] = [np.round(path, 5).tolist(), np.round(crimp, 5).tolist()]
    angle = spec.sweep * t
    # Project the actual tread and stud mesh about its own pivot. The other
    # pair is its mirror, so either pair gives the full open/closed span.
    rad = np.deg2rad(angle)
    x = (xy[:, 0] + stack.HALF) * np.cos(rad) + xy[:, 1] * np.sin(rad) - stack.HALF
    ring = cam.ring(spec, t, 1, 1).translate((0, 0, -stack.GROOVES[1]))
    return {
        "leads": leads,
        "angle": angle,
        "travel": head.travel(t, spec=spec),
        "span": 2 * np.max(np.abs(x)),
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


def data(spec=BLUE):
    current, paths = model.build(spec=spec)
    old, old_paths = model.prior() if spec.key == "blue" else ([], {})
    weights = None

    def part(p, move):
        nonlocal weights
        mode = p.motion if move else "fixed"
        geo = None if mode in ("tube", "ring") else packed(p.geom)
        if mode == "helix":
            weights = sleeve_weights(geo[0])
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
    # Include each contact tangent from the analytical outline and check
    # both sides of the rotating solid, including the projecting stud.
    xy = np.vstack(
        (
            np.asarray(head.outline(spec).exterior.coords),
            mesh_of(head.lobe(spec)).vertices[:, :2],
        )
    )
    poses = [frame(i, spec, xy) for i in range(47)]
    assert np.isclose(poses[0]["span"], spec.span, atol=0.01)
    for (side, sign), path in paths.items():
        assert np.allclose(
            path, np.array(poses[0]["leads"][sign][0]) * [1, 1, side], atol=1e-5
        )
    return {
        "key": spec.key,
        "name": f"{spec.label} {spec.size}",
        "color": spec.color,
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


def write(payload, dest=None):
    root = Path(__file__).resolve().parent
    vendor = root.parents[3] / "core/vendor"
    html = (
        (root / "viewer.html.in")
        .read_text()
        .replace("/* LIBRARY */", (vendor / "three.min.js").read_text())
        .replace("/* LICENSE */", (vendor / "three.LICENSE").read_text())
        .replace("/* STUDY */", json.dumps(payload, separators=(",", ":")))
    )
    if dest is None:
        dest = model.OUT / "Blue-03.html"
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_text(html)
    print(dest, dest.stat().st_size)


def write_family(output: Path, specs):
    """Store a single copy of each geometry buffer, including shared parts."""
    designs = [data(spec) for spec in specs]
    keys = [item["key"] for item in designs]
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("Select at least one size and include each size only once.")
    for item in designs:
        assert np.allclose(
            [p["travel"] for p in item["poses"]],
            np.linspace(0, STROKE, 47),
            atol=0.0001,
        )
    buffers = {}

    def index(values):
        return [buffers.setdefault(value, len(buffers)) for value in values]

    for item in designs:
        for part in item["current"] + item["old"]:
            if part[-1] is not None:
                part[-1] = index(part[-1])
        for pose in item["poses"]:
            pose["hoop"] = index(pose["hoop"])
        item["stop"]["faces"] = [index(geo) for geo in item["stop"]["faces"]]
        item["weights"] = index([item["weights"]])[0]
    write({"designs": designs, "buffers": list(buffers)}, output / "family.html")


if __name__ == "__main__":
    write(data())
