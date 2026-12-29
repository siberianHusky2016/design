"""Compare actual released outer-lobe projections and open spans in millimetres.

Run python -m design.products.blockdiamond.fit.lobe_sizes after exporting
the Study 10 assembly. This is an audit illustration, not a print generator.
"""

import json
from hashlib import sha256
from pathlib import Path

import matplotlib as mpl
import numpy as np
import shapely as sh
import trimesh as tm

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path as MplPath

from design.components.hardware import screw

from .. import model as m
from . import cam

ROOT = Path(__file__).resolve().parents[4]
OUT = cam.OUT / "sizes"
REAL = ROOT / "references/cams/BlackDiamond/Z4-0.3.glb"
B4 = cam.OUT / "open.glb"
CHART = "https://s3-us-west-2.amazonaws.com/catsy.865/M13581_G_Camalot-Z4-IS-WEB.pdf"
AXLES = "https://www.outside.co.uk/products/black-diamond-camalot-z4.html"
COLORS = "https://www.denk-outdoor.de/black-diamond-camalot-z4-5"
INK, BLUE, MUTED = "#132d46", "#1555b4", "#425b72"
BG, RULE, CYAN = "#fbfcfb", "#c7d3dd", "#0b746f"
GOLD, ORANGE, RED = "#f0c42f", "#eb8226", "#cd363d"
SCALE = 7.85


def meshes(path):
    scene = tm.load_scene(path, process=False)
    items = {}
    for name in scene.graph.nodes_geometry:
        tr, key = scene.graph[name]
        items[name] = scene.geometry[key].copy().apply_transform(tr).apply_scale(1000.0)
    return items


def xy_projection(items):
    """Fill actual front and rear faces before union so through holes remain open."""
    tris = np.vstack([part.triangles[:, :, :2] for part in items])
    polygons = sh.polygons(tris)
    filled = sh.union_all(polygons[sh.area(polygons) > 1e-9], grid_size=1e-5)
    poly = filled.buffer(0.00005).buffer(-0.00005).simplify(0.0005)
    assert poly.geom_type == "Polygon" and poly.is_valid
    return poly


def extent(shapes):
    points = np.vstack([s.vertices for s in shapes])
    return np.ptp(points, axis=0)


def width_at_hole(profile, target):
    holes = [
        sh.Polygon(p)
        for p in profile.interiors
        if sh.Polygon(p).contains(sh.Point(target))
    ]
    assert len(holes) == 1
    l, b, r, t = holes[0].bounds
    assert abs((t - b) - (r - l)) < 0.01
    return (r - l + t - b) / 2


def audit():
    ref, model = meshes(REAL), meshes(B4)
    reference_catalog = json.loads((REAL.parent.parent / "commercial.json").read_text())
    digest = sha256(REAL.read_bytes()).hexdigest()
    assert reference_catalog["z4"]["sha256"] == digest
    z4body = ref["Lobe back outer"]
    z4tread = ref["Lobe back outer tread"]
    z4profile = xy_projection([z4body, z4tread])
    lobes = [obj for name, obj in model.items() if name.startswith(("06_", "07_"))]
    [face] = [obj for obj in lobes if obj.bounds[0, 2] > 14 and obj.bounds[1, 0] > 20]
    b4profile = xy_projection([face])
    z4size = extent([z4body, z4tread])[:2]
    b4size = extent([face])[:2]
    for profile, size in [(z4profile, z4size), (b4profile, b4size)]:
        np.testing.assert_allclose(
            np.ptp(np.array(profile.bounds).reshape(2, 2), axis=0), size, atol=0.001
        )
    # Pair span, plate size, axial stack width and axle pitch are distinct.
    z4span = extent([v for k, v in ref.items() if k.startswith("Lobe ")])[0]
    b4span = extent(lobes)[0]
    assert np.isclose(z4span, 22.6, atol=0.001)
    assert abs(b4span - 46.068) < 0.001

    def pitch(xs):
        return xs[xs > 0].max() + xs[xs > 0].min()

    z4pitch = pitch(ref["Axle pins"].vertices[:, 0])
    axes = [
        x.bounds.mean(0)[0] for k, x in model.items() if k.startswith("14_axle_screw")
    ]
    b4pitch = max(axes) - min(axes)
    np.testing.assert_allclose([z4pitch, b4pitch], [5.6, 2 * m.HALF], atol=0.001)
    bushing = next(
        x
        for k, x in model.items()
        if k.startswith("08_inner_bush_") and x.bounds[1, 0] < 0
    )
    bush_bore = width_at_hole(xy_projection([bushing]), [-b4pitch / 2, 0])
    pivot_bore = width_at_hole(b4profile, [-b4pitch / 2, 0])
    np.testing.assert_allclose([bush_bore, pivot_bore], [m.BORE, 6.46], atol=0.001)
    stl = cam.OUT / "stl" / "06_right_x2.stl"
    part = tm.load_mesh(stl)
    np.testing.assert_allclose(part.extents, face.extents, atol=0.001)
    assert part.is_volume
    shrink = z4span / b4span
    assert bush_bore * shrink < screw.THREAD
    data = {
        "scope": "Released screw-side XY projections in mm. One outer lobe includes tread or molded stud. Projected face dimensions are not the open span of the opposing pair.",
        "source_files": {
            str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest()
            for p in (REAL, B4, stl)
        },
        "sources": {
            "full_width_range": CHART + "#page=1",
            "colors": COLORS,
            "axles": AXLES,
        },
        "z4_open_maximum_mm": {".3 Blue": 22.6, ".2 Yellow": 16.3, ".1 Red": 13.8},
        "z4_axles": {".3 Blue": 2, ".2 Yellow": 1, ".1 Red": 1},
        "z4_reference": {
            "node": "Lobe back outer + tread",
            "one_lobe_width_height_mm": z4size.round(4).tolist(),
            "axle_pitch_mm": round(z4pitch, 4),
            "released_span_mm": round(z4span, 4),
        },
        "b4": {
            "node": next(n for n, g in model.items() if g is face),
            "one_lobe_width_height_mm": b4size.round(4).tolist(),
            "axle_pitch_mm": round(b4pitch, 4),
            "released_span_mm": round(b4span, 4),
            "lobe_pivot_bore_mm": round(pivot_bore, 4),
            "screw_bushing_bore_mm": round(bush_bore, 4),
            "screw_major_mm": round(screw.THREAD, 4),
            "finishes": "Blue .3 is the working CAD. Orange .2 and red .1 are future targets. Earlier previews reused the blue geometry.",
        },
        "uniform_scaling": {
            "blue_reference_ratio": round(shrink, 6),
            "resulting_bushing_bore_mm": round(shrink * bush_bore, 4),
            "fixed_screw_major_mm": round(screw.THREAD, 4),
            "conclusion": "A uniformly scaled bushing would not admit the existing #6-32 screw.",
        },
    }
    return data, z4profile, b4profile, xy_projection([z4tread])


def paths(poly):
    g = sh.geometry.polygon.orient(poly, sign=1.0)
    return MplPath.make_compound_path(
        *[
            MplPath(np.array(ring.coords), closed=True)
            for ring in (g.exterior, *g.interiors)
        ]
    )


def render(data, z4, b4, tread):
    W, H = 1200, 811
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(W / 100, H / 100), facecolor=BG)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, W), ylim=(H, 0))
    ax.axis("off")

    def label(x, y, s, size=12, c=INK, bold=False, ha="left", **kwargs):
        ax.text(
            x,
            y,
            s,
            fontsize=size,
            color=c,
            weight="bold" if bold else "normal",
            ha=ha,
            va="center",
            zorder=20,
            **kwargs,
        )

    def line(x, y, x1, y1, c=RULE, width=0.85, ls="-", z=1):
        ax.plot([x, x1], [y, y1], c=c, lw=width, ls=ls, zorder=z, solid_capstyle="butt")

    def dot(x, y, r, fill, c=INK, lw=1, z=6):
        ax.add_patch(Circle((x, y), r, fc=fill, ec=c, lw=lw, zorder=z))

    def draw(g, x, y, c, edge):
        shape = sh.affinity.affine_transform(g, [SCALE, 0, 0, -SCALE, x, y])
        ax.add_patch(PathPatch(paths(shape), fc=c, ec=edge, lw=0.65, zorder=4))

    def dimension(left, right, y, txt):
        line(left, y, right, y, MUTED, 1, z=7)
        for u in (left, right):
            line(u, y - 5, u, y + 5, MUTED, 1, z=7)
        label((left + right) / 2, y + 18, txt, 11, MUTED, False, "center")

    label(30, 33, "One lobe versus the full opening", 21, INK, True)
    label(1170, 36, "BLOCKDIAMOND   /   B4   /   STUDY 10", 11, BLUE, True, "right")
    line(30, 64, 1170, 64)
    label(30, 92, "Single outer lobes", 15, INK, True)
    label(
        732,
        93,
        "Same scale   ·   Axles level   ·   Width × height",
        11,
        MUTED,
        False,
        "right",
    )
    line(774, 80, 774, 484)
    x1, x2, datum = 165, 491, 313
    y = datum
    for i, (key, p, center, title) in enumerate(
        [("z4_reference", z4, x1, "Z4 .3 reference"), ("b4", b4, x2, "B4 .3 design")]
    ):
        d = data[key]
        pitch = d["axle_pitch_mm"]
        w, h = d["one_lobe_width_height_mm"]
        x = (p.bounds[0] + p.bounds[2]) * SCALE / 2 + center
        label(x, 125, title, 12.5, BLUE, True, "center")
        line(
            center + p.bounds[0] * SCALE - 24,
            y,
            center + p.bounds[2] * SCALE + 24,
            y,
            "#869eae",
            0.8,
            (0, (4, 4)),
        )
        draw(p, center, y, BLUE, "#114481")
        if i == 0:
            draw(tread, center, y, "#a1b5c8", "#617e9c")
        for sign in (-1, 1):
            cx = center + sign * pitch * SCALE / 2
            dot(cx, y, 3.1, "#EA8435", BG, 1.3, 7)
            line(cx, y + 5, cx, y + 118, "#637e91", 0.8, (0, (3, 3)), 6)
        dimension(
            center - pitch * SCALE / 2,
            center + pitch * SCALE / 2,
            y + 116,
            f"{pitch:.2f} mm axle pitch",
        )
        label(x, 478, f"{w:.2f} × {h:.2f} mm", 13, INK, True, "center")
    label(798, 92, "Why a uniform shrink fails", 15, INK, True)
    shrink = data["uniform_scaling"]
    label(798, 129, "Matching the blue opening would reduce", 11.7, MUTED)
    label(
        798,
        151,
        f"each part to {100 * shrink['blue_reference_ratio']:.1f}% of its current size.",
        11.7,
        MUTED,
    )
    label(798, 192, "Screw bore in the printed bushing", 12, INK, True)
    label(
        798,
        218,
        f"Ø{data['b4']['screw_bushing_bore_mm']:.2f} mm  →  Ø{shrink['resulting_bushing_bore_mm']:.2f} mm",
        15,
        BLUE,
        True,
    )
    for cx, dia, t in [
        (881, shrink["resulting_bushing_bore_mm"], "Scaled bore"),
        (1080, screw.THREAD, "#6-32 screw"),
    ]:
        radius = dia * 16.5
        if cx == 881:
            dot(cx, 319, 7 * shrink["blue_reference_ratio"] * 16.5, "#cfdeeb", BLUE)
            dot(cx, 319, radius, BG, BLUE)
        else:
            dot(cx, 319, radius, "#8095a8", "#344c60")
        label(cx, 401, t, 11.6, INK, True, "center")
        label(
            cx,
            426,
            f"Ø{dia:.2f} mm" if cx == 881 else f"Ø{dia:.4f} mm",
            12,
            INK,
            False,
            "center",
        )
    label(984, 318, "<", 24, MUTED, True, "center")
    label(798, 472, "Hardware detail at a larger common scale.", 10.8, MUTED)
    line(30, 501, 1170, 501)
    label(30, 530, "Full opening across opposing lobes", 15, INK, True)
    label(1170, 532, "Maximum width   /   mm", 11, MUTED, False, "right")
    x0 = 240
    unit = 12.15
    for t in range(0, 51, 10):
        x = x0 + t * unit
        label(x, 570, str(t), 10, MUTED, False, "center")
        line(x, 582, x, 723, RULE, 0.8)
    label(936, 570, "Axles", 10, MUTED, True, "center")
    label(991, 570, "B4 status", 10, MUTED, True)
    rows = [
        ("B4 .3   Blue", data["b4"]["released_span_mm"], BLUE, 2, "Working CAD"),
        ("Z4 .3   Blue", 22.6, "#367ac4", 2, "Reference target"),
        ("Z4 .2   Yellow", 16.3, GOLD, 1, "Orange · future .2"),
        ("Z4 .1   Red", 13.8, RED, 1, "Red · future .1"),
    ]
    for j, (name, value, color, n, note) in enumerate(rows):
        y = 598 + j * 37
        label(30, y, name, 12, INK, True)
        ax.add_patch(
            Rectangle((x0, y - 10), value * unit, 20, fc=color, ec="none", zorder=4)
        )
        label(
            x0 + value * unit + 10,
            y,
            f"{value:.2f}" if j == 0 else f"{value:.1f}",
            12,
            INK,
            True,
        )
        label(936, y, str(n), 12, INK, False, "center")
        if j >= 2:
            dot(997, y, 5, ORANGE if j == 2 else RED, "none")
        label(1011 if j >= 2 else 991, y, note, 11.4, MUTED)
    label(
        30,
        748,
        "Only Blue .3 has a B4 mechanism. Earlier orange and red previews reused the blue head. Orange stands in for yellow.",
        11,
        INK,
    )
    line(30, 769, 1170, 769)
    label(
        30,
        789,
        "Sources   /   Black Diamond Z4 instructions, p. 1, table A    ·    Released .3 meshes    ·    #6-32 hardware model",
        10.2,
        MUTED,
        url=CHART,
    )
    label(1170, 789, "Souvenir only", 10.3, BLUE, True, "right")
    # Keep the actual profiles clear of the titles after changing sizes.
    assert datum - b4.bounds[3] * SCALE > 149 and datum - b4.bounds[1] * SCALE < 417
    fig.canvas.draw()
    boxes = [t.get_window_extent() for t in ax.texts]
    for i, b in enumerate(boxes):
        assert b.x0 > 0 and b.y0 > 0 and b.x1 < W and b.y1 < H, ax.texts[i].get_text()
        for j, prior in enumerate(boxes[:i]):
            assert not b.overlaps(prior), (
                ax.texts[i].get_text(),
                ax.texts[j].get_text(),
            )
    for ext in ("png", "pdf"):
        fig.savefig(
            OUT / f"lobes.{ext}",
            dpi=165,
            metadata={"Title": "B4 lobe sizes and full expansion"}
            if ext == "pdf"
            else None,
        )
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    result = audit()
    render(*result)
    (OUT / "measurements.json").write_text(json.dumps(result[0], indent=2) + "\n")
    print(json.dumps(result[0], indent=2))


if __name__ == "__main__":
    main()
