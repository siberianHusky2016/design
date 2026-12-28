"""B4 concealed cable study. Parametric visual/clearance model, not a print kit.

Coordinates and hardware follow the open B4 draft. Positive station is -Y.
A moving cable fairlead feeds four bores in the liner inside the spring. A lower
fixed flare takes the leads around the captive nut and into the trigger skirt.
"""

from functools import lru_cache
from math import sqrt

import manifold3d as md
import numpy as np
import trimesh as tm

from design.components.hardware import screw, wire
from design.core.geometry import mesh_of

from . import assembly as a
from . import heel, spring
from . import model as m

OUT = a.OUT / "concealed"
M = md.Manifold
ENTRY = 24.5
THROAT = 42.5
LOW = THROAT + spring.INSTALLED
LINER_END = 65.0
PULL = 90.0
ENTRY_X = 9.8
PLANE = 11.55
R_GUIDE = 3.25
PORT = R_GUIDE / sqrt(2)
ROOT = 6.35
BORE = 1.10
STEM_START = 30.5
STEM_NUT = STEM_START + 47.1
SLIDE_LENGTH = 19.8
FLOOR = 87.0
EXIT = 82.0
SAMPLES = 50


def cyl(rad, top, bottom):
    return m.rail(m.circle(2 * rad), top, bottom)


def ease(t):
    return (1 - np.cos(np.pi * t)) / 2


def channel(top, bottom, start, end, n=SAMPLES):
    # Smooth curve with vertical tangents at both entries.
    t = np.linspace(0, 1, n + 1)
    xz = np.array(start) + ease(t)[:, None] * (np.array(end) - np.array(start))
    return np.column_stack([xz[:, 0], -top - (bottom - top) * t, xz[:, 1]])


def upper():
    return channel(ENTRY, THROAT, (ENTRY_X, PLANE), (PORT, PORT))


def lower():
    return channel(LOW, EXIT, (PORT, PORT), (ROOT, ROOT))


def tube(curve, radius):
    # Ring planes perpendicular to the cable centerline, with round mouths.
    from design.core.validation import sweep_wire

    return sweep_wire(curve, radius * 2)


def lanes(solid):
    return M.batch_boolean(
        [m.reflect(m.reflect(solid, 0, h), 2, s) for h in m.SIDES for s in m.SIDES],
        md.OpType.Add,
    )


def loft(ys, polygons):
    def contour(g):
        return np.array(g.exterior.coords)[:-1]

    v = [
        np.c_[p[:, 0], np.full(len(p), -y), p[:, 1]]
        for y, p in zip(ys, map(contour, polygons), strict=True)
    ]
    n = len(v[0])
    assert all(len(p) == n for p in v)
    j = np.arange(n * (len(v) - 1)).reshape(-1, n)
    k = np.roll(j, -1, axis=1)
    f = np.vstack(
        [
            np.stack(t, axis=-1).reshape(-1, 3)
            for t in [(j, k, k + n), (j, k + n, j + n)]
        ]
    )
    q = np.arange(1, n - 1)
    ends = np.c_[q * 0, q, q + 1]
    model = tm.Trimesh(
        np.vstack(v),
        np.vstack([f, ends[:, ::-1], ends + (len(v) - 1) * n]),
        process=False,
    )
    if model.volume < 0:
        model.invert()
    return M(
        md.Mesh(np.array(model.vertices, dtype="f4"), np.array(model.faces, dtype="u4"))
    )


@lru_cache(None)
def funnel():
    # The saddle is one broad shell without tall posts. Four leads turn
    # together into an opaque tube which follows the upper seat.
    u = upper()
    sections = []
    for t in np.linspace(0, 1, len(u)):
        h = ease(t)
        sections.append(
            m.rr(24.5 * (1 - h) + 17.0 * h, 28.5 * (1 - h) + 17.0 * h, 3.0 + 5.1 * h)
        )
    shell = loft(-u[:, 1], sections)
    g = shell + cyl(4.4, THROAT - 0.2, LINER_END)
    # Axial guide and four uninterrupted, radially separated bores.
    g -= cyl(4.91, ENTRY - 1, 33.15)
    g -= cyl(2.18, 33, LINER_END + 1)
    way = np.vstack((u[0] + [0, 1, 0], u, [PORT, -LINER_END - 1, PORT]))
    g -= lanes(tube(way, BORE / 2))
    return g


@lru_cache(None)
def shell_parts():
    half = M.cube((80, 90, 80)).translate((-40, -119, -40))
    return funnel() - half, funnel() ^ half


@lru_cache(None)
def fixed():
    # Recessed drive faces the head. Sleeve passage terminates above the nut.
    top = m.main_holes(m.xy(m.bar([(-m.HALF, 0), (m.HALF, 0)], 4.8), 9.6, -4.8))
    g = top + cyl(4.6, 0, 32.6)
    g -= cyl(3.80, -6, STEM_START)
    g -= cyl(2.05, STEM_START - 0.1, 37)
    return g


@lru_cache(None)
def hub():
    g = cyl(10.4, LOW, FLOOR)
    g -= cyl(2.05, LOW - 0.6, STEM_NUT + 5)
    nut = (
        m.hexagon(8.36, 3.25)
        .rotate((0, 0, 30))
        .rotate((90, 0, 0))
        .translate((0, -STEM_NUT, 0))
    )
    # Model the occupied nut pocket only. Split and retention remain open.
    g -= nut
    track = lower()
    return g - lanes(
        tube(np.vstack((track[0] + [0, 1, 0], track, [ROOT, -FLOOR - 1, ROOT])), 0.55)
    )


@lru_cache(None)
def handle():
    # One raised central skirt conceals the exit leads throughout the stroke.
    h = PULL + 5
    p = [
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
    g = (
        m.xy(m.fillet(m.Polygon(p + [(-x, y) for x, y in p[-2:0:-1]]), 0.8), 13.2, -6.6)
        .rotate((0, 90, 0))
        .translate((0, -h, 0))
    )
    g += cyl(11.6, PULL - SLIDE_LENGTH, PULL + 10)
    for off in (16.8, 12.9, 9.0, 5.1):
        g += cyl(11.95, PULL - off - 0.55, PULL - off + 0.55)
    g -= cyl(10.87, PULL - SLIDE_LENGTH - 0.5, PULL)
    g -= m.rail(m.handle(0.30), PULL - 0.2, PULL + 11)
    hole = cyl(0.65, PULL - 0.3, PULL + 11).translate([ROOT, 0, ROOT])
    # The underside recess hides the stop barrels and shields trimmed wire ends.
    rim = cyl(11.6, PULL + 9.75, PULL + 13.65) - cyl(10.62, PULL + 9.5, PULL + 14.1)
    return (g + rim) - lanes(hole)


@lru_cache(None)
def lower_stem():
    delta = PULL - m.GRIP + 2
    g = m.thumb().translate((0, -delta, 0))
    # Preserve the loop and .3 mark. The new guide continues up to the exit fitting.
    g -= M.cube((50, 170, 60)).translate((-25, -FLOOR, -30))
    return g


def entrance(t):
    return ENTRY + heel.stroke(t)


def pull(t):
    # Inextensible centerline. The fan and flare have constant arc lengths.
    # Shortening of the internal straight segment offsets the inlet motion.
    def length(k):
        x, y = m.cable_eye(k)
        return np.hypot(x - ENTRY_X, y + entrance(k)) - heel.stroke(k)

    return float(length(0) - length(t))


def route(t, side, sign):
    x, y = m.cable_eye(t)
    lead = [x, y, PLANE]
    u = upper().copy()
    u[:, 1] -= heel.stroke(t)
    return np.vstack([lead, u, lower(), [ROOT, -PULL - pull(t), ROOT]]) * [
        sign,
        1,
        side,
    ]


def complete_line(t, side, sign):
    """Paired ports at the lobe and a single stop under the grip. Do not reuse V1 marks."""
    way = route(t, side, sign)
    normal = np.array([0.0, 0.0, -side * sign])
    across = np.array([float(sign), 0.0, 0.0])
    direction = way[1] - way[0]
    direction /= np.linalg.norm(direction)
    across -= direction * np.dot(direction, across)
    across /= np.linalg.norm(across)
    shoulder = way[0] + direction * 9.5
    loose = shoulder + wire.STRANDS * across
    face = way[0].copy()
    face[2] = side * (m.LAYERS[sign][0] + (0 if sign == 1 else m.THICK))
    x, y = m.polar(1, m.START - m.SWEEP * t)
    axis = np.array([x * sign, y, 0.0])
    crown = face - normal * m.CROWN_DEPTH
    r = wire.TUBE[2] / 2
    pts = np.array(
        [
            loose + (r + wire.TAIL) * direction,
            loose - r * direction,
            *wire.upper_leg(face + wire.ARCH * axis, normal, loose - r * direction)[
                ::-1
            ],
            *wire.arc(crown, axis, -normal),
            *wire.upper_leg(face - wire.ARCH * axis, normal, shoulder - r * direction),
            shoulder - r * direction,
            shoulder + r * direction,
            *way[1:],
            way[-1] - [0, 13.1, 0],
        ]
    )
    return pts, [
        (shoulder + wire.STRANDS * across / 2, direction),
        (way[-1] - [0, 11.3, 0], np.array([0.0, -1.0, 0.0])),
    ]


@lru_cache(None)
def head():
    return [
        p
        for p in a.build(0, with_spring=False)[0]
        if p.label.startswith(("08_", "09_", "10_", "11_", "12_", "14_axle", "15_axle"))
    ]


def assembly(t):
    parts = []

    def add(n, s, c, group="fixed", side=0, sign=0):
        parts.append(a.Item(n, s, c, group, side, sign))

    move = (0, -heel.stroke(t), 0)
    add("01_spine", fixed(), m.WHITE)
    add("02_thumb", lower_stem(), m.BLACK)
    add("03_shoe", heel.carriage().translate(move), m.BLUE, "slider")
    add("04_fixed", hub(), m.BLACK)
    add("05_grip", handle().translate((0, -pull(t), 0)), m.BLACK, "trigger")
    top, bottom = shell_parts()
    add("18_fairing", top.translate(move), m.BLUE, "slider")
    add("18_liner", bottom.translate(move), m.BLACK, "slider")
    for name, solid in heel.rollers(t):
        add(
            "19_" + name,
            solid,
            m.WHITE if "roll" in name.lower() else m.STEEL,
            "slider",
        )
    for side in m.SIDES:
        for sign, (start, _) in m.LAYERS.items():
            # Turn the outer lobes over, so the two cable exits face each other.
            solid = heel.lobe()
            if sign > 0:
                solid = solid.mirror([0, 0, 1]).translate((0, 0, m.THICK))
            add(
                "06_right" if sign > 0 else "07_left",
                a.mount(solid, side, sign, t, start),
                m.BLUE,
                "fan",
                side,
                sign,
            )
    parts.extend(head())
    # Thin smooth tubular spacer holds the two fixed faces apart on the third screw.
    add("20_bearing_tube", cyl(2.0, 32.6, LOW) - cyl(1.82, 32.4, LOW + 0.3), m.STEEL)
    cables = {}
    for side in m.SIDES:
        for sign in m.SIDES:
            path, ends = complete_line(t, side, sign)
            cables[(side, sign)] = path
            for suffix, (pos, direction) in zip(["upper", "stop"], ends, strict=True):
                add(
                    "16_" + suffix, a.crimp(pos, direction), m.STEEL, "tube", side, sign
                )
    add(
        "13_sleeve",
        spring.sleeve(spring.INSTALLED - heel.stroke(t))
        .rotate((-90, 0, 0))
        .translate((0, -LOW, 0)),
        m.BLACK,
        "spring",
    )
    for j, part in enumerate(screw.fasteners(STEM_START, STEM_NUT)):
        shape = part.solid.transform(part.matrix[:3])
        if j:
            shape = shape.rotate((0, 30, 0))
        add("15_nut" if j else "14_stem", shape, m.STEEL)
    return parts, cables


def export(t, filename):
    parts, routes = assembly(t)
    scene = tm.Scene()

    def put(n, g, col):
        g.apply_scale(0.001)
        g.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=n,
                baseColorFactor=[*bytes.fromhex(col[1:]), 255],
                roughnessFactor=0.39,
                metallicFactor=0.62 if col == m.STEEL else 0.08,
            )
        )
        scene.add_geometry(g, geom_name=f"{n}_{len(scene.geometry):02d}")

    for p in parts:
        put(p.label, mesh_of(p.geom), p.color)
    for r in routes.values():
        put("17_cable", a.tubing(r), m.STEEL)
    scene.export(OUT / filename)
    print(filename, len(scene.geometry), scene.extents * 1000)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for k in [0, 0.5, 1]:
        items, paths = assembly(k)
        print(k, pull(k), heel.stroke(k), a.overlaps(items), flush=True)
        for key, q in paths.items():
            wire3 = tube(q, wire.WIRE / 2)
            hit = [
                (p.label, round((p.geom ^ wire3).volume(), 4))
                for p in items
                if p.motion != "tube" and (p.geom ^ wire3).volume() > 1e-5
            ]
            if key[0] == 1:
                print(key, hit, flush=True)
    for t, n in [(0, "open.glb"), (1, "closed.glb")]:
        export(t, n)
