"""Study 06. Positive Y points to the head. Stations run toward the thumb, in mm."""

import json
from functools import lru_cache

import manifold3d as md
import numpy as np
import trimesh as tm

from design.components.hardware import wire
from design.core.geometry import mesh, mesh_of
from design.core.validation import sweep_wire

from .. import assembly as a
from .. import model as m
from ..direct import grip
from ..direct.cam import ease, mirrored, slide, stages
from ..rings import head
from . import cover, trim
from .trim import mark, trigger_blank

OUT = a.OUT / "sculpt"
ENTRY = 25.8
TOP = 36.0
BAR = 69.0
BASE = 81.0
GUARD = BAR - TOP
GUIDE_X = 6.08
GUIDE_Z = 10.35
HOLD = 18.90
TILT_X = 0.28
TILT_Z = 0.86
LANE = 3.52
PASSAGE = 1.8
SPLICE_Z = 5.42
SPLICE = BASE + 0.2
UPPER = 9.0
ANCHOR = 31.4
DOWEL_BORE = 2.94
CABLE = 180.0
STEEL = m.STEEL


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
    """A swept passage tangent to the incoming wire and the straight run below."""
    u = np.linspace(0.0, 1.0, 48)
    span = TOP - ENTRY
    incoming = span * u * (1 - u) ** 2
    s = u * u * (3 - 2 * u)
    return np.c_[
        GUIDE_X + (LANE - GUIDE_X) * s - TILT_X * incoming,
        -ENTRY - span * u,
        GUIDE_Z + (LANE - GUIDE_Z) * s - TILT_Z * incoming,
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
    """Low lateral ears carry the four entries. The narrower boss houses the pin."""
    u = np.linspace(0.0, 1.0, 49)
    d = ENTRY + (TOP - ENTRY) * u
    wing = []
    body = []
    for q in u:
        # End the ears in a concave radius instead of a broad conical wall.
        cut = ease(np.clip((q - 0.205) / 0.405, 0.0, 1.0))
        bow = ease(q)
        wing.append(m.rr(16.65 - 3.4 * cut, 25.8 - 10.60 * cut, 2.65 + 3.0 * cut))
        body.append(m.rr(16.6 + 1.4 * bow, 15.2 + 2.8 * bow, 4.92 + 4.02 * bow))
    return stages(d, wing) + stages(d, body)


@lru_cache(None)
def guide():
    g = guide_blank() + m.rail(m.circle(18.0) - m.circle(16.1), TOP - 0.18, TOP + 1.35)
    g -= m.rail(slide(0.20), ENTRY - 1, TOP + 1)
    for dia, end in [(DOWEL_BORE, 6.15), (5.22, -5.91)]:
        g -= m.post(dia, end + 15, -15).rotate((0, 90, 0)).translate((0, -ANCHOR, 0))
    curve = fan_curve()
    path = np.vstack(
        [curve[0] + [TILT_X, 1.0, TILT_Z], curve, curve[-1] - [0.0, 1, 0.0]]
    )
    # Start the parallel transport on a normal perpendicular to the tilted
    # lead. Rotate the entire sweep so its initial tangent lies in XY.
    angle = np.arctan(TILT_Z)
    rot = np.array(
        [
            [1, 0, 0],
            [0, np.cos(angle), -np.sin(angle)],
            [0, np.sin(angle), np.cos(angle)],
        ]
    )
    tool = sweep_wire(path @ rot, PASSAGE).rotate((np.degrees(angle), 0, 0))
    tool += (
        md.Manifold.cylinder(1.65, 1.53, 0.93, 52)
        .rotate((90, 0, 0))
        .translate((GUIDE_X, -ENTRY + 0.08, GUIDE_Z))
    )
    tool += (
        md.Manifold.cylinder(1.10, 1.05, 0.90, 52)
        .rotate((-90, 0, 0))
        .translate((LANE, -TOP - 0.04, LANE))
    )
    return g - mirrored(tool) - mark(1.95)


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
        "02_thumb": m.Part(trim.thumb(), 1, "black", (0, -90, 0)),
        "03_fairlead": m.Part(guide(), 1, "blue", (-90, 0, 0)),
        "04_dowel": m.Part(grip.dowel(), 2, "black", (0, 90, 0)),
        "05_trigger": m.Part(trigger(), 1, "black", (90, 0, 0)),
        **head.designs(),
        **trim.caps(),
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


def head_parts(t, play=0.0):
    parts = head.build(t, play)
    D = designs()
    for i, p in enumerate(parts):
        if p.label.startswith(("11_", "12_")):
            shell = D[p.label].solid
            if p.side < 0:
                shell = shell.rotate((0, 180, 0))
            parts[i] = a.Item(
                p.label,
                shell.translate((0, 0, p.side * head.CAP)),
                m.BLACK,
                "fixed",
                p.side,
            )
    return parts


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
    """Optional white paint on three stationary recessed marks."""
    yield from items
    yield a.Item("18_badge", mark(0.095), m.WHITE)
    yield a.Item("18_size", trim.size_paint(), m.WHITE)
    yield a.Item("18_model", trim.reverse(0.095), m.WHITE)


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
