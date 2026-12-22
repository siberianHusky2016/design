"""Make the A4 scale check from the same solids as the two toy cam kits."""

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_pdf import FigureCanvasPdf
from matplotlib.figure import Figure
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path as PlotPath
from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from cams.Toytem.src import toytem
from shared.cams import model
from shared.cams.paths import SHARED

OUT = SHARED / "docs/grip-check.pdf"
INK, SUB, RULE = "#192f38", "#405862", "#b7c4c3"
PULL_INK, BAND = "#006c70", "#a76212"
PULL_DASH = (0, (4, 2.25))
FINGER_X, FINGER_R = 30.7, 10
AXLE_Y = 174.5
MM = 25.4


def project(item):
    """Orthographic XY silhouette, including the through holes in this part."""
    if item.name.startswith("Side eye"):
        outline = Polygon()
        for path in item.solid.transform(item.matrix[:3]).project().to_polygons():
            outline = outline.symmetric_difference(Polygon(path))
        return outline
    plane = item.matrix[:2, [0, 1, 3]]
    paths = item.solid.project().transform(plane).to_polygons()
    outline = Polygon()
    for path in paths:
        outline = outline.symmetric_difference(Polygon(path))
    return outline


def text(ax, x, y, words, size, color=INK, bold=False, align="left", **kw):
    ax.text(
        x,
        y,
        words,
        va="center",
        ha=align,
        fontsize=size,
        color=color,
        fontweight="bold" if bold else "normal",
        linespacing=1.32,
        **kw,
    )


def line(ax, a, b, color=INK, lw=0.68, **kw):
    ax.plot(*zip(a, b), color=color, lw=lw, solid_capstyle="butt", **kw)


def shape(ax, geometry, dx, dy, face, edge=INK, weight=0.55, style="-"):
    """Preserve each projected polygon and its interior rings in the vector PDF."""
    pieces = getattr(geometry, "geoms", [geometry])
    paths = []
    for piece in pieces:
        if piece.geom_type != "Polygon" or piece.is_empty:
            continue
        p = orient(piece, sign=1.0)
        for ring in (p.exterior, *p.interiors):
            paths.append(PlotPath(np.asarray(ring.coords) + [dx, dy], closed=True))
    path = PlotPath.make_compound_path(*paths)
    ax.add_patch(PathPatch(path, fc=face, ec=edge, lw=weight, ls=style, joinstyle="round"))


def draw_cam(ax, x, split):
    color, lobe = ("#a14116", "#f8dbc8") if split else ("#244e93", "#cdddf6")
    name = "01    Toytem" if split else "02    Needle"
    text(ax, x, 203.0, name, 12, color, True, "center")
    finger_x = toytem.FINGER_X if split else FINGER_X
    y = AXLE_Y
    poses = []
    for distance in (model.OPEN, model.PULL):
        assembly = model.build(split, distance, returns="bands")
        projected = [(it, project(it)) for it in assembly]
        poses.append(projected)
        # The gauge must clear the lobes, links, stem, band and trigger lips.
        for side in model.SIDES:
            local = Point(side * finger_x, -distance + model.finger_height(split))
            assert min(local.distance(g) for _, g in projected) >= FINGER_R - 0.005
    released, squeezed = poses
    whole = unary_union([g for _, g in released])
    shape(ax, whole, x, y, "#edf1ee")
    # Use front outlines to show the parts that give the projection its shape.
    for suffix, fill in [
        ("cheek", "#e0e7e6"),
        ("Side eye -1", "#c3d1d1"),
        ("Side eye 1", "#c3d1d1"),
        ("inner", lobe),
        ("Broad centre", lobe),
        ("bar", "#dbe4e3"),
        ("Trigger", "#dbe4e3"),
        ("link left", "#fa8c3e" if split else "#bdcccf"),
        ("link right", "#fa8c3e" if split else "#bdcccf"),
        ("outer", lobe),
        ("rubber band", INK if split else "#cf8d2c"),
        ("axle cap", "#ffffff"),
        ("axle button", "#ffffff"),
        ("fixed button", "#ffffff"),
        ("bar button", "#ffffff"),
        ("long left", "#ffffff"),
        ("long right", "#ffffff"),
    ]:
        for obj, geom in released:
            if obj.name in (suffix, "Front " + suffix):
                shape(ax, geom, x, y, fill, BAND if suffix == "rubber band" else INK)
    shape(ax, whole, x, y, "none", weight=0.95)
    if split:
        shape(ax, toytem.marking(False), x, y, INK, edge="none")
        shape(ax, toytem.icon(), x, y - model.OPEN, INK, edge="none")
    else:
        shape(ax, model.lettering(False), x, y, INK, edge="none")
        shape(ax, model.trim(), x, y, color, edge="none")

    # A dashed envelope shows only the parts that change position.
    moving = unary_union([g for item, g in squeezed if item.group != "fixed"])
    for p in getattr(moving, "geoms", [moving]):
        shape(ax, Polygon(p.exterior), x, y, "none", PULL_INK, 1.14, PULL_DASH)

    for direction in (-1, 1):
        cx = x + direction * finger_x
        for idx, d in enumerate((model.OPEN, model.PULL)):
            cy = y - d + model.finger_height(split)
            ink = PULL_INK if idx else INK
            ax.add_patch(
                Circle((cx, cy), FINGER_R, fc="none", ec=ink, lw=0.95, ls=PULL_DASH if idx else "-")
            )
            if idx == 0:
                text(ax, cx, cy, "Ø20", 9, ink, True, "center")
            else:
                line(ax, (cx - 1.4, cy), (cx + 1.4, cy), ink, 1)
                line(ax, (cx, cy - 1.4), (cx, cy + 1.4), ink, 1)

    if split:
        thumb = y + toytem.THUMB_Y
        ax.add_patch(Circle((x, thumb), 15, fc="#f9e8d1", ec=BAND, lw=1.0))
        text(ax, x, thumb + 2.5, "THUMB", 8, INK, True, "center")
        text(ax, x, thumb - 2.5, "Ø30", 9, INK, True, "center")
    else:
        hole = Polygon(model.thumb_core().interiors[0])
        assert np.allclose(np.subtract(hole.bounds[2:], hole.bounds[:2]), [31, 40])
        thumb = y + hole.centroid.y
        text(ax, x, thumb + 2.5, "THUMB", 8, SUB, True, "center")
        text(ax, x, thumb - 2.5, "31 × 40", 9, INK, True, "center")
    # Use the nominal low point of each saddle for the travel arrows.
    top, bottom = y - model.OPEN + 5.4, y - model.PULL + 5.4
    for direction in (-1, 1):
        sx = x + direction * (finger_x + 11.6)
        line(ax, (sx, top - 5.5), (sx, bottom + 3.2), PULL_INK, 1.1)
        ax.fill(
            [sx - 1.2, sx + 1.2, sx],
            [bottom + 4.1, bottom + 4.1, bottom + 1.1],
            edgecolor="none",
            facecolor=PULL_INK,
        )
    tip = (
        "Push up under the bridge. Pull both bars."
        if split
        else "Thumb through the oval. Pull the single bar."
    )
    text(ax, x, 6.2, tip, 8.5, SUB, align="center")


def key(ax):
    x = 208
    text(ax, x, 200, "Hand & band check", 15, INK, True)
    text(ax, x, 191.8, "A4 landscape   /   Actual size   /   All sizes in mm", 8.2, SUB)
    line(ax, (x, 186.7), (288, 186.7), RULE)
    text(ax, x, 180.4, "1    Check the scale", 10.7, INK, True)
    text(
        ax,
        x,
        171.6,
        "Print at 100%. Turn off “Fit to page”.\nMeasure this bar before you try the grip.",
        9.2,
    )
    ax.add_patch(Rectangle((x, 158.4), 50, 2.9, fc=INK, ec="none"))
    for i in (1, 3):
        ax.add_patch(Rectangle((x + i * 10, 158.6), 10, 2.5, fc="white", ec="none"))
    for i in range(6):
        text(ax, x + i * 10, 154.8, str(i * 10), 7.5, SUB, align="center")
    text(ax, x + 55, 159.9, "50 mm", 9, INK, True)
    line(ax, (x, 149), (288, 149), RULE)

    text(ax, x, 142.6, "2    Try the grip", 10.7, INK, True)
    line(ax, (x, 134.6), (x + 10, 134.6), INK, 1.3)
    text(ax, x + 13, 134.6, "Open", 8.8, INK, True)
    line(ax, (x + 35, 134.6), (x + 45, 134.6), PULL_INK, 1.3, ls=PULL_DASH)
    text(ax, x + 48, 134.6, "Fully pulled", 8.8, PULL_INK, True)
    text(
        ax,
        x,
        121.4,
        "Put your thumb at the mark below the\nbridge or in the oval. Rest two fingertips\non the solid 20 mm circles.",
        9.2,
    )
    travel = model.PULL - model.OPEN
    text(
        ax,
        x,
        103.8,
        f"Keep your thumb still. Move your fingertips\n{travel:g} mm down to the dashed circles. Check\nthat you can reach both pads comfortably.",
        9.2,
    )
    text(
        ax,
        x,
        89.6,
        "The outlines show reach only. Check the pad\ndepth and pinch points on the printed toy.",
        8.3,
        SUB,
    )
    line(ax, (x, 82.4), (288, 82.4), RULE)

    text(ax, x, 75.8, "3    Match a relaxed rubber band", 10.7, INK, True)
    text(
        ax,
        x,
        66.7,
        "Lay a loop flat without stretching it. Match\nits outside ends to the two vertical marks.",
        9.2,
    )
    for y, tag, length in [(52, "Toytem    #9", 25.4), (35.5, "Needle    #16", 63.5)]:
        text(ax, x, y + 6, tag, 8.9, INK, True)
        text(ax, 287.5, y + 6, f"{length:g} mm flat", 8.9, BAND, True, "right")
        ax.add_patch(Rectangle((x, y - 0.8), length, 1.6, fc="#edd2a0", ec="none"))
        for pos in (x, x + length):
            line(ax, (pos, y - 2.7), (pos, y + 2.7), INK, 0.95)
    text(
        ax,
        x,
        26.2,
        "Both shaded strips are 1.6 mm wide. Check\nthe width of one strand against the strip.",
        8.3,
        SUB,
    )
    line(ax, (x, 19.3), (288, 19.3), RULE)
    text(ax, x, 13.7, "TABLETOP TOYS ONLY", 9.2, "#943a14", True)
    text(ax, x, 8.7, "Never climb on these cams or load them.", 8.6, "#943a14")


def main():
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "pdf.fonttype": 42,
            "pdf.compression": 9,
            "savefig.bbox": None,
        }
    )
    fig = Figure(figsize=(297 / MM, 210 / MM), facecolor="white")
    FigureCanvasPdf(fig)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(0, 210), frameon=False)
    ax.axis("off")
    for dx in [103, 201]:
        line(ax, (dx, 8), (dx, 202), RULE, 0.62)
    draw_cam(ax, 54, True)
    draw_cam(ax, 152, False)
    key(ax)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        OUT,
        format="pdf",
        metadata={
            "Title": "Pocket cams • 1:1 hand and rubber band check",
            "CreationDate": None,
            "ModDate": None,
        },
    )
    print(OUT)


if __name__ == "__main__":
    main()
