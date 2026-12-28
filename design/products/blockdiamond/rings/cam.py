"""Study 03. Dimensions in mm. Z runs along the two axles, Y points to the head."""

import json
from functools import lru_cache
from math import hypot, sqrt

import numpy as np
import trimesh as tm
from shapely.geometry import Polygon, box

from design.components.hardware import wire
from design.core.geometry import mesh_of

from .. import assembly as a
from .. import model as m
from .. import spring
from . import head

OUT = a.OUT / "rings"
ROT = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
ENTRY = 27.0
ATTACH = 9.6
SEAT = 34.0
COVER = 27.60
BAR = SEAT + COVER
BASE = BAR + 13.0
SLIDE = 0.30
LANE = 4.05
LANE_D = 1.40
RIM = 17.30
ARM = 9.0
LOWER = 8.0


def travel(t):
    x, y = m.cable_eye(t)
    x0, y0 = m.cable_eye(0)
    return sqrt(hypot(x0 - ATTACH, y0 + ENTRY) ** 2 - (x - ATTACH) ** 2) - y - ENTRY


# Keep the underside splice clear of the thumb boot.
STOP = BASE + travel(1) + 5.6
DOWEL = STOP + 10.5


def rail_profile(gap=0):
    return m.rr(5 + 2 * gap, 6.2 + 2 * gap, 1.25 + gap)


def bridge():
    bar = m.bar([(-m.HALF, 0), (m.HALF, 0)], 4.80)
    root = bar | m.fillet(box(-5.45, -14.1, 5.45, 0), 1.55)
    body = m.main_holes(m.xy(root, 9.60, -4.8))
    body += m.rail(rail_profile(), 12.0, STOP + 20.0)
    return body - cross_hole()


def cross_hole():
    return m.post(2.80, 26, -13).rotate((0, 90, 0)).translate((0, -DOWEL, 0))


def pin():
    # Flat underside of head on the bed. Through dowel retains the deep keyed socket.
    return m.post(4.7, 1.15) + m.post(2.48, 12.75)


def thumb():
    # Preserve B4's loop and size stamp. Replace the old axial bolt with a transverse key pin.
    shift = STOP - m.grip_limit()
    lower = m.thumb().translate([0, shift * -1, 0]) ^ m.M.cube([60, 120, 70]).translate(
        (-30, -STOP - 120, -35)
    )
    pocket = m.rail(rail_profile(0.21), STOP - 1, STOP + 20.55)
    return lower - pocket - cross_hole()


def bight_passages(g, hi, lo):
    g -= m.rail(rail_profile(SLIDE), hi - 2, lo + 2)
    for sign in m.SIDES:
        g -= m.rail(m.circle(LANE_D, LANE * sign), hi - 2, lo + 2)
    return g


def loop_seats(g, upper):
    # At the collector the upper loop seats on the floor of a shallow U groove.
    # At the other end a longer pocket lets the tube, not the tail, carry the pull.
    line, _ = loop()
    if upper:
        path = line[28:82, ::2]
        g -= m.rail(m.bar(path, 0.68), ENTRY - 0.5, ENTRY + 1.0)
    else:
        g -= m.rail(m.rr(3.65, 2.96, 0.35), BASE - 0.6, BASE + 0.5).translate(
            [0, 0, 5.35]
        )
    for sx in m.SIDES:
        # Open exit radii so the wire can turn toward the screw side by hand.
        slot = m.bar([(sx * LANE, 0), (sx * LANE, 1.72)], 0.68)
        if upper:
            g -= m.rail(slot, ENTRY - 0.3, ENTRY + 2.46)
        else:
            g -= m.rail(slot, BASE - 1.3, BASE + 0.3)
    return g


def collar():
    # The four short head leads loop through separate pairs. All crimps stay outside the coil.
    shape = m.circle(20.1)
    for sx in m.SIDES:
        for sz in m.SIDES:
            x = sx * ATTACH
            z = sz * head.PLANE
            shape |= m.bar(
                [
                    (x * 0.20, z * 0.38),
                    (x, z - wire.PAIR * sz),
                    (x, z + wire.PAIR * sz),
                ],
                2.72,
            )
    shape = shape.buffer(1.4).buffer(-1.4)
    s = m.rail(shape, ENTRY, SEAT)
    for sx in m.SIDES:
        for sz in m.SIDES:
            frame = wire.axes_matrix(
                [0, 0, -sz],
                [sx, 0, 0],
                [0, -1, 0],
                [sx * ATTACH, -ENTRY, sz * head.PLANE],
            )
            s -= wire.ports(wire.WING_TURN).transform(frame[:3])
    s += m.rail(m.circle(20.1) - m.circle(RIM), SEAT - 0.1, SEAT + 1.50)
    return loop_seats(bight_passages(s, ENTRY, SEAT), True)


def grip():
    # Retain the inward curl of both finger faces and recess the TOY marking.
    half = [
        (0, 4.1),
        (8, 4.1),
        (15, 3.9),
        (20, 3.45),
        (24, 2.5),
        (28, 2.6),
        (32, 4.1),
        (34, 4.8),
        (35, 3),
        (34, -1.9),
        (31, -3),
        (27, -3.6),
        (23, -3.3),
        (18, -2.75),
        (10, -3.1),
        (7.6, -4.7),
        (0, -5.2),
    ]
    shape = m.fillet(Polygon(half + [(-x, y) for x, y in half[-2:0:-1]]), 0.84)
    g = m.xy(shape, 12.0, -6).rotate((0, 90, 0)).translate((0, -BAR - 6.5, 0))
    g += m.rail(m.rr(17.2, 21.0, 4.2), BAR + 1.9, BASE)
    g += m.rail(m.circle(20.1), BAR, BAR + 3)
    g += m.rail(m.circle(20.1) - m.circle(RIM), BAR - 1.5, BAR + 0.15)
    mark = m.unary_union(
        [
            m.bar([(-4.72, 1.8), (-2.22, 1.8)], 0.425),
            m.bar([(-3.47, 1.8), (-3.47, -1.95)], 0.425),
            m.rr(3.0, 4.58, 1.24) - m.rr(1.34, 2.92, 0.48),
            m.bar([(2.2, 1.85), (3.42, 0), (4.67, 1.85)], 0.43),
            m.bar([(3.42, 0), (3.42, -1.93)], 0.43),
        ]
    )
    g -= m.xy(mark, 1.3, 8.0).rotate((0, 90, 0)).translate((0, -BAR - 7, 0))
    return loop_seats(bight_passages(g, BAR, BASE), False)


@lru_cache(None)
def designs():
    return {
        "01_bridge": m.Part(bridge(), 1, "white", (-90, 0, 0)),
        "02_thumb": m.Part(thumb(), 1, "black", (0, -90, 0)),
        "03_collar": m.Part(collar(), 1, "blue", (-90, 0, 0)),
        "04_dowel": m.Part(pin(), 1, "white"),
        "05_trigger": m.Part(grip(), 1, "black", (90, 0, 0)),
        **head.designs(),
    }


def head_lead(t, side, sign, play=0.0):
    """Double-crimped lobe pull. Both lobe port faces look into the same gap."""
    x, y = m.cable_eye(t)
    facez = head.LAYERS[sign][0] + (head.THICK if sign < 0 else 0) + play
    eye = np.array([sign * x, y, side * head.PLANE])
    face = eye.copy()
    face[2] = side * facez
    down = np.array([sign * ATTACH, -ENTRY - travel(t), side * head.PLANE]) - eye
    wing = eye + down
    down /= np.linalg.norm(down)
    across = np.array([-sign * down[1], sign * down[0], 0])
    lateral = np.array([0.0, 0.0, side])
    normal = -sign * lateral
    u = eye + ARM * down
    d = wing - LOWER * down
    dx, dy = m.polar(1, m.START - m.SWEEP * t)
    axis = np.array([sign * dx, dy, 0])
    crown = face - normal * m.CROWN_DEPTH
    ut = u + wire.STRANDS * across
    dt = d + wire.STRANDS * lateral
    r = wire.TUBE[2] / 2
    b = r + wire.TAIL
    path = np.array(
        [
            ut + b * down,
            ut - r * down,
            *wire.upper_leg(face + wire.ARCH * axis, normal, ut - r * down)[::-1],
            *wire.arc(crown, axis, -normal),
            *wire.upper_leg(face - wire.ARCH * axis, normal, u - r * down),
            u - r * down,
            u + r * down,
            d - r * down,
            d + r * down,
            wing - wire.ARCH * lateral,
            *wire.arc(wing + [0, -wire.WING_TURN, 0], -lateral, np.array([0, -1, 0])),
            wing + wire.ARCH * lateral,
            dt + r * down,
            dt - b * down,
        ]
    )
    return path, [
        (p + wire.STRANDS / 2 * offset, down)
        for p, offset in [(u, across), (d, lateral)]
    ]


def loop():
    # One continuous loop with two straight parallel passes inside the helix.
    # Both free ends lap in one fresh #2 tube underneath the finger bar.
    r = 1.60
    z = 5.35
    top = -ENTRY - 2.683
    bot = -BASE + 1.40

    def turn(sign, y, s, offset):
        return (
            [
                np.array(
                    [sign * LANE, y + s * (0.40 + r * np.sin(t)), r * (1 - np.cos(t))]
                )
                for t in np.linspace(0, np.pi / 2, 13)
            ]
            + [np.array([sign * LANE, y + s * (0.40 + r), z - r + offset])]
            + [
                np.array(
                    [
                        sign * (LANE - r + r * np.cos(t)),
                        y + s * (0.40 + r),
                        z + offset - r + r * np.sin(t),
                    ]
                )
                for t in np.linspace(0.06, np.pi / 2, 13)
            ]
        )

    apart = wire.STRANDS / 2
    left = turn(-1, bot, -1, -apart)
    right = turn(1, bot, -1, apart)
    highleft = turn(-1, top, 1, 0)
    highright = turn(1, top, 1, 0)
    points = np.array(
        [
            [2, bot - 0.4 - r, z - apart],
            *left[::-1],
            *highleft,
            *highright[::-1],
            *right,
            [-2, bot - 0.4 - r, z + apart],
        ]
    )
    pos = np.array([0.0, bot - 0.4 - r, z])
    ferrule = m.post(2.40, 2.60, -1.30).rotate((0, 90, 0)).translate(pos)
    return points, ferrule


def build(t, play=0.0):
    parts = head.build(t, play)
    paths = {}
    shift = np.array([0.0, -travel(t), 0])
    for n, d in list(designs().items())[:5]:
        solid = d.solid
        if n.startswith("04"):
            solid = solid.rotate((0, -90, 0)).translate((6.95, -DOWEL, 0))
        moving = n.startswith(("03", "05"))
        if moving:
            solid = solid.translate(shift)
        parts.append(
            a.Item(n, solid, m.COLORS[d.color], "trigger" if moving else "fixed")
        )
    cover = spring.sleeve(COVER).rotate((-90, 0, 0)).translate((0, -BAR, 0))
    parts.append(a.Item("13_sleeve", cover.translate(shift), m.BLACK, "trigger"))
    main, closure = loop()
    paths[0, 0] = main + shift
    parts.append(a.Item("16_splice", closure.translate(shift), m.STEEL, "trigger"))
    for side in m.SIDES:
        for sign in m.SIDES:
            move = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            path, tubes = head_lead(t, side, sign, move)
            paths[side, sign] = path
            for j, (p, v) in enumerate(tubes):
                parts.append(
                    a.Item(
                        "16_" + ("upper" if j == 0 else "lower"),
                        a.crimp(p, v),
                        m.STEEL,
                        "tube",
                        side,
                        sign,
                    )
                )
    return parts, paths


def export(t, name):
    items, paths = build(t)
    scene = tm.Scene()

    def add(label, obj, hexcolor):
        obj.apply_scale(0.001)
        obj.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=label,
                baseColorFactor=[*bytes.fromhex(hexcolor[1:]), 255],
                roughnessFactor=0.39,
                metallicFactor=0.63 if hexcolor == m.STEEL else 0.06,
            )
        )
        scene.add_geometry(obj, geom_name=f"{label}_{len(scene.geometry):02d}")

    for p in items:
        add(p.label, mesh_of(p.geom), p.color)
    for key, path in paths.items():
        # Rotate the X-aligned splice to establish a transverse starting frame.
        if key == (0, 0):
            rot = ROT
            g = a.tubing(path @ rot)
            g.vertices = g.vertices @ rot.T
        else:
            g = a.tubing(path)
        assert np.isfinite(g.vertices).all()
        add("17_cable", g, m.STEEL)
    scene.export(OUT / name)
    print(name, len(scene.geometry), scene.extents * 1000)


def stls():
    d = OUT / "stl"
    d.mkdir(exist_ok=True, parents=True)
    inventory = {}
    for key, part in designs().items():
        obj = mesh_of(part.solid.rotate(part.bed))
        obj.apply_translation(-obj.bounds[0])
        fn = f"{key}_x{part.qty}.stl"
        obj.export(d / fn)
        test = tm.load_mesh(d / fn)
        assert (
            test.is_volume
            and test.is_watertight
            and test.is_winding_consistent
            and test.body_count == 1
        ), fn
        inventory[fn] = {
            "qty": part.qty,
            "color": part.color,
            "size_mm": np.round(test.extents, 3).tolist(),
            "solid_mm3": round(test.volume, 3),
            "faces": len(test.faces),
        }
        print(fn, inventory[fn]["size_mm"])
    (OUT / "parts.json").write_text(json.dumps(inventory, indent=2) + "\n")


if __name__ == "__main__":
    stls()
    for p in [0, 0.5, 1]:
        items, paths = build(p)
        print(p, travel(p), a.overlaps(items))
    export(0, "open.glb")
    export(1, "closed.glb")
