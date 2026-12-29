"""Released Camalot Z4 .3. Dimensions in mm, exported glTF in metres.

This is a fixed visual reference, independent of every souvenir build. See
dimensions.json for the measurements, image sources and interpretation.
Only primitive mesh utilities are reused from the Friend study.
"""

from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

import numpy as np
import trimesh as tm
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from PIL import Image
from shapely.geometry import Polygon

from references.cams.WildCountry.model import (
    closed,
    cylinder,
    dot,
    frame,
    grid,
    plate,
    rounded,
    slot,
    spline,
    tube,
    unit,
)

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "Z4-0.3.glb"

SPAN = 22.6
HEAD = 30.7
THICKNESS = 4.7
PIVOT = 2.8  # half the photo-derived axle pitch
ANGLE = np.deg2rad(14.5)
TRIGGER = 70.0
THUMB = TRIGGER + 67
EYE = THUMB + 49
SLING = EYE + 86

# sRGB, metalness, roughness. Use distinct finishes on the faces and treads.
FINISH = {
    "Cobalt": ("0863b7", 0.48, 0.30),
    "Deep blue": ("06488e", 0.48, 0.34),
    "Guide": ("095ca7", 0.51, 0.27),
    "Blasted": ("d3d4d4", 0.46, 0.57),
    "Alloy": ("b4ada3", 0.49, 0.46),
    "Peened": ("c7c2bb", 0.60, 0.40),
    "Plate": ("39373a", 0.50, 0.39),
    "Piano wire": ("746d66", 0.65, 0.30),
    "Swage": ("ccd1d4", 0.57, 0.27),
    "Wire": ("a5a29f", 0.52, 0.39),
    "Strand": ("5f5b59", 0.58, 0.32),
    "Boot": ("29292f", 0.02, 0.65),
    "Grip": ("242429", 0.04, 0.52),
    "Edge": ("39393d", 0.06, 0.40),
    "Shadow": ("111116", 0.01, 0.66),
    "Legend": ("f2f2ed", 0.04, 0.46),
    "Jacket": ("7894b1", 0.22, 0.15),
    "Weave": ("ffffff", 0, 0.90),
}
scene: tm.Scene


def add(name, material, pieces, *, face=False, uv=None, texture=None):
    mesh = tm.util.concatenate(pieces) if isinstance(pieces, list) else pieces
    if face:  # sketch across grip, looking from +X
        mesh.apply_transform(tm.transformations.rotation_matrix(pi / 2, [0, 1, 0]))
    # Smooth the fillets without smearing highlights across flat end faces.
    if name.startswith(
        (
            "Lobe",
            "Axle",
            "Cable guide flange",
            "Guide diamond",
            "Thumb fork",
            "Thumb badge",
            "Thumb size",
            "Thumb reverse",
            "Thumb recessed",
            "Swaged stem",
            "RigidFlex",
            "Trigger finger",
            "Sling label",
        )
    ):
        mesh = tm.graph.smooth_shade(mesh, angle=0.62, facet_minarea=35)
    rgb, metal, rough = FINISH[material]
    clear = material == "Jacket"
    pbr = tm.visual.material.PBRMaterial(
        name=material,
        baseColorFactor=[*bytes.fromhex(rgb), 91 if clear else 255],
        metallicFactor=metal,
        roughnessFactor=rough,
        alphaMode="BLEND" if clear else "OPAQUE",
        baseColorTexture=texture,
        doubleSided=texture is not None,
    )
    mesh.metadata.clear()
    mesh.apply_scale(0.001)
    mesh.visual = tm.visual.TextureVisuals(uv=uv, material=pbr)
    if not np.isfinite(mesh.vertices).all() or not np.isfinite(mesh.vertex_normals).all():
        raise ValueError(f"Invalid geometry in {name}")
    scene.add_geometry(mesh, node_name=name, geom_name=name)


def section(w, d, exponent=0.6, n=48):
    """Rounded rectangular cross section. w and d are half-extents."""
    t = np.arange(n) * 2 * pi / n
    v = np.c_[np.cos(t), np.sin(t)]
    return np.sign(v) * abs(v) ** exponent * [w, d]


def collar(rows):
    """Loft sections around Y in front-view coordinates."""
    return grid(
        [
            np.c_[q[:, 0], np.full(len(q), y), q[:, 1]]
            for y, w, d, e in rows
            for q in [section(w, d, e)]
        ]
    )


def text(value, width, height, y, z, angle=0):
    path = TextPath((0, 0), value, size=1, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    bounds = path.get_extents()
    result = Polygon()
    rot = np.array([[cos(angle), -sin(angle)], [sin(angle), cos(angle)]])
    for contour in path.to_polygons():
        pts = (contour - (bounds.min + bounds.max) / 2) * [
            width / bounds.width,
            height / bounds.height,
        ]
        result = result.symmetric_difference(Polygon(pts @ rot.T + [0, y]).buffer(0))
    return plate(result, z, z + 0.04)


def spiral(angle, inset=0):
    # At the released tangent the normal points along -X. The measured pitch
    # sets the centre of the spiral on the opposite axle.
    radius = (SPAN / 2 + PIVOT) / cos(ANGLE) * np.exp(-(angle + ANGLE) * np.tan(ANGLE)) - inset
    return np.stack([PIVOT - radius * np.cos(angle), radius * np.sin(angle)], axis=-1)


def lobe_parts(z0, outer):
    z1 = z0 + THICKNESS
    end = np.deg2rad(68)
    contact = spiral(np.linspace(-ANGLE, end, 105), 0.14)
    heel = spline(
        [
            contact[-1],
            (1.55, 9.31),
            (4.8, 9.48),
            (6.1, 9.38),
            (7.24, 8.47),
            (7.59, 6.98),
            (7.16, 2.6),
            (6.68, -0.96),
            (5.82, -2.53),
            (4.18, -3.26),
            (2.8, -3.46),
            (-4.2, -3.77),
            (-8.61, -4.12),
            (-10.87, -4.07),
            (-11.13, -3.84),
        ],
        98,
    )
    # Long arched window and two pin bores visible in the .3 side view.
    window = closed(
        [
            (-4.32, 0.25),
            (-3.82, 2.61),
            (-2.5, 4.87),
            (-0.55, 6.65),
            (1.69, 7.75),
            (3.52, 7.94),
            (4.61, 7.27),
            (4.73, 5.84),
            (4.08, 4.7),
            (2.01, 3.54),
            (0.22, 2.48),
            (-1.04, 0.36),
            (-1.91, -1.08),
            (-3.38, -1.34),
        ]
    )
    base = Polygon(np.vstack([contact, heel[1:]]))
    for hole in (dot(PIVOT, 0, 1.49), dot(-5.33, 5.78, 0.78), dot(5.5, 2.67, 0.46), window):
        base = base.difference(hole)
    body = plate(base, z0, z1, 0.105)

    # The two shallow contact grooves jog in opposite directions across
    # the central strip. Sweep whole sections so the notches catch light.
    def tread(a, b, za, zb, depth, shift=0):
        angles = np.linspace(a, b, 76)
        if shift:
            angles = np.unique(
                np.r_[
                    angles, *[[k - 0.049, k - 0.038, k + 0.038, k + 0.049] for k in (0.135, 0.414)]
                ]
            )
        depth_cut = np.zeros(len(angles))
        for k in (0.135, 0.414):
            depth_cut += 0.106 * np.clip((0.049 - abs(angles - k)) / 0.011, 0, 1)
        angles += shift * np.clip(np.minimum((angles - a) / 0.13, (b - angles) / 0.16), 0, 1)
        top = spiral(angles, depth_cut)
        root = spiral(angles, depth)
        return grid(
            [[[*p, za], [*p, zb], [*q, zb], [*q, za]] for p, q in zip(top, root, strict=True)]
        )

    edges = z0 + np.array([0.055, 1.35, 3.35, THICKNESS - 0.055])
    treads = [
        tread(-ANGLE, end, a, b, 0.25, 0.046 if i == 1 else 0)
        for i, (a, b) in enumerate(pairwise(edges))
    ]
    # Continue the silver cap over the crown. The blue anodizing starts
    # on the rounded trailing lip, above the pivot side.
    crown = heel[(heel[:, 0] <= 4.70) & (heel[:, 1] > 9.02)]
    top = np.vstack([spiral(end), crown[1:] + [0, 0.14]])
    treads.append(
        grid(
            [
                [
                    [x, y, edges[0]],
                    [x, y, edges[-1]],
                    [x, y - 0.25, edges[-1]],
                    [x, y - 0.25, edges[0]],
                ]
                for x, y in top
            ]
        )
    )
    # The lugs on the inner and outer treads project across the spring gap
    # on opposite sides of the crown, not across the full contact arc.
    tab = (z0 - 1.69, z0 + 0.12) if outer else (z1 - 0.12, z1 + 1.69)
    treads.append(tread(0.748, 1.167, *tab, 1.35))
    return body, tm.util.concatenate(treads)


def head():
    for lane, z0, outer in (("outer", 9.34, True), ("inner", 2.60, False)):
        body, tread = lobe_parts(z0, outer)
        for sign, name in [(1, "front"), (-1, "back")]:
            scale = (1 if outer else -1, 1, sign)
            add(
                f"Lobe {name} {lane}",
                "Cobalt" if outer else "Deep blue",
                body.copy().apply_scale(scale),
            )
            add(f"Lobe {name} {lane} tread", "Blasted", tread.copy().apply_scale(scale))

    pins, bars, shafts, springs, washers = [], [], [], [], []
    for x in (-PIVOT, PIVOT):
        shafts.append(cylinder((x, 0, -14.86), (x, 0, 14.86), 1.44, 40))
    for side in (-1, 1):
        bar = slot((-PIVOT, 0), (PIVOT, 0), 3.38)
        for x in (-PIVOT, PIVOT):
            bar -= dot(x, 0, 1.47)
            pins.append(
                tube(
                    [(x, 0, z * side) for z in (14.61, 14.76, 15.17, 15.30, HEAD / 2)],
                    [1.95, 2.14, 2.14, 2.03, 1.86],
                    44,
                    perp=(1, 0, 0),
                )
            )
            washers.append(cylinder((x, 0, 14.035 * side), (x, 0, 14.20 * side), 2.55, 40))
            theta = np.linspace(0.5, 5.95 * pi, 106)
            spring = np.c_[
                x + 1.96 * np.cos(theta),
                1.96 * np.sin(theta),
                side * np.linspace(7.58, 9.06, len(theta)),
            ]
            springs.append(tube(spring, 0.241, 10))
        bars.append(plate(bar, 14.16, 14.81, 0.115).apply_scale([1, 1, side]))
        springs.append(
            tube(
                spline(
                    [
                        (-4.45, 1, 8.73 * side),
                        (-5, -1.8, 8.74 * side),
                        (-3.5, -3.7, 8.73 * side),
                        (0, -4.03, 8.7 * side),
                        (3.5, -3.25, 8.66 * side),
                        (5.54, 2.65, 8.65 * side),
                        (5.5, 2.67, 9.60 * side),
                    ],
                    53,
                ),
                0.24,
                9,
            )
        )
    add("Axle pins", "Plate", shafts)
    add("Axle end plates", "Plate", bars)
    add("Axle rivet heads", "Peened", pins)
    add("Axle shoulders", "Piano wire", washers)
    add("Torsion springs", "Piano wire", springs)
    yoke = rounded(
        [
            (-5.98, 2.84),
            (5.98, 2.84),
            (6.32, -0.96),
            (5.15, -4.35),
            (4.15, -5.42),
            (4.06, -21.91),
            (-4.06, -21.91),
            (-4.15, -5.42),
            (-5.15, -4.35),
            (-6.32, -0.96),
        ],
        0.91,
    )
    for x in (-PIVOT, PIVOT):
        yoke -= dot(x, 0, 1.48)
    add("Swaged stem head", "Alloy", plate(yoke, -2.46, 2.46, 0.44))


def rope(path, radius, pitch, count=7, ref=(0, 0, 1), sides=7):
    """Lay individual filaments along a curved wire centreline."""
    path = np.asarray(path)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    u, v = frame(path, perp=ref)
    strands = [tube(path, 0.78 * radius, 13, ref)]
    for index in range(count):
        phase = (d * 2 * pi / pitch + index * 2 * pi / count)[:, None]
        strand = path + 0.727 * radius * (u * np.cos(phase) + v * np.sin(phase))
        strands.append(tube(strand, radius * 0.285, sides, ref))
    return tm.util.concatenate(strands)


def wires():
    tops, crimps, strands, returns = [], [], [], []
    for side in (-1, 1):
        for x in (-1, 1):
            z = 8.82 if x < 0 else 7.82
            plug = 13.74 if x < 0 else 2.86
            eye = spline(
                [
                    (5.33, 5.78, plug),
                    (5.33, 5.78, z + (0.35 if x < 0 else -0.32)),
                    (5.78, 5.05, z),
                    (6.48, 3.28, z),
                    (6.37, -0.28, z),
                    (5.35, -9.42, z),
                ],
                33,
            )
            # Run the hook through the small side hole and bend down outside the spring.
            scaling = np.array([x, 1, side])
            tops.append(tube(eye * scaling, 0.378, 10, perp=(1, 0, 0)))
            end = np.array([4.35, -14.88, 8.17])
            v = unit(end - eye[-1])
            sleeve = np.linspace(eye[-1], end, 2)
            crimps.append(
                tube(
                    np.array(
                        [sleeve[0] - v * 0.08, sleeve[0] + v * 0.09, end - v * 0.09, end + v * 0.08]
                    )
                    * scaling,
                    [0.98, 1.09, 1.09, 0.97],
                    20,
                )
            )
            path = spline(
                [
                    end,
                    (3.57, -18.8, 7.96),
                    (2.24, -23.94, 7.65),
                    (1.7, -26.1, 7.25),
                    (1.28, -30.85, 5.07),
                    (1.07, -36.9, 4.27),
                    (1.1, -62, 4.6),
                    (1.45, -74.11, 4.68),
                ],
                132,
            )
            strands.append(rope(path * scaling, 0.47, 5.6, 5, sides=5))
        turn = spline(
            [
                (-1.45, -74.11, 4.68),
                (-1.48, -77.3, 4.68),
                (-0.87, -78.5, 4.68),
                (0, -78.8, 4.68),
                (0.95, -78.38, 4.68),
                (1.43, -77.1, 4.68),
                (1.45, -74.11, 4.68),
            ],
            40,
        )
        returns.append(rope(turn * [1, 1, side], 0.48, 5.6, 6))
    add("Wire hooks", "Peened", tops)
    add("Lead ferrules", "Swage", crimps)
    add("Four operating cables", "Wire", strands)
    add("Cable returns", "Wire", returns)
    mains = []
    y = np.linspace(-20, -101.8, 264)
    for a in (0, pi):
        theta = a + (y + 21) * (2 * pi / 64)
        path = np.c_[1.24 * np.cos(theta), y, 1.24 * np.sin(theta)]
        mains.append(rope(path, 1.60, 15.8, 9))
    add("Twisted stem cables", "Wire", mains)


def insignia(y, z, size):
    # The thin open chevron and solid lozenge are separate ink islands.
    shapes = [
        [(-1.28, 0), (0, 1.87), (0.34, 1.37), (-0.57, 0), (0.34, -1.37), (0, -1.87)],
        [(-0.29, 0), (0.48, 1.14), (1.25, 0), (0.48, -1.14)],
    ]
    return [plate(Polygon(np.array(shape) * size + [0, y]), z, z + 0.038) for shape in shapes]


def guide():
    # Sketch the front view in (-Z,Y,X) and the top view across the cable ports.
    flange = Polygon(section(10.15, 4.32, 0.56, 80))
    flange -= dot(0, 0, 3.14)
    for side in (-1, 1):
        flange -= slot((side * 7.79, -2.25), (side * 7.79, 2.25), 0.84)
        for depth in (-1.49, 1.49):
            flange -= dot(5.28 * side, depth, 0.59)
    lip = plate(flange, 0, 3, 0.18)
    lip.apply_transform(tm.transformations.rotation_matrix(pi / 2, [1, 0, 0]))
    lip.apply_translation([0, -23.56, 0])
    add("Cable guide flange", "Guide", lip, face=True)
    add(
        "Cable guide skirt",
        "Guide",
        collar(
            [
                (-26.2, 8.95, 4.24, 0.59),
                (-26.58, 8.23, 4.25, 0.56),
                (-26.94, 7.54, 4.27, 0.55),
                (-27.64, 7.12, 4.3, 0.52),
                (-31.85, 7.03, 4.31, 0.51),
                (-32.27, 6.59, 4.09, 0.52),
            ]
        ),
        face=True,
    )
    for side in (-1, 1):
        mark = insignia(-27.96, 4.32, 1.07)
        if side < 0:
            for m in mark:
                m.apply_transform(tm.transformations.rotation_matrix(pi, [0, 1, 0]))
        add("Guide diamond " + str(side), "Legend", mark, face=True)
        pad = rounded([(-1.94, -28), (1.94, -28), (1.94, -30.65), (-1.94, -30.65)], 0.54)
        add(
            "Guide side stamp " + str(side),
            "Deep blue",
            plate(pad, 6.98, 7.17, 0.078).apply_scale([1, 1, side]),
        )
        add(
            "Guide pin seat " + str(side),
            "Plate",
            cylinder((0, -25, 10.06 * side), (0, -25, 10.20 * side), 0.65, 18),
        )
        add(
            "Guide pin " + str(side),
            "Peened",
            cylinder((0, -25, 10.19 * side), (0, -25, 10.23 * side), 0.29, 14),
        )


def sleeve():
    # An open, oblong helical jacket. The outer edges have narrow bevels
    # and the cut opens more at midspan, revealing the twisted cables.
    shells = []
    for top, bottom in [(-32.33, -35.03), (-61.29, -64.62)]:
        shells.append(
            collar(
                [
                    (top, 6.74, 4.46, 0.50),
                    (top - 0.24, 7.10, 4.72, 0.52),
                    (bottom + 0.23, 7.10, 4.72, 0.52),
                    (bottom, 6.85, 4.45, 0.52),
                ]
            )
        )
    count = 8 * 88 + 1
    phi = np.linspace(0, 16 * pi, count)
    q = np.c_[-np.cos(phi), np.sin(phi)]
    q = np.sign(q) * abs(q) ** 0.52
    # A nearly straight saw cut across each broad face, with a short
    # slope around the edge of the sleeve.
    phase = np.unwrap(np.arctan2(q[:, 1], -q[:, 0]))
    y = -34.95 - phase / (2 * pi) * 3.22 - 0.78 * (1 + np.tanh((phi - 7.82 * pi) / 1.9)) / 2
    rim = [
        (7.06, 4.69, 1.23),
        (6.94, 4.59, 1.35),
        (5.71, 3.47, 1.35),
        (5.71, 3.47, -1.35),
        (6.94, 4.59, -1.35),
        (7.06, 4.69, -1.23),
    ]
    rings = np.stack([np.c_[q[:, 0] * w, y + dy, q[:, 1] * d] for w, d, dy in rim], axis=1)
    shells.append(grid(rings))
    add("RigidFlex slotted sleeve", "Boot", shells, face=True)


def trigger():
    # Loft the curved wings. The two underside cavities terminate in closed
    # end walls. The narrow rib between them follows the curve of the saddle.
    stations = np.array(
        [
            (0, 5.72, 1.55, 4.4),
            (5.8, 5.88, 1.8, 4.8),
            (8, 5.94, 1.27, 5.2),
            (10, 5.99, 0.38, 5.72),
            (13, 6.01, -0.24, 5.94),
            (16, 5.98, -0.42, 5.75),
            (19, 5.87, -0.19, 5.02),
            (21.7, 5.61, 0.47, 3.84),
            (22.8, 5.30, 0.6, 3.25),
            (23.47, 4.73, 0.44, 2.8),
            (23.94, 3.93, -0.02, 2.23),
            (24, 3.4, -0.41, 2.03),
        ]
    )

    def profile(z):
        w, up, down = [np.interp(abs(z), stations[:, 0], col) for col in stations.T[1:]]
        return w, up - TRIGGER, -down - TRIGGER

    rings = []
    for z in np.linspace(-24, 24, 193):
        w, top, bottom = profile(z)
        relief = np.clip(min((abs(z) - 8) / 0.75, (21.77 - abs(z)) / 0.83), 0, 1) * 2.7
        h = bottom + relief
        side = [
            (0, top),
            (0.63 * w, top - 0.041),
            (0.84 * w, top - 0.18),
            (w - 0.24, top - 0.48),
            (w, top - 0.86),
            (w, bottom + 0.99),
            (w - 0.24, bottom + 0.49),
            (w - 0.82, bottom + 0.09),
            (w - 1.25, bottom),
            (0.66 * w, bottom + 0.02),
            (0.63 * w, bottom + 0.16),
            (0.61 * w, h + 0.19),
            (0.57 * w, h + 0.32),
            (0.84, h + 0.32),
            (0.68, h + 0.22),
            (0.65, bottom + 0.15),
            (0.49, bottom + 0.02),
            (0, bottom),
        ]
        rings.append([(z, y, d) for d, y in side] + [(z, y, -d) for d, y in side[-2:0:-1]])
    saddle = grid(rings)
    blend = collar(
        [
            (-64.21, 6.68, 4.40, 0.53),
            (-64.68, 7.06, 4.7, 0.50),
            (-66.01, 7.67, 5.21, 0.49),
            (-67.75, 9.29, 5.68, 0.48),
            (-69.11, 11.65, 5.81, 0.54),
            (-70.9, 12.34, 5.64, 0.62),
        ]
    )
    add("Trigger finger bar", "Grip", [saddle, blend], face=True)
    dots = []
    for side in (-1, 1):
        for x in np.linspace(9.9, 21.25, 7):
            _, y, _ = profile(x)
            for z in (-3.59, -1.21, 1.21, 3.59):
                bump = tm.creation.icosphere(subdivisions=1, radius=0.58)
                dots.append(
                    bump.apply_scale([1, 0.74, 1]).apply_translation([x * side, y - 0.19, z])
                )
    add("Trigger raised dots", "Boot", dots, face=True)


def thumb():
    # Pressed termination and round-to-flat transition at the throat.
    add(
        "Thumb ferrule",
        "Swage",
        collar(
            [
                (-97.41, 3.04, 3.04, 1),
                (-97.67, 3.36, 3.36, 1),
                (-100.53, 3.36, 3.36, 1),
                (-100.82, 3.14, 3.14, 1),
            ]
        ),
        face=True,
    )
    add(
        "Thumb throat",
        "Grip",
        collar(
            [
                (-100.56, 3.16, 3.16, 1),
                (-100.97, 3.73, 3.73, 0.91),
                (-105.78, 3.93, 3.83, 0.86),
                (-109.2, 4.41, 4.16, 0.76),
                (-111.32, 4.99, 4.38, 0.57),
                (-113.28, 5.76, 4.47, 0.36),
                (-114.55, 6.34, 4.48, 0.3),
            ]
        ),
        face=True,
    )
    shoulder = spline(
        [
            (5.44, -112.84),
            (6.19, -114.22),
            (8.93, -120.4),
            (13.9, -131.48),
            (15.6, -135.92),
            (15.43, -136.57),
            (12.69, -137.68),
            (8.74, -138.84),
            (7.64, -138.56),
            (5.36, -136.65),
            (2.56, -135.97),
            (0, -135.94),
        ],
        75,
    )
    bridge = Polygon(np.vstack([shoulder, shoulder[-2::-1] * [-1, 1]]))
    triangle = rounded([(0, -112.38), (9.68, -133.12), (-9.68, -133.12)], 2.0)
    add("Thumb fork", "Grip", plate(bridge - triangle, -4.51, 4.51, 1.23), face=True)
    add(
        "Thumb recessed field", "Shadow", plate(triangle.buffer(0.02), -2.68, 2.68, 0.35), face=True
    )
    island = rounded([(0, -118.66), (5.42, -129.85), (-5.42, -129.85)], 1.14)
    add("Thumb badge", "Edge", plate(island, -3.22, 3.22, 0.35), face=True)
    add("Thumb size .3", "Legend", text(".3", 2.5, 2.44, -125.72, 3.23, pi), face=True)
    mark = insignia(-125.71, 3.23, 0.78)
    for m in mark:
        m.apply_transform(tm.transformations.rotation_matrix(pi, [0, 1, 0]))
    add("Thumb reverse diamond", "Legend", mark, face=True)
    ribs = []
    for i in range(-4, 5):
        x = i * 1.18
        y = -THUMB + 1.10 - 0.022 * x**2
        ribs.append(
            tube(
                spline(
                    [
                        (x - 0.38, y + 0.48, -3.97),
                        (x - 0.08, y, -3.18),
                        (x, y, 0),
                        (x + 0.08, y, 3.18),
                        (x + 0.38, y + 0.48, 3.97),
                    ],
                    15,
                ),
                0.29,
                8,
                perp=(1, 0, 0),
            )
        )
    add("Thumb ridges", "Boot", ribs, face=True)
    # Clear coating over a stranded cable. Arc length, not sample index,
    # determines strand rotation as the wire turns around the eye.
    half = [
        (11.98, -136.48, 0),
        (15.54, -146, 0),
        (17.42, -156.29, 0),
        (17.02, -165.65, 0),
        (14.1, -174.56, 0),
        (8.47, -180.4, 0),
        (0, -EYE + 3.05, 0),
    ]
    path = spline(half + [(-x, y, z) for x, y, z in half[-2::-1]], 280)
    add("Thumb loop strands", "Strand", rope(path, 1.86, 25, 9), face=True)
    u, v = frame(path)
    dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    glints = []
    for i in range(6):
        t = (dist * 2 * pi / 25 + i * pi / 3)[:, None]
        glints.append(tube(path + 1.78 * (u * np.cos(t) + v * np.sin(t)), 0.143, 6))
    add("Thumb cable glints", "Swage", glints, face=True)
    add("Thumb loop jacket", "Jacket", tube(path[::2], 3.05, 24), face=True)


def fabric():
    """Interlaced white cells, three blue warp bands and blue transverse bars."""
    y, x = np.mgrid[0:2048, 0:256]
    u, v = x / 256, y / 2048
    s = 34 * u
    t = 520 * v + 0.18 * np.sin(2 * pi * s)
    warp = np.sin((s % 1) * pi) ** 0.58
    weft = np.sin((t % 1) * pi) ** 0.6
    weave = np.where((np.floor(s) + np.floor(t)) % 2, warp, weft)
    dark = (
        (u < 0.073) | (u > 0.927) | (abs(u - 0.5) < 0.035) | ((32 * v + 0.017 * (s % 1)) % 1 < 0.19)
    )
    color = np.where(dark[..., None], [23, 85, 146], [250, 250, 246])
    return Image.fromarray(np.uint8(color * (0.69 + 0.31 * weave[..., None])))


def sling():
    # The sewn loop passes over the inside of the thumb cable, with its
    # return leg slightly farther from the stem at the bottom of the fold.
    stations = [
        (0, -176.59),
        (4.95, -178.24),
        (7.71, -183.77),
        (7.33, -190.3),
        (6.17, -199),
        (6.05, -225),
        (6.94, -251),
        (6.89, -264.6),
        (5.09, -269.6),
        (0, -SLING + 1.05),
        (-5.97, -269.52),
        (-8.87, -263.17),
        (-9.49, -250),
        (-8.97, -224),
        (-6.4, -200),
        (-6.17, -191.31),
        (-7.9, -184.6),
        (-5.49, -178.28),
    ]
    p = spline(stations, 324, True)
    tangent = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    normal = np.c_[-tangent[:, 1], tangent[:, 0]]
    # Rounded edges with folded-in selvedges.
    profile = np.array(
        [
            (-5.91, -0.65),
            (-5.62, -0.94),
            (5.62, -0.94),
            (5.91, -0.65),
            (5.91, 0.65),
            (5.62, 0.94),
            (-5.62, 0.94),
            (-5.91, 0.65),
            (-5.91, -0.65),
        ]
    )
    xy = p[:, None, :] + normal[:, None, :] * profile[None, :, 1, None]
    drift = 0.95 * np.sin((p[:, 1] + EYE) / 24)
    rings = np.dstack([xy, profile[None, :, 0] + drift[:, None]])
    rings[:, :, 1] += -SLING - rings[:, :, 1].min()
    rings = np.concatenate([rings, rings[:1]])
    travel = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[0]]), axis=0), axis=1))]
    i = np.arange(rings.shape[0] * len(profile)).reshape(len(rings), -1)[:-1, :-1].ravel()
    a = i + len(profile)
    faces = np.r_[np.c_[i, i + 1, a], np.c_[a, i + 1, a + 1]]
    mesh = tm.Trimesh(rings.reshape(-1, 3), faces, process=False)
    if mesh.volume < 0:
        mesh.invert()
    uv = np.stack(np.meshgrid((profile[:, 0] + 6) / 12, travel / travel[-1]), axis=-1).reshape(
        -1, 2
    )
    add("Sling checked Dynex", "Weave", mesh, uv=uv, texture=fabric())
    # The overlap lies on the return leg. The bartacks follow the drape,
    # with the manufacturer's label trapped under the folded end.
    seams = []
    pick = (p[:, 0] < 0) & (p[:, 1] < -190) & (p[:, 1] > -245)
    xz = np.c_[p[pick], drift[pick]]
    xz = xz[np.argsort(xz[:, 1])]

    def return_leg(y):
        return np.interp(y, xz[:, 1], xz[:, 0]), np.interp(y, xz[:, 1], xz[:, 2])

    for y in np.linspace(-192.2, -231.4, 44):
        x, z = return_leg(y)
        seams.append(
            tube(
                [(x - 0.94, y, z - 4.82), (x - 1.03, y - 0.29, z), (x - 0.94, y, z + 4.82)],
                0.14,
                6,
                perp=(1, 0, 0),
            )
        )
    add("Sling stitch rows", "Legend", seams)
    tag = rounded([(-5.7, -190), (4.1, -190), (4.1, -210.43), (-5.7, -210.43)], 0.49)
    tag_mesh = plate(tag, -0.54, 0, 0.16)

    def drape(geom):
        for vert in geom.vertices:
            x, z = return_leg(vert[1])
            vert[0] -= z
            vert[2] += x - 1.05
        return geom

    add("Sling label", "Shadow", drape(tag_mesh), face=True)
    # A small woven mark, without assigning a serial number or rating.
    marks = insignia(-200.26, 0.56, 1.43)
    for m in marks:
        m.apply_transform(tm.transformations.rotation_matrix(pi, [0, 1, 0]))
    add("Sling label mark", "Legend", [drape(m) for m in marks], face=True)


def linear_colors(tree):
    # Trimesh takes byte colors, while glTF PBR factors are linear.
    for mesh in tree["meshes"]:
        for prim in mesh["primitives"]:
            for index in prim["attributes"].values():
                tree["bufferViews"][tree["accessors"][index]["bufferView"]]["target"] = 34962
            tree["bufferViews"][tree["accessors"][prim["indices"]]["bufferView"]]["target"] = 34963
    for material in tree["materials"]:
        rgba = material["pbrMetallicRoughness"]["baseColorFactor"]
        rgb = np.array(rgba[:3])
        rgba[:3] = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4).tolist()


def build():
    global scene
    scene = tm.Scene()
    head()
    wires()
    # From the marked grip face the two outer silver treads face the
    # camera. The near-axial photograph then reads from the -Z end.
    for mesh in scene.geometry.values():
        mesh.apply_scale([-1, 1, -1])
    guide()
    sleeve()
    trigger()
    thumb()
    sling()

    def bounds(prefix):
        return (
            np.array([m.bounds for n, m in scene.geometry.items() if n.startswith(prefix)]) * 1000
        )

    for part, axis, width in [("Lobe", 0, SPAN), ("Axle", 2, HEAD), ("Trigger", 2, 48)]:
        b = bounds(part)
        np.testing.assert_allclose(
            [b[:, 0, axis].min(), b[:, 1, axis].max()], [-width / 2, width / 2], atol=0.005
        )
    for part, length in [("Thumb", EYE), ("Sling", SLING)]:
        np.testing.assert_allclose(-bounds(part)[:, 0, 1].min(), length, atol=0.005)
    scene.export(OUTPUT, include_normals=True, tree_postprocessor=linear_colors)
    print(OUTPUT, OUTPUT.stat().st_size, "bytes")
    print("Bounds in mm", (scene.bounds * 1000).round(3))
    print(
        len(scene.geometry),
        "meshes,",
        sum(len(m.faces) for m in scene.geometry.values()),
        "triangles",
    )


if __name__ == "__main__":
    build()
