"""Study 05. Positive Y points to the head. Stations run toward the thumb, in mm."""

import json
from functools import lru_cache

import manifold3d as md
import numpy as np
import trimesh as tm
from shapely.affinity import skew
from shapely.geometry import Polygon

from design.components.hardware import wire
from design.core.geometry import mesh, mesh_of, prism
from design.core.validation import sweep_wire

from .. import assembly as a
from .. import model as m
from ..direct import grip
from ..direct.cam import ease, mirrored, slide, stages
from ..rings import head
from . import cover

OUT = a.OUT / "extend"
ENTRY = 25.8
TOP = 41.4
BAR = 69.0
BASE = 81.0
GUARD = BAR - TOP
GUIDE_X = 8.6
LANE = 3.52
PASSAGE = 1.8
SPLICE_Z = 5.42
SPLICE = BASE + 0.2
UPPER = 9.0
ANCHOR = 31.4
DOWEL_BORE = 2.94
CABLE = 180.0
STEEL = m.STEEL
PAINT_DEPTH = 8.10
LIP = 2.60


@lru_cache(None)
def bridge():
    # No projecting ledge. The same short pin locks the guide and thumb to the spine.
    from ..direct.cam import bridge as bare

    return bare() - m.post(DOWEL_BORE, 20, -10).rotate((0, 90, 0)).translate(
        (0, -ANCHOR, 0)
    )


def upper_pin():
    return grip.dowel().rotate((0, 180, 0)).translate((0, grip.CROSS - ANCHOR, 0))


def fan_curve():
    """Match the inward tilt of the exposed wire and leave parallel to the rail."""
    u = np.linspace(0.0, 1.0, 48)
    span = TOP - ENTRY
    inward = 0.235 * span * u * (1 - u) ** 2
    return np.c_[
        GUIDE_X + (LANE - GUIDE_X) * ease(u) - inward,
        -ENTRY - span * u,
        head.PLANE + (LANE - head.PLANE) * ease(u),
    ]


def port_curve(sign):
    """Each cable enters the moving grip on its own side of the rail."""
    u = np.linspace(0, 1, 24)
    return np.c_[
        np.full(len(u), LANE),
        -BAR - (BASE - 1.15 - BAR) * u,
        LANE + (SPLICE_Z + sign * wire.STRANDS / 2 - LANE) * ease(u),
    ]


def guide_blank():
    u = np.linspace(0, 1, 57)
    sections = []
    for i in u:
        v = ease(i)
        relief = 0.24 * ease(np.clip(((TOP - ENTRY) * i - LIP) / 0.8, 0, 1)) * (1 - v)
        sections.append(
            m.rr(
                22.8 - 3.4 * v - 2 * relief,
                31.8 - 12.4 * v - 2 * relief,
                3.6 + 6.05 * v - relief,
            )
        )
    return stages(ENTRY + (TOP - ENTRY) * u, sections)


@lru_cache(None)
def guide():
    """Pin enters the back. Its head seats inside the nose, clear of all four passages."""
    g = guide_blank() + m.rail(m.circle(19.4) - m.circle(17.3), TOP - 0.12, TOP + 1.35)
    g -= m.rail(slide(0.20), ENTRY - 1, TOP + 1)
    for dia, end in [(DOWEL_BORE, 6.15), (5.22, -5.91)]:
        g -= m.post(dia, end + 15, -15).rotate((0, 90, 0)).translate((0, -ANCHOR, 0))
    c = fan_curve()
    # sweep_wire initializes its local normal along Z.
    tool = sweep_wire(
        np.vstack((c[0] + [0.235, 1.0, 0], c, c[-1] - [0, 1, 0])), PASSAGE
    )
    # Trumpet the entry and relieve the exit to keep wire off the sharp layer edge.
    tool += (
        md.Manifold.cylinder(1.95, 1.54, 0.90, 52)
        .rotate((90, 0, 0))
        .translate((GUIDE_X, -ENTRY + 0.08, head.PLANE))
    )
    tool += (
        md.Manifold.cylinder(1.1, 1.08, 0.9, 52)
        .rotate((-90, 0, 0))
        .translate((LANE, -TOP - 0.05, LANE))
    )
    return g - mirrored(tool)


def badge():
    """Original BlockDiamond monogram. A split block and two forward-leaning letters."""
    block = Polygon([(-6.35, 0), (-4.22, 2.6), (-4.22, -2.6)]) | Polygon(
        [(-3.62, 2.25), (-2.36, 0), (-3.62, -2.25)]
    )
    b = Polygon(
        [
            (-1.6, -2.36),
            (-1.6, 2.36),
            (1.03, 2.36),
            (1.85, 1.62),
            (1.85, 0.55),
            (1.31, 0.06),
            (1.96, -0.49),
            (1.96, -1.60),
            (1.14, -2.36),
        ],
        [
            [
                (-0.63, 0.45),
                (0.61, 0.45),
                (0.9, 0.72),
                (0.9, 1.18),
                (0.61, 1.45),
                (-0.63, 1.45),
            ],
            [
                (-0.63, -1.45),
                (0.71, -1.45),
                (0.99, -1.18),
                (0.99, -0.72),
                (0.71, -0.45),
                (-0.63, -0.45),
            ],
        ],
    )
    d = Polygon(
        [
            (2.75, -2.36),
            (2.75, 2.36),
            (5.02, 2.36),
            (6.31, 1.12),
            (6.31, -1.12),
            (5.02, -2.36),
        ],
        [
            [
                (3.73, -1.43),
                (4.63, -1.43),
                (5.34, -0.75),
                (5.34, 0.75),
                (4.63, 1.43),
                (3.73, 1.43),
            ]
        ],
    )
    return skew(block | b | d, xs=6, origin=(0, 0))


def mark(depth):
    return (
        prism(badge(), depth, PAINT_DEPTH).rotate((0, 90, 0)).translate((0, -75.0, 0))
    )


@lru_cache(None)
def trigger_blank():
    # Keep the smooth, double-curved wings. The badge is cut into the front.
    return (grip._seat() + grip._wing()) - mark(2.2)


@lru_cache(None)
def trigger():
    g = trigger_blank() - m.rail(slide(0.30), BAR - 3, BASE + 2)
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
                .translate((LANE, -BAR + 0.06, LANE))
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
        "04_dowel": m.Part(grip.dowel(), 2, "white", (0, 90, 0)),
        "05_trigger": m.Part(trigger(), 1, "black", (90, 0, 0)),
        **head.designs(),
    }


def upper(t, side, sign, play=0.0):
    """Upper loop and the free length to the stationary fairlead."""
    x, y = m.cable_eye(t)
    facez = head.LAYERS[sign][0] + (head.THICK if sign < 0 else 0) + play
    eye = np.array([sign * x, y, side * head.PLANE])
    face = eye.copy()
    face[2] = side * facez
    flip = np.array([sign, 1, side])
    inlet = fan_curve() * flip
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
    path = np.array(
        [
            ut + (r + wire.TAIL) * udir,
            ut - r * udir,
            *wire.upper_leg(face + wire.ARCH * axis, normal, ut - r * udir)[::-1],
            *wire.arc(crown, axis, -normal),
            *wire.upper_leg(face - wire.ARCH * axis, normal, u - r * udir),
            u - r * udir,
            u + r * udir,
            inlet[0],
        ]
    )
    return path, (u + wire.STRANDS / 2 * across, udir)


@lru_cache(2048)
def reach(t):
    path, _ = upper(t, 1, 1)
    return float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())


def travel(t):
    # Every mm of cable the lobe feeds through the fixed guide is taken up
    # in the straight segment inside the lengthening spiral.
    return reach(0.0) - reach(t)


def lead(t, side, sign, play=0.0):
    start, frame = upper(t, side, sign, play)
    flip = np.array([sign, 1, side])
    delta = np.array([0.0, -travel(t), 0.0])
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
            *start,
            *(fan_curve()[1:] * flip),
            *(lower * flip + delta),
            *(turn * flip + delta),
            np.array([-(r + wire.TAIL), -SPLICE, lower[-1, 2]]) * flip + delta,
        ]
    )
    return path, frame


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
        moving = name.startswith("05")
        parts.append(
            a.Item(
                name,
                p.solid.translate(shift) if moving else p.solid,
                m.COLORS[p.color],
                "trigger" if moving else "fixed",
            )
        )
    parts.append(a.Item("04_guide_pin", upper_pin(), m.WHITE))
    helix = (
        cover.sleeve(GUARD + travel(t))
        .rotate((-90, 0, 0))
        .translate((0, -BAR - travel(t), 0))
    )
    parts.append(a.Item("13_sleeve", helix, m.BLACK, "helix"))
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
            split = md.Manifold.cube((60, 70, 70)).translate((-30, -ENTRY - LIP, -35))
            yield a.Item("03_lip", p.geom ^ split, m.BLUE, p.motion)
            yield a.Item("03_barrel", p.geom - split, m.BLACK, p.motion)
        else:
            yield p
            if p.label == "05_trigger":
                # Optional paint in the recessed badge, no extra printed component.
                yield a.Item(
                    "18_badge",
                    mark(0.12).translate((0, -travel(t), 0)),
                    m.WHITE,
                    "trigger",
                )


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
        add(p.label, mesh(p.geom), p.color)
    for path in paths.values():
        add("17_cable", a.tubing(path), STEEL)
    scene.export(OUT / name)
    print(name, len(scene.geometry), np.round(scene.extents * 1000, 3))


if __name__ == "__main__":
    stls()
    export(0, "open.glb")
    export(1, "closed.glb")
