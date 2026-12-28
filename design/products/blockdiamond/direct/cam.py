"""Direct-lead B4, all distances in mm. The head is at y=0, thumb at negative Y."""

import json
from functools import lru_cache
from math import hypot, sqrt

import manifold3d as md
import numpy as np
import trimesh as tm
from shapely.geometry import box

from design.components.hardware import wire
from design.core.geometry import mesh_of
from design.core.validation import sweep_wire

from .. import assembly as a
from .. import model as m
from ..rings import head
from . import grip

OUT = a.OUT / "direct"
ENTRY = 25.8
TOP = 41.4
BAR = 69.0
BASE = 81.0
GUARD = BAR - TOP
GUIDE_X = 10.0
LANE = 3.29
PASSAGE = 1.42
BARREL = 11.60
SPLICE_Z = 5.42
SPLICE = BASE + 0.20
UPPER = 9.0
DOWEL_BORE = 2.94
CABLE = 180.0
KEY_DEPTH = 3.0
STEEL = m.STEEL


def slide(gap=0):
    return m.rr(5 + 2 * gap, 5.8 + 2 * gap, 2.05 + gap)


def travel(t):
    if not t:
        return 0.0
    x, y = m.cable_eye(t)
    x0, y0 = m.cable_eye(0.0)
    return sqrt(hypot(x0 - GUIDE_X, y0 + ENTRY) ** 2 - (x - GUIDE_X) ** 2) - y - ENTRY


def stages(ys, profiles):
    """Closed loft with a matching vertex count on all the rounded sections."""
    rows = []
    for y, p in zip(ys, profiles, strict=True):
        poly = np.asarray(p.exterior.coords)[:-1]
        rows.append(np.column_stack((poly[:, 0], np.full(len(poly), -y), poly[:, 1])))
    n = len(rows[0])
    j = np.arange((len(rows) - 1) * n).reshape((-1, n))
    k = np.roll(j, -1, axis=1)
    i = np.arange(1, n - 1)
    cap = np.c_[i * 0, i, i + 1]
    faces = np.vstack(
        [
            np.stack([j, k, k + n], axis=-1).reshape((-1, 3)),
            np.stack([j, k + n, j + n], axis=-1).reshape((-1, 3)),
            cap[:, ::-1],
            cap + (len(rows) - 1) * n,
        ]
    )
    obj = tm.Trimesh(np.vstack(rows), faces, process=False)
    if obj.volume < 0:
        obj.invert()
    assert obj.is_volume
    return md.Manifold(
        md.Mesh64(np.asarray(obj.vertices), np.asarray(obj.faces, dtype="u8"))
    )


def bridge():
    # Short rounded neck and a continuous guide. No collector ledge on the rail.
    crown = m.main_holes(m.xy(m.bar([(-m.HALF, 0), (m.HALF, 0)], 4.8), 9.6, -4.8))
    u = np.linspace(0, 1, 29)
    s = (1.0 - np.cos(np.pi * u)) / 2
    neck = stages(
        1 + 14 * u, [m.rr(11.8 - 6.8 * f, 9.6 - 3.8 * f, 3.65 - 1.6 * f) for f in s]
    )
    core = crown + neck + m.rail(slide(), 14.95, grip.STOP + 16.5)
    return m.main_holes(core) - m.post(DOWEL_BORE, 20, -10).rotate(
        (0, 90, 0)
    ).translate([0, -grip.CROSS, 0])


def ease(u):
    return 0.5 * (1 - np.cos(np.pi * u))


def fan_curve():
    """Upper bend. A smooth fall to the center ends in four straight bores."""
    u = np.linspace(0.0, 1.0, 48)
    return np.c_[
        GUIDE_X + (LANE - GUIDE_X) * ease(u),
        -ENTRY - (TOP - ENTRY) * u,
        head.PLANE + (LANE - head.PLANE) * ease(u),
    ]


def port_curve(sign):
    """From the central liner to the underside of the finger bar."""
    u = np.linspace(0, 1, 24)
    begin = BAR + KEY_DEPTH + 0.25
    return np.c_[
        np.full(len(u), LANE),
        -begin - (BASE - 1.15 - begin) * u,
        LANE + (SPLICE_Z + sign * wire.STRANDS / 2 - LANE) * ease(u),
    ]


def guide_blank():
    u = np.linspace(0.0, 1.0, 48)
    sections = []
    for i in u:
        v = ease(i)
        # The last profile blends into the round guard land.
        relief = 0.24 * ease(np.clip(((TOP - ENTRY) * i - 2.60) / 0.8, 0, 1)) * (1 - v)
        sections.append(
            m.rr(
                24.6 - 5.2 * v - 2 * relief,
                31.8 - 12.4 * v - 2 * relief,
                3.25 + 6.40 * v - relief,
            )
        )
    return stages(ENTRY + (TOP - ENTRY) * u, sections)


def key(extra=0.0):
    return m.circle(BARREL + 2 * extra) & box(-5.12 - extra, -7, 5.12 + extra, 7)


def mirrored(obj):
    return md.Manifold.batch_boolean(
        [m.reflect(m.reflect(obj, 0, s), 2, z) for z in m.SIDES for s in m.SIDES],
        md.OpType.Add,
    )


@lru_cache(None)
def guide():
    g = guide_blank()
    g += m.rail(m.circle(BARREL), TOP - 0.2, BAR)
    g += m.rail(key(), BAR - 0.2, BAR + KEY_DEPTH)
    g += m.rail(m.circle(19.4) - m.circle(17.3), TOP - 0.12, TOP + 1.35)
    g -= m.rail(slide(0.30), ENTRY - 1, BAR + KEY_DEPTH + 1)
    c = fan_curve()
    tool = sweep_wire(
        np.vstack((c[0] + [0, 1, 0], c, [LANE, -BAR - KEY_DEPTH - 1, LANE])), PASSAGE
    )
    # Bell mouth at the upper lead entrance and a lead-in at the spigot.
    tool += (
        md.Manifold.cylinder(1.8, 1.46, PASSAGE / 2, 44)
        .rotate((90, 0, 0))
        .translate((GUIDE_X, -ENTRY + 0.1, head.PLANE))
    )
    return g - mirrored(tool)


@lru_cache(None)
def trigger():
    g = grip.trigger_blank() - m.rail(slide(0.30), BAR - 3, BASE + 2)
    g -= m.rail(key(0.18), BAR - 2, BAR + KEY_DEPTH + 0.25)
    for side in m.SIDES:
        # The opposed tails terminate together under the bar, never on the guide.
        seat = m.rr(5.30, 2.90, 0.32)
        g -= m.rail(seat, BASE - 1.00, BASE + 1).translate((0, 0, side * SPLICE_Z))
        for sign in m.SIDES:
            c = port_curve(sign)
            tool = sweep_wire(
                np.vstack((c[0] + [0, 1, 0], c, c[-1] - [0, 2.5, 0])), 1.55
            )
            tool += (
                md.Manifold.cylinder(1.35, 1.13, 0.77, 36)
                .rotate((90, 0, 0))
                .translate((LANE, -BAR - KEY_DEPTH - 0.10, LANE))
            )
            tool += m.rail(
                m.bar(
                    [
                        (LANE, SPLICE_Z + sign * wire.STRANDS / 2),
                        (1.69, SPLICE_Z + sign * wire.STRANDS / 2),
                    ],
                    0.67,
                ),
                BASE - 1.00,
                BASE + 0.5,
            )
            g -= m.reflect(m.reflect(tool, 0, sign), 2, side)
    return g


@lru_cache(None)
def designs():
    return {
        "01_bridge": m.Part(bridge(), 1, "white", (-90, 0, 0)),
        "02_thumb": m.Part(grip.thumb(), 1, "black", (0, -90, 0)),
        "03_fairlead": m.Part(guide(), 1, "blue", (-90, 0, 0)),
        "04_dowel": m.Part(grip.dowel(), 1, "white", (0, 90, 0)),
        "05_trigger": m.Part(trigger(), 1, "black", (90, 0, 0)),
        **head.designs(),
    }


def lead(t, side, sign, play=0.0):
    """One strand from the lobe, down its own passage and into a paired bottom crimp."""
    x, y = m.cable_eye(t)
    facez = head.LAYERS[sign][0] + (head.THICK if sign < 0 else 0) + play
    eye = np.array([sign * x, y, side * head.PLANE])
    face = eye.copy()
    face[2] = side * facez
    delta = np.array([0.0, -travel(t), 0.0])
    flip = np.array([sign, 1, side])
    inlet = fan_curve() * flip + delta
    udir = inlet[0] - eye
    udir /= np.linalg.norm(udir)
    across = np.array([-sign * udir[1], sign * udir[0], 0])
    normal = np.array([0, 0, -sign * side])
    u = eye + UPPER * udir
    dx, dy = m.polar(1, m.START - m.SWEEP * t)
    axis = np.array([sign * dx, dy, 0])
    crown = face - normal * m.CROWN_DEPTH
    ut = u + wire.STRANDS * across
    r = wire.TUBE[2] / 2
    lower = port_curve(sign)
    theta = np.linspace(0.06, np.pi / 2, 17)
    radius = SPLICE + lower[-1, 1]
    turn = np.c_[
        LANE - radius * (1 - np.cos(theta)),
        lower[-1, 1] - radius * np.sin(theta),
        np.full(len(theta), lower[-1, 2]),
    ]
    path = np.array(
        [
            ut + (r + wire.TAIL) * udir,
            ut - r * udir,
            *wire.upper_leg(face + wire.ARCH * axis, normal, ut - r * udir)[::-1],
            *wire.arc(crown, axis, -normal),
            *wire.upper_leg(face - wire.ARCH * axis, normal, u - r * udir),
            u - r * udir,
            u + r * udir,
            *inlet,
            *(lower * flip + delta),
            *(turn * flip + delta),
            np.array([-(r + wire.TAIL), -SPLICE, lower[-1, 2]]) * flip + delta,
        ]
    )
    return path, (u + wire.STRANDS / 2 * across, udir)


def splice(t, side):
    return (
        m.post(wire.ENVELOPE[0], wire.ENVELOPE[1], -wire.ENVELOPE[1] / 2)
        .rotate((0, 90, 0))
        .translate((0, -SPLICE - travel(t), side * SPLICE_Z))
    )


def build(t, play=0.0):
    parts = head.build(t, play)
    paths = {}
    shift = (0, -travel(t), 0)
    for name, p in list(designs().items())[:5]:
        moving = name.startswith(("03", "05"))
        parts.append(
            a.Item(
                name,
                p.solid.translate(shift) if moving else p.solid,
                m.COLORS[p.color],
                "trigger" if moving else "fixed",
            )
        )
    from . import cover

    helix = cover.sleeve(GUARD).rotate((-90, 0, 0)).translate((0, -BAR, 0))
    parts.append(a.Item("13_sleeve", helix.translate(shift), m.BLACK, "trigger"))
    for side in m.SIDES:
        parts.append(a.Item("16_splice", splice(t, side), STEEL, "trigger", side))
        for sign in m.SIDES:
            offset = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            path, up = lead(t, side, sign, offset)
            paths[side, sign] = path
            parts.append(a.Item("16_upper", a.crimp(*up), STEEL, "tube", side, sign))
    return parts, paths


def stls():
    d = OUT / "stl"
    d.mkdir(exist_ok=True, parents=True)
    inventory = {}
    for key, part in designs().items():
        obj = mesh_of(part.solid.rotate(part.bed))
        obj.apply_translation(-obj.bounds[0])
        fn = f"{key}_x{part.qty}.stl"
        obj.export(d / fn)
        mesh = tm.load_mesh(d / fn)
        assert (
            mesh.is_volume
            and mesh.is_watertight
            and mesh.is_winding_consistent
            and mesh.body_count == 1
        ), fn
        inventory[fn] = {
            "qty": part.qty,
            "color": part.color,
            "size_mm": np.round(mesh.extents, 3).tolist(),
            "solid_mm3": round(mesh.volume, 3),
            "faces": len(mesh.faces),
        }
        print(fn, inventory[fn]["size_mm"])
    (OUT / "parts.json").write_text(json.dumps(inventory, indent=2) + "\n")


def display_parts(items, t):
    """One physical part with a single filament change after 13 layers."""
    for p in items:
        if p.label.startswith("03_"):
            split = md.Manifold.cube((60, 70, 70)).translate(
                (-30, -ENTRY - 2.60 - travel(t), -35)
            )
            yield a.Item("03_lip", p.geom ^ split, m.BLUE, p.motion)
            yield a.Item("03_barrel", p.geom - split, m.BLACK, p.motion)
        else:
            yield p


def export(t, name):
    items, paths = build(t)
    scene = tm.Scene()

    def add(label, obj, color):
        assert np.isfinite(obj.vertices).all()
        obj.apply_scale(0.001)
        obj.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=label,
                baseColorFactor=[*bytes.fromhex(color[1:]), 255],
                metallicFactor=0.63 if color == STEEL else 0.065,
                roughnessFactor=0.4,
            )
        )
        scene.add_geometry(obj, geom_name=f"{label}_{len(scene.geometry):02d}")

    for p in display_parts(items, t):
        add(p.label, mesh_of(p.geom), p.color)
    for path in paths.values():
        add("17_cable", a.tubing(path), STEEL)
    scene.export(OUT / name)
    print(name, len(scene.geometry), np.round(scene.extents * 1000, 3))


if __name__ == "__main__":
    stls()
    export(0, "open.glb")
    export(1, "closed.glb")
