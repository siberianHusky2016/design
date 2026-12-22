"""Toytem No. 2 black oxide assembly. All dimensions in mm."""

import base64
import json
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import affinity as af
from shapely.geometry import box

from cams.Toytem.src import toytem as t
from shared.cams import model as m
from shared.cams.contours import rounded_plate

from . import head, snap, stem


def round_post(fixed):
    # 2.8 mm straight between the root blend and the beginning of the flare.
    profile = (
        [
            (0, 6.32),
            (6.07, 6.32),
            (6.07, 6.4),
            (5.96, 6.47),
            (5.81, 6.77),
            (5.8, 11.52),
            (5.75, 11.74),
            (5.55, 11.93),
            (5.3, 12),
        ]
        if fixed
        else [(0, 11.92), (4.62, 11.92), (4.62, 12.0)]
    )
    profile += [
        (4.5, 12.0),
        (4.31, 12.04),
        (4.14, 12.15),
        (4.03, 12.3),
        (4.0, 12.5),
        (4.0, 15.3),
        (6.87, 18.17),
        (6.97, 18.31),
        (7.0, 18.47),
        (7.0, 20.15),
        (6.96, 20.36),
        (6.84, 20.54),
        (6.67, 20.66),
        (6.45, 20.7),
        (0.0, 20.7),
    ]
    return head.turn(profile, 96)


@lru_cache(None)
def trigger():
    blank = rounded_plate(t.short_outline(), 5.2, 1.67, 0.22).translate((0, 0, 6.8))
    pad = (t.short_outline() & box(20.2, -9, 47, 10)).buffer(-2.4).buffer(2.4)
    saddle = rounded_plate(pad, 6.35, 0.0, 1.7).translate((0, 0, 0.8))
    # Slide the one-piece bar up the stem from its open bottom end.
    blank += saddle + saddle.mirror((1, 0, 0))
    blank += rounded_plate(m.slot(0, 0, -16, 10), 1.8, 0.14, 0.32).translate(
        (0, 0, 0.8)
    )
    blank += m.prism(m.slot(0, 0, -16, 6), 4.5, 2.5)
    for side in (-1, 1):
        p = (14.5 * side, 0, 0)
        journal = head.turn(
            [
                (0, 11.9),
                (2.69, 11.9),
                (2.69, 12),
                (2.54, 12.06),
                (2.5, 12.18),
                (2.5, 17.29),
                (2.39, 17.4),
                (0, 17.4),
            ]
        )
        blank += journal.translate(p)
        holes = head.nut_recess().translate((0, 0, 6.8)) + m.post(head.PILOT, 12, 6.5)
        blank -= holes.translate(p)
    blank += round_post(False)
    return blank


def mark():
    a, p, b = sorted(t.icon().geoms, key=lambda g: g.centroid.y)

    def enlarge(g):
        return af.scale(g, 1.5, 1.5, origin=(0, 0))

    dot = enlarge(p).centroid
    for i, g in enumerate((a, b)):
        path = enlarge(g).buffer(0.25).simplify(0.025)
        yield "Emblem arc " + str(i + 1), "ink", m.prism(path, 0.6, 20.7)
    yield (
        "Emblem centre",
        "red",
        rounded_plate(m.circle(2.4, dot.x, dot.y), 0.6, 0.16).translate((0, 0, 20.7)),
    )


@lru_cache(None)
def frame():
    rail, loop, clip = snap.joint()
    post = round_post(True).translate((0, -44, 0))
    rail += post + post.mirror((0, 0, 1))
    return [
        ("One-piece stem", "body", rail),
        ("Thumb saddle", "body", loop),
        ("Snap clip", "body", clip),
        *stem.inlays(),
    ]


def assembly(front=64.0, back=64.0):
    parts = frame() + head.head(front, back)
    for side, name, d in ((1, "Front", front), (-1, "Rear", back)):
        parts.append(
            (name + " trigger", "body", head.locate(trigger(), y=-d, side=side))
        )
        rubber = m.slot(0, -44, -d, 10.01) - m.slot(0, -44, -d, 8.01)
        band = rounded_plate(rubber, 1.6, 0.2, 0.2).translate((0, 0, 13.1))
        parts.append((name + " return", "band", head.locate(band, side=side)))
    parts.extend([(name, mat, s.translate((0, -front, 0))) for name, mat, s in mark()])
    return parts


@lru_cache(None)
def ribbon():
    # Existing optional decorative ribbon path, shifted up through the new eyes.
    raw = Path("shared/cams/docs/assembly.html").read_text()
    vs, fs, uv = json.JSONDecoder().raw_decode(raw.split("window.slingMesh=")[1])[0]

    def flat(s, dtype, k):
        return np.frombuffer(base64.b64decode(s), dtype=dtype).reshape(-1, k)

    v = flat(vs, "<f4", 3).astype(float)
    v[:, 1] += 2.75 * np.exp(
        -(((np.abs(v[:, 0]) - 21.5) / 9.5) ** 4) - ((v[:, 1] + 150) / 11.0) ** 4
    )
    f = flat(fs, "<u2", 3)
    mesh = tm.Trimesh(v, f, process=False)
    return mesh, flat(uv, "<f4", 2)


def explode(name):
    sign = -1 if name.startswith("Rear") else 1
    lr = -1 if "left" in name else 1
    z = lambda x: (0, 0, x * sign)
    if name.startswith(("Thumb", "TOYTEM", "Ribbon")):
        return (0, -24, 24)
    if name == "Snap clip":
        return (45, 0, 0)
    if name.endswith("trigger") or name.startswith("Emblem"):
        return z(41)
    if name.endswith("return"):
        return z(93)
    if "axle" in name:
        if "screw" in name:
            return z(148)
        if "sleeve" in name:
            return z(91)
        if "cap" in name:
            return z(88)
        return z(106)
    if "lower" in name:
        return z(85 if "screw" in name else 26)
    if "upper" in name:
        return z(
            (67 if lr == -1 else 51) if "screw" in name else (22 if lr == -1 else 89)
        )
    if name.endswith("link"):
        return z(59)
    if name.endswith("lobe"):
        return z(41 if lr == -1 else 74)
    return z(0)


def meshes(front=64.0, back=64.0, sling=True):
    rows = [
        (name, mat, m.mesh_of(s), explode(name))
        for name, mat, s in assembly(front, back)
    ]
    if sling:
        rows.append(("Ribbon", "ribbon", ribbon()[0].copy(), explode("Ribbon")))
    return rows


def check(front, back):
    parts = assembly(front, back)
    print("Pose", front, back, len(parts))
    for name, mat, s in parts:
        m.mesh_of(s)
    for (a, ma, sa), (b, mb, sb) in combinations(parts, 2):
        p, q = np.array(sa.bounding_box()), np.array(sb.bounding_box())
        if (np.minimum(p[3:], q[3:]) - np.maximum(p[:3], q[:3]) < 1e-6).any():
            continue
        v = (sa ^ sb).volume()
        if v > 0.0001:
            print("intersection", a, b, v)


if __name__ == "__main__":
    for a, b in [(64, 64), (73, 73), (82, 82), (64, 82), (82, 64)]:
        check(a, b)
