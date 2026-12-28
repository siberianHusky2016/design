"""Nominal B4 assembly, with real return loops and fastener envelopes."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh as tm

from design.components.hardware import screw, wire
from design.core.geometry import mesh_of

from . import model as m
from . import spring

OUT = Path(__file__).resolve().parents[3] / "build" / "blockdiamond"


@dataclass
class Item:
    label: str
    geom: md.Manifold
    color: str
    motion: str = "fixed"
    side: int = 0
    sign: int = 0


def put(obj, side, z=0):
    return m.reflect(obj.translate((0, 0, z)), 2, side)


def mount(obj, side, sign, t, z):
    rotor = (
        obj.translate((m.HALF, 0, 0))
        .rotate((0, 0, -m.SWEEP * t))
        .translate((-m.HALF, 0, 0))
    )
    return put(m.reflect(rotor, 0, sign), side, z)


def routed(t, side, sign, play=0):
    z = np.array([0.0, 0.0, side])
    x, y = m.cable_eye(t)
    base, level = m.LAYERS[sign]
    face = np.array([sign * x, y, side * (base + m.THICK + play)])
    eye = np.array([sign * x, y, side * level])
    wing = np.array([sign * m.PORT_X, -m.GRIP - m.travel(t), side * m.LEVEL])
    down = wing - eye
    down /= np.linalg.norm(down)
    across = np.array([-sign * down[1], sign * down[0], 0])
    across /= np.linalg.norm(across)
    lateral = z - np.dot(z, down) * down
    lateral /= np.linalg.norm(lateral)
    u = eye + 10.5 * down
    d = wing - 12.0 * down
    dx, dy = m.polar(1, m.START - m.SWEEP * t)
    axis = np.array([sign * dx, dy, 0])
    crown = face - z * m.CROWN_DEPTH
    ut = u + wire.STRANDS * across
    dt = d + wire.STRANDS * lateral
    r = wire.TUBE[2] / 2
    b = r + wire.TAIL
    path = np.array(
        [
            ut + b * down,
            ut - r * down,
            *wire.upper_leg(face + wire.ARCH * axis, z, ut - r * down)[::-1],
            *wire.arc(crown, axis, -z),
            *wire.upper_leg(face - wire.ARCH * axis, z, u - r * down),
            u - r * down,
            u + r * down,
            d - r * down,
            d + r * down,
            wing - wire.ARCH * z,
            *wire.arc(wing + [0, -wire.WING_TURN, 0], -z, np.array([0, -1, 0])),
            wing + wire.ARCH * z,
            dt + r * down,
            dt - b * down,
        ]
    )
    # Local cylinder axes are aligned with each long straight pass.
    return path, [
        (pos + wire.STRANDS / 2 * lat, down) for pos, lat in [(u, across), (d, lateral)]
    ]


def crimp(pos, axis):
    radius = wire.ENVELOPE[0] / 2
    a = md.Manifold.cylinder(wire.ENVELOPE[1], radius, radius, 32, True)
    v = np.array([1.0, 0, 0])
    p = np.cross(axis, v)
    p /= np.linalg.norm(p)
    return a.transform(wire.axes_matrix(p, np.cross(axis, p), axis, pos)[:3])


@lru_cache(None)
def spine_screw():
    head, nut = screw.fasteners(m.TOP, m.NUT)
    return [
        head.solid.transform(head.matrix[:3]),
        nut.solid.transform(nut.matrix[:3]).rotate((0, 30, 0)),
    ]


@lru_cache(None)
def lateral_screw():
    head, nut = screw.fasteners(-m.HEAD_SEAT, m.HEAD_SEAT)
    return [
        head.solid.transform(head.matrix[:3]).rotate((90, 0, 0)),
        nut.solid.transform(nut.matrix[:3]).rotate((90, 0, 30)),
    ]


def build(t, play=0, with_spring=True):
    items = []
    paths = {}

    def add(*args):
        items.append(Item(*args))

    D = m.designs()
    for i, (n, part) in enumerate(D.items(), 1):
        if i > 5:
            break
        delta = {3: m.compression(t), 5: m.travel(t)}.get(i, 0.0)
        add(
            n,
            part.solid.translate((0, -delta, 0)),
            m.COLORS[part.color],
            {3: "slider", 5: "trigger"}.get(i, "fixed"),
        )
    for side in m.SIDES:
        for sign, (z, _) in m.LAYERS.items():
            shift = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            nn = "06_right" if sign > 0 else "07_left"
            add(
                nn, mount(m.lobe(), side, sign, t, z + shift), m.BLUE, "fan", side, sign
            )
            path, ends = routed(t, side, sign, shift)
            paths[side, sign] = path
            for j, (p, axis) in enumerate(ends):
                add(
                    "16_crimp_" + ("upper" if j == 0 else "lower"),
                    crimp(p, axis),
                    m.STEEL,
                    "tube",
                    side,
                    sign,
                )
        for x in (-m.HALF, m.HALF):
            for n, z in [
                ("08_inner_bush", 4.8),
                ("09_outer_bush", 9.8),
                ("10_spacer", 17.7),
            ]:
                add(
                    n,
                    put(D[n].solid.translate((x, 0, 0)), side, z),
                    m.WHITE,
                    "fixed",
                    side,
                )
        cap = "11_head_cap" if side == 1 else "12_nut_cap"
        add(cap, put(D[cap].solid, side), m.BLACK, "fixed", side)
    if with_spring:
        coil = (
            spring.sleeve(spring.INSTALLED - m.compression(t))
            .rotate((-90, 0, 0))
            .translate((0, -m.SEAT, 0))
        )
        add("13_sleeve", coil, m.BLACK, "spring")
    for name, g in zip(["14_guide_screw", "15_guide_nut"], spine_screw()):
        add(name, g, m.STEEL)
    for x in [-m.HALF, m.HALF]:
        for name, g in zip(["14_axle_screw", "15_axle_nut"], lateral_screw()):
            add(name, g.translate((x, 0, 0)), m.STEEL)
    return items, paths


def tubing(path):
    # Use a continuous triangulated tube, including the loop through the ports.
    s = path[np.r_[True, np.linalg.norm(np.diff(path, axis=0), axis=1) > 1.0e-6]]
    dirs = np.gradient(s, axis=0)
    dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    v = np.array([1.0, 0.0, 0.0])
    rings = []
    n = 10
    ang = np.arange(n) * 2 * np.pi / n
    for pt, d in zip(s, dirs):
        v -= d * np.dot(v, d)
        v /= np.linalg.norm(v)
        rings.append(
            pt
            + wire.WIRE
            / 2
            * (np.cos(ang)[:, None] * v + np.sin(ang)[:, None] * np.cross(d, v))
        )
    i = np.arange(n * (len(rings) - 1)).reshape(-1, n)
    j = np.roll(i, -1, axis=1)
    f = np.vstack(
        [
            np.stack(a, axis=-1).reshape(-1, 3)
            for a in [(i, j, j + n), (i, j + n, i + n)]
        ]
    )
    return tm.Trimesh(np.array(rings).reshape(-1, 3), f, process=False)


def glb(t, name, folder=OUT):
    scene = tm.Scene()

    def add(n, g, c):
        g.apply_scale(0.001)
        material = tm.visual.material.PBRMaterial(
            name=n,
            baseColorFactor=list(bytes.fromhex(c[1:])) + [255],
            roughnessFactor=0.4,
            metallicFactor=0.6 if c == m.STEEL else 0.08,
        )
        g.visual = tm.visual.TextureVisuals(material=material)
        scene.add_geometry(g, geom_name=f"{n}_{len(scene.geometry):02d}")

    parts, paths = build(t)
    for part in parts:
        add(part.label, mesh_of(part.geom), part.color)
    for path in paths.values():
        add("17_cable", tubing(path), m.STEEL)
    scene.export(folder / name)
    print(name, len(scene.geometry), "nodes, mm", np.round(scene.extents * 1000, 3))


def stls():
    dest = OUT / "stl"
    dest.mkdir(exist_ok=True, parents=True)
    index = {}
    for n, d in m.designs().items():
        key = n + f"_x{d.qty}.stl"
        obj = mesh_of(d.solid.rotate(d.bed))
        obj.apply_translation(-obj.bounds[0])
        obj.export(dest / key)
        q = tm.load_mesh(dest / key)
        if not (
            q.is_volume
            and q.is_watertight
            and q.body_count == 1
            and q.is_winding_consistent
        ):
            raise ValueError((key, q.is_watertight, q.body_count, q.is_volume))
        index[key] = {
            "qty": d.qty,
            "color": d.color,
            "size_mm": np.round(q.extents, 3).tolist(),
            "solid_mm3": round(q.volume, 3),
            "faces": len(q.faces),
        }
    (OUT / "parts.json").write_text(json.dumps(index, indent=2) + "\n")
    print("Copies outside spring plate", sum(v["qty"] for v in index.values()))


def overlaps(items):
    boxes = np.array([i.geom.bounding_box() for i in items])
    bad = []
    for i, a in enumerate(items):
        for j in range(i):
            b = items[j]
            if (
                np.min(boxes[i, 3:] - boxes[j, :3]) < 1.0e-6
                or np.min(boxes[j, 3:] - boxes[i, :3]) < 1.0e-6
            ):
                continue
            overlap = a.geom ^ b.geom
            assert overlap.status() == md.Error.NoError, (a.label, b.label)
            v = overlap.volume()
            if v > 1.0e-5:
                bad.append((a.label, b.label, round(v, 6)))
    return bad


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    for t in (0, 0.5, 1):
        a, p = build(t)
        print(t, overlaps(a), flush=True)
        print([wire.marks(x)[1] for x in p.values()])
    stls()
    glb(0, "open.glb")
    glb(1, "closed.glb")
