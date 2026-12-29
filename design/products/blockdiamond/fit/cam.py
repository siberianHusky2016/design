"""Study 10. Full-length slim stem for a souvenir with the existing B4 head.

All input distances are in mm, with +Y toward the head and +Z toward the
screw heads. A station is distance below the midpoint of the two axles.
"""

import json
from functools import lru_cache

import manifold3d as md
import numpy as np
import trimesh as tm
from shapely import affinity

from design.components.hardware import wire
from design.core.geometry import mesh, mesh_of, prism
from design.core.validation import sweep_wire

from .. import assembly as a
from .. import model as m
from ..bars import cam as bars
from ..direct.cam import ease, mirrored, stages
from ..rings import head
from ..sculpt import trim
from . import cover

OUT = a.OUT / "fit"
ENTRY = 25.8
TOP = 33.2
BAR = 65.4
BASE = 76.0
GUARD = BAR - TOP
ANCHOR = 29.40
STOP = 100.6
CROSS = 109.60
DOWEL_BORE = 2.60
GUIDE_X = 4.12
GUIDE_Z = 8.10
HOLD = 16.50
TILT_X = 0.41
TILT_Z = 0.98
LANE_X = 2.55
LANE_Z = 4.04
EXIT_X = 3.52
PASSAGE = 1.66
SPLICE_Z = 5.42
SPLICE = BASE + 0.20
UPPER = 10.9
CABLE = 180.0
STEEL = m.STEEL
BADGE = 29.4
FLOOR = 5.10


def slide(gap=0):
    return m.rr(3.8 + 2 * gap, 5.40 + 2 * gap, 1.50 + gap)


@lru_cache(None)
def bridge():
    crown = m.main_holes(m.xy(m.bar([(-m.HALF, 0), (m.HALF, 0)], 4.80), 9.60, -4.80))
    u = np.linspace(0.0, 1.0, 35)
    s = ease(u)
    neck = stages(
        1 + 17 * u, [m.rr(11.8 - 8 * f, 9.6 - 4.2 * f, 3.65 - 2.15 * f) for f in s]
    )
    g = m.main_holes(crown + neck + m.rail(slide(), 17.90, STOP + 16.5))
    for y in [ANCHOR, CROSS]:
        g -= m.post(DOWEL_BORE, 20.0, -10.0).rotate((0, 90, 0)).translate((0, -y, 0))
    return g


@lru_cache(None)
def dowel():
    return (
        (m.post(4.20, 1.0) + m.post(2.20, 8.60))
        .rotate((0, -90, 0))
        .translate((4.30, -CROSS, 0))
    )


def upper_pin():
    return dowel().rotate((0, 180, 0)).translate((0, CROSS - ANCHOR, 0))


def badge():
    return affinity.scale(trim.badge(), xfact=0.78, yfact=0.78, origin=(0, 0))


def mark(depth):
    return prism(badge(), depth, FLOOR).rotate((0, 90, 0)).translate((0, -BADGE, 0))


def pin_paint():
    badge2 = affinity.scale(trim.badge(), xfact=0.54, yfact=0.54, origin=(0, 0))
    return prism(badge2, 0.065, 4.30).rotate((0, -90, 0)).translate((0, -ANCHOR, 0))


def fan_curve():
    u = np.linspace(0.0, 1.0, 48)
    s = u * u * (3 - 2 * u)
    incoming = (TOP - ENTRY) * u * (1 - u) ** 2
    return np.c_[
        GUIDE_X + (LANE_X - GUIDE_X) * s - TILT_X * incoming,
        -ENTRY - (TOP - ENTRY) * u,
        GUIDE_Z + (LANE_Z - GUIDE_Z) * s - TILT_Z * incoming,
    ]


def port_curve(sign):
    u = np.linspace(0, 1, 24)
    return np.c_[
        LANE_X + (EXIT_X - LANE_X) * ease(u),
        -BAR - (BASE - 1.15 - BAR) * u,
        LANE_Z + (SPLICE_Z + sign * wire.STRANDS / 2 - LANE_Z) * ease(u),
    ]


def guide_blank():
    u = np.linspace(0, 1, 39)
    edge = ease(np.clip((u - 0.29) / 0.50, 0, 1))
    wing = stages(
        ENTRY + (TOP - ENTRY) * u,
        [m.rr(12.04 - 1.3 * f, 21.00 - 6.60 * f, 1.95 + 0.78 * f) for f in edge],
    )
    body = m.rail(cover.outline(1.10), ENTRY, TOP)
    return body + wing


@lru_cache(None)
def guide_core():
    """The cable guide, spiral seat and slide before the cross hole."""
    g = guide_blank() + m.rail(
        cover.outline(1.10) - cover.outline(0.25), TOP - 0.08, TOP + 1.2
    )
    g -= m.rail(slide(0.2), ENTRY - 1.0, TOP + 1)
    return g


@lru_cache(None)
def guide():
    g = guide_core()
    for dia, end in [(DOWEL_BORE, 4.55), (4.66, -3.30)]:
        g -= m.post(dia, end + 10, -10).rotate((0, 90, 0)).translate((0, -ANCHOR, 0))
    return g - guide_channels() - mark(1.95)


@lru_cache(None)
def guide_channels():
    """All four original wire routes, flared inlets and exits."""
    c = fan_curve()
    angle = np.arctan(TILT_Z)
    path = np.vstack((c[0] + [TILT_X, 1, TILT_Z], c, c[-1] - [0, 1, 0]))
    rot = np.array(
        [
            [1, 0, 0],
            [0, np.cos(angle), -np.sin(angle)],
            [0, np.sin(angle), np.cos(angle)],
        ]
    )
    tool = sweep_wire(path @ rot, PASSAGE).rotate((np.degrees(angle), 0, 0))
    tool += (
        md.Manifold.cylinder(1.42, 1.32, 0.84, 52)
        .rotate((90, 0, 0))
        .translate((GUIDE_X, -ENTRY + 0.08, GUIDE_Z))
    )
    tool += (
        md.Manifold.cylinder(1.1, 0.98, 0.82, 52)
        .rotate((-90, 0, 0))
        .translate((LANE_X, -TOP - 0.04, LANE_Z))
    )
    return mirrored(tool)


@lru_cache(None)
def trigger():
    from . import grip

    g = grip.trigger_blank() - m.rail(slide(0.30), BAR - 3, BASE + 2)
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
                .translate((LANE_X, -BAR + 0.06, LANE_Z))
            )
            tool += m.rail(
                m.bar(
                    [
                        (EXIT_X, SPLICE_Z + sign * wire.STRANDS / 2),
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
    from . import grip

    return {
        **bars.designs(),
        "01_bridge": m.Part(bridge(), 1, "white", (-90, 0, 0)),
        "02_thumb": m.Part(grip.thumb(), 1, "black", (0, -90, 0)),
        "03_fairlead": m.Part(guide(), 1, "blue", (-90, 0, 0)),
        "04_dowel": m.Part(dowel(), 2, "black", (0, 90, 0)),
        "05_trigger": m.Part(trigger(), 1, "black", (90, 0, 0)),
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
    # The upper crimp remains centered between the lobe faces. The lead
    # starts to converge in Z only after it clears the crimp and lobe.
    udir = inlet[0] - eye
    udir[2] = 0
    udir /= np.linalg.norm(udir)
    across = np.array([-sign * udir[1], sign * udir[0], 0])
    normal = np.array([0, 0, -sign * side])
    u = eye + UPPER * udir
    dx, dy = m.polar(1, m.START - m.SWEEP * t)
    axis = np.array([sign * dx, dy, 0])
    crown = face - normal * m.CROWN_DEPTH
    ut = u + wire.STRANDS * across
    r = wire.TUBE[2] / 2
    bearing = u + r * udir
    end = inlet[0]
    # Smooth depth transition outside the guide. Its tangent matches the
    # flare, so the thinner plate needs no sharp turn at the entry.
    drop = max(HOLD, -bearing[1] + 0.03)
    knee = bearing + udir * ((drop + bearing[1]) / -udir[1])
    q = np.linspace(0.0, 1.0, 20)
    feed = knee + q[:, None] * (end - knee)
    feed[:, 2] = side * (
        head.PLANE
        + (GUIDE_Z - head.PLANE) * q * q * (3 - 2 * q)
        + TILT_Z * (ENTRY - drop) * q * q * (1 - q)
    )
    path = np.array(
        [
            ut + (r + wire.TAIL) * udir,
            ut - r * udir,
            *wire.upper_leg(face + wire.ARCH * axis, normal, ut - r * udir)[::-1],
            *wire.arc(crown, axis, -normal),
            *wire.upper_leg(face - wire.ARCH * axis, normal, u - r * udir),
            u - r * udir,
            u + r * udir,
            *feed,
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
        EXIT_X - radius * (1 - np.cos(theta)),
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


head_parts = bars.head_parts


def build(t, play=0.0):
    parts = head_parts(t, play)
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
    parts.append(a.Item("04_guide_pin", upper_pin(), m.BLACK))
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
    from . import grip

    yield from items
    yield a.Item("18_badge", mark(0.095), m.WHITE)
    yield a.Item("18_size", grip.size_paint(), m.WHITE)
    yield a.Item("18_model", grip.rear_paint(), m.WHITE)
    yield a.Item("18_pin_paint", pin_paint(), m.WHITE)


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
