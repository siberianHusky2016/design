"""Three compact B4 souvenir heads on the slim Study 10 stem. Units are mm."""

import json
from dataclasses import dataclass
from functools import lru_cache
from math import asin, atan, atan2, cos, degrees, hypot, pi, sqrt

import manifold3d as md
import numpy as np
import trimesh as tm
from shapely import affinity as af
from shapely.geometry import LineString, Point, Polygon

from design.components.hardware import wire
from design.core.geometry import circle, mesh, mesh_of, post, prism, turn

from .. import assembly as a
from .. import model as m
from ..direct.cam import ease, stages
from ..fit import cam as stem
from ..fit import cover, grip
from ..rings import head as old
from . import stack

OUT = a.OUT / "compact"
H = stack.HALF
P = stack.PITCH
RING_D = 1.0
RING_ID = 11.0
NATURAL = pi * (RING_ID + RING_D)
STUD_D = 3.4
LIP_D = 4.4
STUD_H = 2.05
CROWN_DEPTH = 1.75
CABLE = stem.CABLE
STEEL = m.STEEL
SIDES = m.SIDES


@dataclass(frozen=True)
class Spec:
    label: str
    size: str
    color: str
    span: float
    sweep: float
    arm: float
    clock: float
    eye_x: float
    eye_y: float
    port: float
    upper: float
    grooves: int

    @property
    def key(self):
        return self.label.lower()


SIZES = {
    p.key: p
    for p in [
        Spec(
            "Red",
            ".1",
            "#ce3040",
            27.0,
            34.0,
            11.5,
            -60.5,
            10.38,
            -1.45,
            62.0,
            7.65,
            12,
        ),
        Spec(
            "Orange",
            ".2",
            "#ed8022",
            31.5,
            38.0,
            12.0,
            -58.8,
            11.25,
            -0.45,
            58.0,
            8.35,
            14,
        ),
        Spec("Blue", ".3", m.BLUE, 36.0, 42.0, 12.5, -57.0, 12.33, 0.93, 53.0, 9.0, 16),
    ]
}


def rotate(xy, angle):
    c, s = m.polar(1, angle)
    return np.array([c * xy[0] - s * xy[1], s * xy[0] + c * xy[1]])


def eye(spec, t):
    return rotate((spec.eye_x + H, spec.eye_y), -spec.sweep * t) - [H, 0]


def stud(spec, t):
    return m.polar(spec.arm, spec.clock - t * spec.sweep) - [H, 0]


def axis(spec, t):
    return m.polar(1, spec.port - t * spec.sweep)


@lru_cache(None)
def bridge(tip=stem.STOP + 16.5, lower_pin=True, *, upper_pin=True):
    """Print the full rail and optionally leave its lower end solid."""
    crown = m.xy(m.bar([(-H, 0), (H, 0)], 4.25), 2 * stack.BRIDGE, -stack.BRIDGE)
    u = np.linspace(0.0, 1.0, 35)
    neck = stages(
        1 + 20 * u,
        [
            m.rr(
                10.6 - 6.8 * f,
                4.7 + 0.70 * ease(np.clip((t - 0.70) / 0.3, 0.0, 1.0)),
                2.12 - 0.62 * f,
            )
            for f, t in zip(ease(u), u, strict=True)
        ],
    )
    solid = stack.main_holes(
        crown + neck + m.rail(stem.slide(), 20.90, tip)
    )
    stations = [stem.ANCHOR] if upper_pin else []
    if lower_pin:
        stations.append(stem.CROSS)
    for y in stations:
        solid -= post(stem.DOWEL_BORE, 20, -10).rotate((0, 90, 0)).translate((0, -y, 0))
    return solid


def number(spec):
    if spec.key == "blue":
        return grip.number()
    path = (
        [(-0.7, 1.44), (0.38, 2.27), (0.38, -2.28)]
        if spec.key == "red"
        else [
            (-0.88, 1.56),
            (-0.12, 2.3),
            (0.97, 2.3),
            (1.67, 1.68),
            (1.67, 0.87),
            (-0.77, -2.27),
            (1.74, -2.27),
        ]
    )
    glyph = LineString(path).buffer(0.47, quad_segs=10)
    if spec.key == "red":
        glyph |= LineString([(-0.53, -2.28), (1.30, -2.28)]).buffer(0.47, quad_segs=10)
    return af.scale(
        glyph | circle(1.20, -2.14, -2.07), xfact=-0.72, yfact=-0.72, origin=(0, 0)
    )


@lru_cache(None)
def thumb(spec):
    if spec.key == "blue":
        return grip.thumb()
    socket = m.rail(stem.slide(grip.RAIL_CLEAR), grip.STOP - 1, grip.STOP + 17)
    pin = post(2.60, 20, -10).rotate((0, 90, 0)).translate((0, -grip.CROSS, 0))
    counter = (
        post(4.66, 4, grip.PIN_HEAD - 1)
        .rotate((0, 90, 0))
        .translate((0, -grip.CROSS, 0))
    )
    relief = grip._badge(grip.panel() - grip.island(), 1, 3.30, 2.1) + grip._badge(
        grip.panel(), 1, 3.70, 2.1
    )
    relief += grip._badge(number(spec), 1, grip.SIZE_FLOOR, 1)
    relief += grip._badge(grip.back_badge(), -1, grip.REAR_FLOOR, 1.2) + grip._badge(
        grip.rear_rim(), -1, 4.1, 1
    )
    return ((grip._boot() + grip._loop()) - socket - pin - counter - relief).simplify(
        0.001
    )


def pitch_slot(spec):
    r = stack.AXLE_R + 0.28
    # Give the sliced stop 0.41 degrees at either end for rounded extrusion paths.
    edge = degrees(2 * asin(0.28 / (2 * P))) - 0.41
    return LineString(
        [m.polar(P, u) for u in np.linspace(edge, spec.sweep - edge, 146)]
    ).buffer(r + 0.00014, quad_segs=92)


@lru_cache(None)
def outline(spec):
    """Log-spiral tread, captive stop slot, separate stud and cable lands."""
    slope = 0.28
    peak = -atan(slope)

    def arc(angles, inset=0):
        rad = np.radians(angles)
        distance = (spec.span / 2 + H) / cos(peak) * np.exp(
            -slope * (rad - peak)
        ) - inset
        return np.c_[distance * np.cos(rad), distance * np.sin(rad)]

    tip = stud(spec, 0) + [H, 0]
    origin = eye(spec, 0) + [H, 0]
    # Red needs the full port spacing on the tread side to keep the
    # entrance flare from reducing the first layer to one extrusion.
    cable = LineString(
        [
            origin
            + d
            * (wire.PAIR if spec.key == "red" and d > 0 else wire.ARCH)
            * axis(spec, 0)
            for d in SIDES
        ]
    ).buffer(2.0, quad_segs=18)
    rotor = Polygon(np.vstack(([0.0, 0.0], arc(np.linspace(-21.5, 104, 280)))))
    hub = circle(10.2)
    tab = LineString([tip, 0.42 * tip + [1.05, 0.0]]).buffer(2.88, quad_segs=24)
    blank = (
        (rotor | tab | hub | cable | pitch_slot(spec).buffer(1.38))
        .buffer(1.05, quad_segs=12)
        .buffer(-1.05, quad_segs=12)
    )
    blank = m.fillet(blank, 0.76)
    # Tread lands span the open tangent. The last sector forms the pulled stop.
    for p in arc(np.linspace(-11.5, 100, spec.grooves), -0.13):
        if (
            Point(p).distance(cable) >= 0.58
            and Point(p).distance(blank.exterior) < 0.40
        ):
            blank -= circle(1.13, *p)
    slot = pitch_slot(spec)
    pivot = circle(6.46)
    base = blank - slot - pivot
    # A crown window follows the pivot land and the arc of the slot.
    window = Polygon(np.vstack(([0.0, 0.0], arc(np.linspace(19, 95, 100), 2.18))))
    window -= cable.buffer(0.3) | pivot.buffer(1.7) | slot.buffer(1.38)
    window = window.intersection(blank.buffer(-1.5)).intersection(
        Polygon([(0, 2.2), (30, 2.2), (30, 25), (-0.9, 25)])
    )
    window = window.buffer(-0.84, quad_segs=12).buffer(0.84, quad_segs=12)
    for w in getattr(window, "geoms", [window]):
        if w.area > 4.0:
            base -= w
    assert base.geom_type == "Polygon" and base.is_valid
    return af.translate(base, xoff=-H)


@lru_cache(None)
def lobe(spec):
    x, y = eye(spec, 0)
    c, s = axis(spec, 0)
    tool = wire.ports(CROWN_DEPTH).transform(
        wire.axes_matrix([c, s, 0], [-s, c, 0], [0, 0, 1], [x, y, 0])[:3]
    )
    pin = turn(
        [
            (0, -0.05),
            (1.95, -0.05),
            (1.94, 0),
            (STUD_D / 2, 0.25),
            (STUD_D / 2, 1.54),
            (LIP_D / 2, 1.90),
            (LIP_D / 2, STUD_H),
            (0, STUD_H),
        ]
    )
    return (
        prism(outline(spec), stack.THICK)
        - tool
        + pin.translate([*stud(spec, 0), stack.THICK])
    )


def path_length(spec, t):
    x, y = stud(spec, t)
    d = hypot(x - H, y)
    r = (STUD_D + RING_D) / 2
    R = (stack.GROOVE_D + RING_D) / 2
    return (
        2 * sqrt(d * d - (R - r) ** 2) + pi * (R + r) + 2 * (R - r) * asin((R - r) / d)
    )


@lru_cache(768)
def _arcs(spec, t):
    r = (STUD_D + RING_D) / 2
    R = (stack.GROOVE_D + RING_D) / 2
    tab = stud(spec, t)
    bush = np.array([H, 0.0])
    x, y = bush - tab
    phi = atan2(y, x)
    half = np.arccos((r - R) / hypot(x, y))
    points = []
    normals = []
    for o, rad, lo, hi in ((tab, r, half, 2 * pi - half), (bush, R, -half, half)):
        angles = np.linspace(phi + lo, phi + hi, 85)
        n = np.c_[np.cos(angles), np.sin(angles)]
        points.append(o + n * rad)
        normals.append(n)
    return np.vstack(points), np.vstack(normals)


def ring_path(spec, t, side, sign):
    p, _ = _arcs(spec, t)
    return np.c_[sign * p[:, 0], p[:, 1], np.full(len(p), side * stack.GROOVES[sign])][
        np.r_[np.arange(len(p)), 0]
    ]


@lru_cache(maxsize=256)
def _ring(spec, t):
    """Watertight swept tube with the specified undeformed 1 mm section.

    The 0.001 mm tessellation allowance keeps the inscribed chords off the
    studs and grooves. Path dimensions use the analytic tangents above.
    """
    path, normals = _arcs(spec, t)
    n = 12
    theta = np.arange(n) * 2 * pi / n
    r = RING_D / 2
    xyz = np.zeros((len(path), n, 3))
    xyz[:, :, :2] = (
        path[:, None, :]
        + normals[:, None, :] * (r * np.cos(theta) + 0.001)[None, :, None]
    )
    xyz[:, :, 2] = r * np.sin(theta)
    a0 = np.arange(n * len(path)).reshape((-1, n))
    b0 = np.roll(a0, -1, axis=1)
    a1, b1 = np.roll(a0, -1, axis=0), np.roll(b0, -1, axis=0)
    f = np.vstack(
        [np.stack(t, axis=-1).reshape(-1, 3) for t in [(a0, a1, b1), (a0, b1, b0)]]
    )
    ring = md.Manifold(md.Mesh(xyz.reshape(-1, 3).astype("f4"), f.astype("u4")))
    assert ring.status() == md.Error.NoError and ring.volume() > 0
    return ring


def ring(spec, t, side, sign):
    return m.reflect(_ring(spec, t), 0, sign).translate(
        (0, 0, side * stack.GROOVES[sign])
    )


@lru_cache(None)
def designs(spec, long=False):
    return {
        "01_bridge": m.Part(bridge(), 1, "white", (-90, 0, 0)),
        "02_thumb": m.Part(thumb(spec), 1, "black", (0, -90, 0)),
        "03_fairlead": m.Part(stem.guide(), 1, spec.key, (-90, 0, 0)),
        "04_dowel": m.Part(stem.dowel(), 2, "black", (0, 90, 0)),
        "05_trigger": m.Part(stem.trigger(), 1, "black", (90, 0, 0)),
        "06_right": m.Part(lobe(spec), 2, spec.key),
        "07_left": m.Part(lobe(spec).mirror([1, 0, 0]), 2, spec.key),
        **stack.designs(long),
    }


def head_parts(spec, t, play=0.0, long=False):
    items = stack.build(long)
    for side in SIDES:
        for sign, (z, _) in stack.LAYERS.items():
            shift = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            key = "06_right" if side == 1 else "07_left"
            blank = designs(spec, long)[key].solid
            if side * sign < 0:
                blank = blank.rotate((0, 180, 0))
            pivot = -sign * H
            plane = side * (z + shift + (stack.THICK if sign == -1 else 0))
            mounted = (
                blank.translate((-pivot, 0, 0))
                .rotate((0, 0, -sign * spec.sweep * t))
                .translate((pivot, 0, plane))
            )
            items.append(a.Item(key, mounted, spec.color, "fan", side, sign))
            items.append(
                a.Item(
                    "19_return",
                    ring(spec, t, side, sign),
                    old.RING_COLOR,
                    "ring",
                    side,
                    sign,
                )
            )
    return items


def upper(spec, t, side, sign, play=0.0):
    """Upper loop and the free length to the stationary fairlead."""
    x, y = eye(spec, t)
    facez = stack.LAYERS[sign][0] + (stack.THICK if sign < 0 else 0) + play
    center_eye = np.array([sign * x, y, side * stack.PLANE])
    face = center_eye.copy()
    face[2] = side * facez
    flip = np.array([sign, 1, side])
    inlet = stem.fan_curve() * flip
    # The upper crimp remains centered between the lobe faces. The lead
    # starts to converge in Z only after it clears the crimp and lobe.
    udir = inlet[0] - center_eye
    udir[2] = 0
    udir /= np.linalg.norm(udir)
    across = np.array([-sign * udir[1], sign * udir[0], 0])
    normal = np.array([0, 0, -sign * side])
    u = center_eye + spec.upper * udir
    dx, dy = axis(spec, t)
    direction = np.array([sign * dx, dy, 0])
    crown = face - normal * CROWN_DEPTH
    ut = u + wire.STRANDS * across
    r = wire.TUBE[2] / 2
    bearing = u + r * udir
    end = inlet[0]
    # Ease into the guide. Limit the slope near the flare so a short
    # lead cannot reverse in depth before it meets the first channel.
    drop = max(stem.HOLD, -bearing[1] + 0.03)
    knee = bearing + udir * ((drop + bearing[1]) / -udir[1])
    q = np.linspace(0.0, 1.0, 20)
    feed = knee + q[:, None] * (end - knee)
    feed[:, 2] = side * (
        stack.PLANE
        + (stem.GUIDE_Z - stack.PLANE) * q * q * (3 - 2 * q)
        + min(stem.TILT_Z * (stem.ENTRY - drop), 2.75 * (stack.PLANE - stem.GUIDE_Z))
        * q
        * q
        * (1 - q)
    )
    path = np.array(
        [
            ut + (r + wire.TAIL) * udir,
            ut - r * udir,
            *wire.upper_leg(face + wire.ARCH * direction, normal, ut - r * udir)[::-1],
            *wire.arc(crown, direction, -normal),
            *wire.upper_leg(face - wire.ARCH * direction, normal, u - r * udir),
            u - r * udir,
            u + r * udir,
            *feed,
        ]
    )
    return path, (u + wire.STRANDS / 2 * across, udir)


@lru_cache(2048)
def reach(spec, t):
    path, _ = upper(spec, t, 1, 1)
    return float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())


def travel(spec, t):
    # Every mm of cable the lobe feeds through the fixed guide is taken up
    # in the straight segment inside the lengthening spiral.
    return reach(spec, 0.0) - reach(spec, t)


def lead(spec, t, side, sign, play=0.0):
    start, frame = upper(spec, t, side, sign, play)
    flip = np.array([sign, 1, side])
    delta = np.array([0.0, -travel(spec, t), 0.0])
    r = wire.TUBE[2] / 2
    lower = stem.port_curve(sign)
    theta = np.linspace(0.06, np.pi / 2, 17)
    radius = stem.SPLICE + lower[-1, 1]
    turn = np.c_[
        stem.EXIT_X - radius * (1 - np.cos(theta)),
        lower[-1, 1] - radius * np.sin(theta),
        np.full(len(theta), lower[-1, 2]),
    ]
    path = np.array(
        [
            *start,
            *(stem.fan_curve()[1:] * flip),
            *(lower * flip + delta),
            *(turn * flip + delta),
            np.array([-(r + wire.TAIL), -stem.SPLICE, lower[-1, 2]]) * flip + delta,
        ]
    )
    return path, frame


def splice(spec, t, side):
    return (
        m.post(wire.ENVELOPE[0], wire.ENVELOPE[1], -wire.ENVELOPE[1] / 2)
        .rotate((0, 90, 0))
        .translate((0, -stem.SPLICE - travel(spec, t), side * stem.SPLICE_Z))
    )


def build(spec, t, play=0.0, long=False):
    parts = head_parts(spec, t, play, long)
    paths = {}
    shift = (0, -travel(spec, t), 0)
    for name, p in list(designs(spec, long).items())[:5]:
        moving = name.startswith("05")
        parts.append(
            a.Item(
                name,
                p.solid.translate(shift) if moving else p.solid,
                m.COLORS.get(p.color, spec.color),
                "trigger" if moving else "fixed",
            )
        )
    parts.append(a.Item("04_guide_pin", stem.upper_pin(), m.BLACK))
    helix = (
        cover.sleeve(stem.GUARD + travel(spec, t))
        .rotate((-90, 0, 0))
        .translate((0, -stem.BAR - travel(spec, t), 0))
    )
    parts.append(a.Item("13_sleeve", helix, m.BLACK, "helix"))
    for side in m.SIDES:
        parts.append(a.Item("16_splice", splice(spec, t, side), STEEL, "trigger", side))
        for sign in m.SIDES:
            offset = play[(sign + 1) // 2] if isinstance(play, tuple) else play
            path, up = lead(spec, t, side, sign, offset)
            paths[side, sign] = path
            parts.append(a.Item("16_upper", a.crimp(*up), STEEL, "tube", side, sign))
    return parts, paths


def stls(spec, long=False):
    root = OUT / ("alternate" if long else spec.key)
    d = root / "stl"
    d.mkdir(exist_ok=True, parents=True)
    inventory = {}
    for key, part in designs(spec, long).items():
        if long and key[:2] not in ("11", "12"):
            continue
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
    (root / "parts.json").write_text(json.dumps(inventory, indent=2) + "\n")


def display_parts(spec, items, t):

    yield from items
    yield a.Item("18_badge", stem.mark(0.095), m.WHITE)
    yield a.Item(
        "18_size", grip._badge(number(spec), 1, grip.SIZE_FLOOR, 0.095), m.WHITE
    )
    yield a.Item("18_model", grip.rear_paint(), m.WHITE)
    yield a.Item("18_pin_paint", stem.pin_paint(), m.WHITE)


def export(spec, t, name, long=False):
    items, paths = build(spec, t, long=long)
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

    for p in display_parts(spec, items, t):
        add(p.label, mesh(p.geom), p.color)
    for path in paths.values():
        add("17_cable", a.tubing(path), STEEL)
    scene.export(OUT / spec.key / name)
    print(name, len(scene.geometry), np.round(scene.extents * 1000, 3))


if __name__ == "__main__":
    for spec in SIZES.values():
        stls(spec)
        export(spec, 0, "open.glb")
        export(spec, 1, "closed.glb")
        export(spec, 0, "long.glb", True)
    stls(SIZES["blue"], True)
