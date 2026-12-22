"""Draw the three numbered Toytem plate maps and an actual-size sorting guide."""

from dataclasses import replace

import matplotlib as mpl
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
from shapely import affinity as af

from shared.cams import model as m
from shared.cams.export_kits import toytem_plates
from shared.cams.grip_sheet import INK, MM, RULE, SUB, line, project, shape, text
from shared.cams.paths import TOYTEM
from shared.cams.plates import draw_parts

OUTPUT = TOYTEM / "docs/numbered.pdf"
# Keep the white part labels legible even on the light orange filament.
PALETTES = {
    "Black": (INK, "#b6c5c9"),
    "White": (INK, "white"),
    "Red": ("#aa2630", "#f8b8b9"),
    "Orange": ("#ab480a", "#ffc493"),
    "Blue": ("#1b50a7", "#b4cef7"),
}


def page(title, subtitle, number):
    fig = Figure(figsize=(297 / MM, 210 / MM))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(0, 210), aspect="equal")
    ax.axis("off")
    text(ax, 10, 198, title, 18, INK, True)
    text(ax, 10, 188, subtitle, 9.8, SUB)
    line(ax, (10, 182), (287, 182), RULE)
    line(ax, (10, 14), (287, 14), RULE)
    text(ax, 268, 8, "TABLETOP TOY ONLY", 8.6, "#923917", True, "right")
    text(ax, 287, 8, f"{number} / 4", 8.6, INK, True, "right")
    return fig, ax


def plate_map(ax, parts, plate, x, y, width, height, scale):
    label, _, bodies = plate
    key = label.split()[1]
    edge, fill = PALETTES[key]
    text(ax, x, y + height + 7.5, label + ".stl", 11.8, edge, True)
    text(ax, x + width, y + height + 7.5, f"{len(bodies)} parts", 9, SUB, True, "right")
    ax.add_patch(Rectangle((x, y), width, height, fc="#eef2f2", ec=RULE, lw=0.6))
    if key == "Black":
        ax.add_patch(Rectangle((x, y), 18 * scale, 28 * scale, fc="#d6dfdf", ec=RULE, lw=0.4))

    # All three jobs center on the same 256 mm bed. Crop the two smaller jobs.
    x0, y0 = x + width / 2 - 128 * scale, y + height / 2 - 128 * scale
    for _, mesh in bodies:
        for px, py, _ in mesh.bounds:
            assert x < x0 + px * scale < x + width and y < y0 + py * scale < y + height
    draw_parts(ax, parts, bodies, x0, y0, scale, (edge, fill))


def kit(pdf, spec):
    # The viewer assigns numbers from the build order before adding the bands.
    parts = m.build(True, spec=spec)
    black, white, links = toytem_plates(spec)
    names = [name for _, _, group in (black, white, links) for name, _ in group]
    assert len(parts) == len(names) == len(set(names)) == 43
    assert set(names) == {p.name for p in parts}
    fig, ax = page(
        f"Toytem #{spec.number}   /   {spec.accent}",
        "Print each plate once. Keep the three plates together. The part numbers match the assembly viewer.",
        spec.number,
    )
    ax.add_patch(Circle((210, 198), 2.8, fc=spec.color, ec="none"))
    text(ax, 216, 198, f"Toytem {spec.number}.3mf", 11, INK, True)
    text(ax, 287, 198, "43 parts", 11, INK, True, "right")
    plate_map(ax, parts, black, 10, 18, 148, 148, 148 / 256)
    plate_map(ax, parts, white, 168, 132, 119, 34, 0.53)
    text(ax, 168, 126, "Front lobes  7, 14", 8.7, SUB)
    text(ax, 211, 126, "Rear lobes  26, 33", 8.7, SUB)
    text(ax, 287, 126, "Caps  4, 23", 8.7, SUB, align="right")
    line(ax, (168, 120), (287, 120), RULE)
    plate_map(ax, parts, links, 168, 18, 60, 87, 0.88)
    text(ax, 236, 112.5, "Size check", 11.8, INK, True)
    for y, title, dim, how in [
        (100, "Trigger travel", f"{spec.travel:g} mm", "From open to fully pulled"),
        (70, "Cheeks  3, 22", f"{spec.travel + 22:g} mm", "Slot length, end to end"),
        (
            40,
            "Links  16, 19, 35, 38",
            f"{m.link_pitch(spec):.2f} mm",
            "Hole center to hole center",
        ),
    ]:
        text(ax, 236, y, title, 9.2, SUB, True)
        text(ax, 236, y - 8, dim, 14, INK, True)
        text(ax, 236, y - 15, how, 8.5, SUB)
    text(
        ax,
        10,
        8,
        "The bed front is at the bottom. Plate views use different scales. Use page 4 to sort loose parts.",
        8.6,
        SUB,
    )
    pdf.savefig(fig)


def sorting_guide(pdf):
    fig, ax = page(
        "Sort loose parts at actual size",
        "Print A4 landscape at 100%. Check the ruler. Measure the slot end to end and the link between hole centers.",
        4,
    )
    ax.add_patch(Rectangle((237, 198), 50, 2.8, fc=INK, ec="none"))
    for i in (1, 3):
        ax.add_patch(Rectangle((237 + i * 10, 198.2), 10, 2.4, fc="white", ec="none"))
    for i in range(6):
        text(ax, 237 + i * 10, 194.5, str(i * 10), 7.6, SUB, align="center")
    text(ax, 233, 199.4, "50 mm", 9, INK, True, "right")
    text(ax, 10, 176, "Size", 9, INK, True)
    text(ax, 55, 176, "Cheeks  3, 22     /     Links  16, 19, 35, 38", 9, INK, True)
    text(ax, 254, 176, "Front outer lobe  14", 9, INK, True, "center")
    for y in (171, 119, 67):
        line(ax, (10, y), (287, y), RULE, 0.5)
    for spec, y in zip(m.SIZES.values(), (145, 93, 41), strict=True):
        edge, fill = PALETTES[spec.accent]
        pitch = m.link_pitch(spec)
        slot = spec.travel + 22
        text(ax, 10, y + 15, f"#{spec.number}   {spec.accent}", 12.4, edge, True)
        for i, (name, length) in enumerate(
            [
                ("Travel", f"{spec.travel:g}"),
                ("Slot", f"{slot:g}"),
                ("Link", f"{pitch:.2f}"),
            ]
        ):
            text(ax, 10, y + 4 - i * 8, name, 8.7, SUB)
            text(ax, 48, y + 4 - i * 8, length + " mm", 8.7, INK, True, "right")

        # The loose parts are unposed. Rotate the long profiles flat on the sheet.
        parts = {p.name: p for p in m.build(True, spec=spec)}
        cheek, link, lobe = [
            project(replace(parts[key], matrix=m.pose()))
            for key in ("Front cheek", "Front link right", "Front outer")
        ]
        cheek = af.rotate(cheek, 90, origin=(0, 0))
        link = af.rotate(link, -90, origin=(0, 0))
        shape(ax, cheek, 64, y + 3, "#e1e9e9")
        shape(ax, link, 64, y - 16.5, fill, edge)
        shape(ax, lobe, 244, y - 8, "#f2f5f5")
        # Mark the link eyes and the two ends of the long through slot.
        for x in (64, 64 + pitch):
            line(ax, (x - 1.5, y - 16.5), (x + 1.5, y - 16.5), edge)
            line(ax, (x, y - 18), (x, y - 15), edge)
        start, _, end, _ = max((ring.bounds for ring in cheek.interiors), key=lambda b: b[2] - b[0])
        assert abs(end - start - slot) < 0.01
        for x in (64 + start, 64 + end):
            line(ax, (x, y - 1.5), (x, y + 7.5), edge, 0.85)

    text(
        ax,
        10,
        8,
        "Lay each loose part over its outline. Align the holes and slot ends. Keep the sizes separate.",
        8.6,
        SUB,
    )
    pdf.savefig(fig)


if __name__ == "__main__":
    mpl.rcParams.update({"pdf.fonttype": 42, "pdf.compression": 9, "savefig.bbox": None})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(
        OUTPUT,
        metadata={
            "Title": "Toytem numbered kits and sorting templates",
            "CreationDate": None,
            "ModDate": None,
        },
    ) as pdf:
        for spec in m.SIZES.values():
            kit(pdf, spec)
        sorting_guide(pdf)
