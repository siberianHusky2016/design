"""Optional orange desk model with a rolled rim and contoured handle.

The D014BA01 orange face and the D014BA02 study inform the contours.
The blocked channel, clip bore, pivot seats and motion limits retain the V3
geometry. All dimensions are millimetres. For display only.

Run python -m design.products.grigri.formed to check and export the kit.
"""

from dataclasses import replace
from functools import lru_cache

import numpy as np
from shapely import LineString, Polygon, box
from shapely.affinity import translate

from design.core.geometry import mesh_of, prism, turn
from design.products.toytem.parts.geometry import loft, smooth

from . import markings
from . import model as m
from .reference import LIP_X, _cut


def _ease(t):
    v = np.clip(t, 0, 1)
    return v * v * (3 - 2 * v)


def _ramp(stations, bottom):
    """Extrude a YZ elevation across the full plate width."""
    path = [(stations[0][0], bottom), *stations, (stations[-1][0], bottom)]
    return prism(Polygon([(-z, y) for y, z in path]), 65).rotate((0, 90, 0))


def _curl():
    # The rolled return broadens at the lower end. Its narrow cross-section
    # flattens into the nose. The inside bevel supports the crown as it prints.
    rings = []
    for y in np.linspace(14.5, 94.25, 130):
        f = _ease((94.25 - y) / 18)
        x = LIP_X(y)
        height = 0.05 + 11.15 * f
        width = 2.13 * _ease((39 - y) / 6) * _ease((y - 14.5) / 2.7)
        # Follow the left contour of the V3 bed face at each station.
        edge = (LineString([(-1, y), (61, y)]) & m.PLATE).bounds[0]
        left = edge + 0.20
        right = max(x + width + 0.37, left + 1.05)
        section = [
            (0, -0.96),
            (0.03, 0.04),
            (0.05, 0.21),
            (0.055, 0.54),
            (0.075, 0.65),
            (0.117, 0.74),
            (0.185, 0.819),
            (0.29, 0.888),
            (0.42, 0.941),
            (0.565, 0.978),
            (0.72, 0.996),
            (0.845, 1),
            (0.93, 0.99),
            (0.982, 0.966),
            (1, 0.927),
            (1, 0.865),
            (0.976, 0.818),
            (0.915, 0.777),
            (0.83, 0.738),
            (0.71, 0.68),
            (0.595, 0.609),
            (0.525, 0.533),
            (0.47, 0.44),
            (0.46, 0.24),
            (0.47, 0.145),
            (0.50, 0.091),
            (0.57, 0.046),
            (0.69, 0.016),
            (0.8, -0.01),
            (0.82, -0.96),
        ]
        # X,-Z sections in ascending Y become a right-handed XYZ loft.
        rings.append(
            [
                (left + (right - left) * a, -(32.8 + (height * b if b >= 0 else b)), y)
                for a, b in section
            ]
        )
    return loft(rings).rotate((-90, 0, 0))


def _bridge():
    # Shear the smooth entry and exit ramps in plan. The word and both
    # transitions in the rope engraving follow the same 21-degree diagonal.
    ys = np.linspace(40, 72.2, 83)
    h = 32.79 + 5.41 * _ease((ys - 40) / 8.4) * _ease((72.2 - ys) / 8.5)
    ramp = _ramp(list(zip(ys, h)), 32.0).transform(
        [[1, 0, 0, 0], [0.39, 1, 0, -0.39 * 37], [0, 0, 1, 0]]
    )
    left = _cut(ys)
    land = Polygon([*zip(left, ys), (34, 81), (64, 81), (64, 37), (36.9, 37)])
    # Extend the raised area to the outside edge in one sweep.
    top = m.slab(land & m.PLATE.buffer(-0.14), 32, 38.2, 0.90)
    return top ^ ramp


def _collar():
    # A broad shallow fillet flows into the face like a drawn sheet.
    sections = []
    xy = np.array(m.EYE.exterior.coords)[:-1]
    if not m.EYE.exterior.is_ccw:
        xy = xy[::-1]
    tangent = np.roll(xy, -1, axis=0) - np.roll(xy, 1, axis=0)
    normal = tangent[:, ::-1] * [1, -1] / np.linalg.norm(tangent, axis=1)[:, None]
    for z, d in [
        (32.2, 4.65),
        (32.8, 4.5),
        (32.86, 3.98),
        (33.00, 3.53),
        (33.29, 3.07),
        (33.91, 2.50),
        (34.35, 2.08),
        (34.65, 1.67),
        (34.8, 1.27),
    ]:
        # The common eye has a smooth convex outline. Offset each vertex
        # along its normal to keep the loft correspondence across all rings.
        sections.append(np.c_[xy + d * normal, np.full(len(xy), z)])
    return loft(sections)


# The red-orange face has a longer, curved opening above the emblem.
# The lower window remains wide enough to see the full six-letter inlay.
WINDOW = m.outline(
    [
        (15.55, 40),
        (14.9, 46),
        (15.32, 52),
        (16.45, 58.3),
        (18.2, 63.2),
        (19.75, 64.15),
        (21.53, 63.56),
        (21.88, 61.73),
        (20.6, 56.4),
        (20.6, 52.3),
        (22.16, 49.44),
        (24.9, 46.75),
        (24.85, 42),
        (23.4, 37.35),
        (20.34, 36.7),
        (16.98, 37.47),
    ],
    144,
)


def face_art():
    # Drop the hand clear of the larger printed pivot. Move the two upper
    # rope strokes with the hand, keeping the lower stroke beside the name.
    upper = box(0, 60, 60, 95)
    drawing = markings.plate("reference")
    lines = (drawing - upper) | translate(drawing & upper, yoff=-1.20)
    return lines.buffer(0.10).simplify(0.009) | markings.bridge()


def cover():
    shell = m.slab(m.PLATE, 29.2, 32.8, 0.52, 0.6)
    shell += _curl() + _bridge() + _collar()
    shell -= m.eye_tool(29.2, 34.8)
    # The narrow reveal separates the bridge from the cam slot. End the
    # opening at its left edge so no part of the new ramp starts in air.
    ys = np.linspace(39.9, 72.1, 80)
    line = LineString(np.c_[_cut(ys), ys])
    cut = Polygon([*line.coords, (5, 72.1), (5, 39.9)])
    opening = LineString([m.C, (39, 55)]).buffer(4.58, quad_segs=32) & cut
    shell -= m.slab(opening | WINDOW, 28, 39)
    shell -= m.slab(line.buffer(0.25), 32.15, 39)
    shell -= m.cylinder((29, 94.85), 3.48, 32.2, 34)
    # The slimmer return makes room for the original pictogram proportions.
    # Use wider strokes for the 0.4 mm nozzle and retain the print-sized type.
    art = face_art()
    stencil = m.slab(art, 32.18, 45)
    shell -= stencil - shell.translate((0, 0, -0.60))
    shell -= m.cylinder(m.P, 9.7, 28, 36)
    return shell - m.slab(m.arc_slot(m.P, 9.25, -180, -180 + m.SWING, 3.2), 28.9, 31.4)


def handle():
    # Keep the entire heel clear for the return spiral, stop and hub.
    # The contoured grip stays below the end of the 25 mm cover screw.
    outline = (m.GRIP.buffer(-0.44) & box(-2, 39, 43, 106)).buffer(-1.64).buffer(1.64)
    ys = np.linspace(39, 49, 25)
    ramp = _ramp([*zip(ys, 4.24 + 5.36 * _ease((ys - 39) / 10)), (106, 9.6)], 3.95)
    pad = m.slab(outline, 4, 9.6, 1.0) ^ ramp
    well = LineString(
        smooth(
            [(6.9, 46), (6.4, 53), (9.6, 67), (16.7, 81), (24.8, 91.2), (31.0, 97.0)]
        )
    ).buffer(2.50)
    pad -= m.slab(well, 7.8, 10, foot=0.78)
    return m.handle() + pad


def cam_plan():
    # Continue the visible white casting around the lower stop. The extension
    # is on the face of the cam, outside the axial range of the handle pin.
    heel = m.outline(
        [
            (2.5, 29),
            (3.2, 20),
            (4.5, 10.3),
            (7.4, 5.2),
            (11, 3.64),
            (17.3, 3.9),
            (21.9, 6.7),
            (24.4, 11.5),
            (26.8, 21.8),
            (25.2, 26),
            (17, 32),
            (9, 34),
        ]
    )
    return (m.CAM | heel).buffer(2.6).buffer(-2.6)


def cam():
    return m.cam(cam_plan())


def washer(p, z, top):
    """Round the retainer up to the button head. Keep the original screw seat."""
    # The 12 mm skirt overlaps the 9.7 mm moving bore by 1.15 mm.
    # Above the seat the Ø6.4 recess leaves 0.35 mm around a Ø5.7 head.
    section = [
        (1.775, z),
        (6.0, z),
        (6.0, z + 0.45),
        (5.96, z + 0.65),
        (5.80, z + 0.86),
        (5.54, z + 1.00),
        (5.26, z + 1.07),
        (5.16, z + 1.18),
        (5.10, top + 0.42),
        (5.03, top + 0.70),
        (4.88, top + 0.95),
        (4.64, top + 1.15),
        (4.35, top + 1.29),
        (3.96, top + 1.37),
        (3.54, top + 1.4),
        (3.20, top + 1.4),
        (3.20, top),
        (1.775, top),
    ]
    return turn(section).translate((*p, 0))


@lru_cache(None)
def kit():
    """Substitute the visible parts only. Reuse V3 fasteners and returns."""
    updates = {
        2: handle(),
        6: cam(),
        7: washer(m.C, 25.6, 27),
        8: cover(),
        9: washer(m.P, 33.2, 35.2),
    }
    colors = {1: "#141414", 2: "#141414", 5: "#ff9016", 8: "#ff9016"}
    return [
        replace(p, body=updates.get(i, p.body), color=colors.get(i, "#ffffff"))
        for i, p in enumerate(m.kit(), 1)
    ]


def export():
    """Export a single-material STL for each part in its bed orientation.

    The two-material project places a black PETG inlay in the cam recess.
    Its meshes share one local origin, unlike the standalone STL parts.
    """
    from design.components.printing import bambu
    from design.core.viewer import ROOT

    from . import check, clip, printing, spring

    parts = kit()
    check.cam_text(parts, WINDOW)
    clip.check(parts)
    check.stroke(parts)
    out = ROOT / "build/grigri/formed"
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for part in [*parts, m.guide_pin()]:
        body = spring.printable() if part.group == "spring" else part.body
        if part.flip:
            body = body.rotate((180, 0, 0))
        files[part.name + ".stl"] = printing.stl(mesh_of(body))
    bambu.archive(out / "Formed-STL.zip", files)
    cam_part = parts[5]
    letters = m.cam_letters()
    solids = [
        (p.name, mesh_of(p.body.rotate((180, 0, 0)))) for p in (cam_part, letters)
    ]
    printing.color_part(
        out / "06 Cam-PRETZL-Formed.3mf",
        mesh_of((cam_part.body + letters.body).rotate((180, 0, 0))),
        solids,
        [cam_part.color, parts[0].color, parts[7].color],
        "Formed desk cam",
        "White and black PETG. Keep the two volumes together. For display only.",
    )


if __name__ == "__main__":
    export()
