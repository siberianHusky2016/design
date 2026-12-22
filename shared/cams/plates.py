"""Generate the numbered build plate maps and pin sections in the assembly guide."""

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
from shapely import affinity as af
from shapely.geometry import Polygon, box

from shared.cams import model as m
from shared.cams.export_kits import pack, toytem_plates
from shared.cams.grip_sheet import INK, RULE, SUB, line, shape, text
from shared.cams.paths import SHARED

OUTPUT = SHARED / "docs/parts.pdf"
TEAL, RUST, BLUE = "#016759", "#ac451b", "#2456aa"


def page(title, sub, n):
    fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(0, 210), aspect="equal")
    ax.axis("off")
    text(ax, 10, 198, title, 18, INK, True)
    text(
        ax,
        287,
        198,
        "TOYTEM + NEEDLE   /   DEMO ONLY      " + str(n) + " / 4",
        9,
        TEAL,
        True,
        "right",
    )
    text(ax, 10, 187, sub, 10, SUB)
    line(ax, (10, 181), (287, 181), RULE)
    return fig, ax


def plate(pdf, split):
    name = "Toytem" if split else "Needle"
    parts = m.build(split)
    fig, ax = page(
        name + "   /   " + str(len(parts)) + " printed parts",
        "Top view of the supplied plate. Keep the original layout. Numbers match the assembly viewer. Heights include all pegs.",
        2 if split else 3,
    )
    bodies = pack(parts)
    x0, y0, scale = 9, 9, 0.65
    ax.add_patch(Rectangle((x0, y0), 256 * scale, 256 * scale, fc="#f2f5f4", ec=RULE, lw=1))
    ax.add_patch(Rectangle((x0, y0), 18 * scale, 28 * scale, fc="#d8dddd", ec=RULE, lw=0.35))
    text(ax, x0 + 128 * scale, 5, "FRONT EDGE OF THE 256 mm BED", 7, SUB, True, "center")
    draw_parts(ax, parts, bodies, x0, y0, scale)
    part_key(ax, parts, bodies, split)
    pdf.savefig(fig)


def draw_parts(ax, parts, bodies, x0, y0, scale, filament=None):
    by_name = {p.name: (i, p) for i, p in enumerate(parts, 1)}
    for key, mesh in bodies:
        i, part = by_name[key]
        geom = Polygon()
        for path in part.solid.project().to_polygons():
            geom = geom.symmetric_difference(Polygon(path))
        if np.linalg.det(part.matrix[:3, :3]) < 0:
            geom = af.scale(geom, xfact=-1, origin=(0, 0))
        if abs((geom.bounds[2] - geom.bounds[0]) - mesh.extents[0]) > 0.02:
            geom = af.rotate(geom, 90, origin=(0, 0))
        x, y = mesh.bounds.mean(axis=0)[:2]
        u, v = geom.bounds[:2]
        geom = af.translate(geom, x - u - mesh.extents[0] / 2, y - v - mesh.extents[1] / 2)
        color = RUST if key.startswith("Front") else TEAL if key.startswith("Rear") else BLUE
        fill = {RUST: "#f9ddca", TEAL: "#cae8e2", BLUE: "#d6e0f5"}[color]
        if filament:
            color, fill = filament
        shape(
            ax,
            af.scale(geom, scale, scale, origin=(0, 0)),
            x0,
            y0,
            fill,
            color,
            0.6,
        )
        px, py = x0 + x * scale, y0 + y * scale
        ax.add_patch(Circle((px, py), 2.48, fc=color, ec="white", lw=0.48))
        text(ax, px, py, str(i), 6.9, "white", True, "center")


def part_key(ax, parts, bodies, split):
    text(ax, 181, 172, "Front", 8, RUST, True)
    text(ax, 197, 172, "Rear", 8, TEAL, True)
    text(ax, 213, 172, "Part", 8, INK, True)
    text(ax, 287, 172, "Height (mm)", 8, INK, True, "right")
    indices = {p.name: j for j, p in enumerate(parts, 1)}
    row = 0
    for i, (part, (key, mesh)) in enumerate(zip(parts, bodies), 1):
        if key.startswith("Rear "):
            continue
        paired = key.startswith("Front ")
        other = indices["Rear " + key[6:]] if paired else None
        y = 164 - (5.9 if split else 6.7) * row
        line(ax, (181, y + 3.5), (287, y + 3.5), RULE, 0.37)
        text(ax, 181, y, str(i), 9, RUST if paired else BLUE, True)
        if paired:
            text(ax, 197, y, str(other), 9, TEAL, True)
        label = (
            key.removeprefix("Front ").replace("pad -1", "left pad").replace("pad 1", "right pad")
        )
        text(ax, 213, y, label, 9)
        text(ax, 287, y, f"{mesh.extents[2]:.1f}", 9, INK, False, "right")
        row += 1
    text(
        ax,
        181,
        18,
        "Use page 1 to find each filament." if split else "Blue numbers identify shared parts.",
        8.6,
        BLUE,
        True,
    )
    text(ax, 181, 11, "Keep left and right as seen from the front.", 8.5, SUB)


def colors(pdf):
    fig, ax = page(
        "Toytem    /    Three single-color plates",
        "Print each plate once. Match these numbers to the names on page 2 and in the 3D viewer. All views face the front edge of the bed.",
        1,
    )
    parts = m.build(True)
    black, white, accent = toytem_plates()
    # The two smaller plates use close-ups of their occupied bed areas.
    text(ax, 10, 174, "01   Black    /    33 pieces", 11, INK, True)
    ax.add_patch(Rectangle((10, 9), 153.6, 157, fc="#f0f2f0", ec=RULE, lw=0.65))
    draw_parts(ax, parts, black[2], 10, 10, 0.60, (INK, "#aebdc0"))
    text(ax, 174, 174, "02   White    /    6 pieces", 11, INK, True)
    text(ax, 174, 166, "Four lobes and the two axle caps", 9, SUB)
    ax.add_patch(Rectangle((174, 137), 113, 23, fc="#e4e8e8", ec=RULE, lw=0.65))
    draw_parts(ax, parts, white[2], 230.5 - 128 * 0.53, 148.5 - 128 * 0.53, 0.53, (INK, "#ffffff"))
    text(ax, 174, 126, "03   Orange    /    4 pieces", 11, RUST, True)
    text(ax, 174, 118, "For a red or blue cam, change only this plate.", 9, SUB)
    ax.add_patch(Rectangle((174, 16), 113, 96, fc="#f6f3ee", ec=RULE, lw=0.65))
    draw_parts(ax, parts, accent[2], 230.5 - 128 * 0.93, 64 - 128 * 0.93, 0.93, (RUST, "#ffad67"))
    text(ax, 174, 10, "Bands and ribbon are separate supplies.", 8.4, SUB)
    pdf.savefig(fig)


def section(ax, parts, xy, center, scale, region):
    """Cut a vertical section through a joint. Left to right is back to front."""
    x, y = xy
    cx, cy = center
    # Permute to ZX so the section includes the physical curved edges,
    # rather than the conservative collision envelope used in verify.py.
    plane = np.array([[0, 0, 1, 0], [1, 0, 0, -x], [0, 1, 0, -y], [0, 0, 0, 1.0]])
    for p in parts:
        cut = p.solid.transform((plane @ p.matrix)[:3]).slice(0.0)
        if cut.is_empty():
            continue
        section_shape = Polygon()
        for loop in cut.to_polygons():
            section_shape = section_shape.symmetric_difference(Polygon(loop))
        section_shape = section_shape.intersection(box(-40, -region, 40, region))
        if section_shape.area > 0.0001:
            shape(
                ax,
                af.scale(section_shape, scale, scale, origin=(0, 0)),
                cx,
                cy,
                {"#171819": "#82979e", "#F7F7F2": "#edf1f2"}.get(p.color, p.color),
                INK,
                0.42,
            )


def joints(pdf):
    fig, ax = page(
        "Joint sections   /   Keep the pivots free",
        "Side views through the pin centers. Rear is left. Front is right. The sketches show the actual printed profiles at different scales.",
        4,
    )
    split = m.build(True)
    needle = m.build(False)
    px, py = m.crank(m.A0)
    # Local slices show only the joint of interest.
    for x, y, title, parts, xy, zoom, z0, scope, notes in [
        (
            10,
            172,
            "01   Short pin at the lobe",
            [
                p
                for p in split
                if p.name in ("Front outer", "Front link right", "Front short right")
            ],
            (px, py),
            5.0,
            17.6,
            5.55,
            [
                "The head sits inside the recess in the link.",
                "Glue only the 3 mm peg inside the lobe.",
            ],
        ),
        (
            153,
            172,
            "02   Long pin at the bar",
            [p for p in split if p.name in ("Front bar", "Front link right", "Front long right")],
            (m.EYE_X, -64),
            5.0,
            12.0,
            5.55,
            [
                "The flat link eye faces the pin head.",
                "Keep glue off the 5 mm journal and shoulder.",
            ],
        ),
        (
            10,
            87,
            "03   Toytem upper guides",
            split,
            (0, -64),
            3.3,
            0.0,
            6.2,
            [
                "The two guide heads sit inside the central cavity.",
                "Each long peg enters a separate hollow button.",
            ],
        ),
        (
            153,
            87,
            "04   Needle upper guide",
            needle,
            (0, -64),
            2.55,
            0.0,
            6.2,
            [
                "One hollow runner crosses both cheeks and the bar.",
                "The long buttons pass through the 7.6 mm seats.",
            ],
        ),
    ]:
        text(ax, x, y, title, 11.5, TEAL, True)
        section(ax, parts, xy, (x + 65 - z0 * zoom, y - 35), zoom, scope)
        for j, words in enumerate(notes):
            text(ax, x, y - 67 - j * 5.3, words, 9, SUB)
    pdf.savefig(fig)


if __name__ == "__main__":
    with PdfPages(
        OUTPUT,
        metadata={"CreationDate": None, "ModDate": None, "Title": "Mildcountry toy cam parts"},
    ) as pdf:
        colors(pdf)
        plate(pdf, True)
        plate(pdf, False)
        joints(pdf)
