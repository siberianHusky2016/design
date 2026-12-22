"""Draw an actual-size, unloaded test for independent Toytem trigger return."""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from shapely.geometry import box

from shared.cams import model as cam
from shared.cams.grip_sheet import INK, RULE, SUB, line, project, shape, text
from shared.cams.paths import TOYTEM

OUT = TOYTEM / "docs/bench-check.pdf"
AXLE = 138
TEAL = "#007166"


def draw_test(ax, x, spec):
    gap, _ = cam.BENCH_GAPS[spec.number]
    stops = cam.contact_positions(spec, (gap, gap))
    parts = cam.build(True, *stops, returns="bands", spec=spec)
    left, right = x - gap / 2, x + gap / 2
    shade = {"Red": "#ac282f", "Orange": "#a14a0d", "Blue": "#1347af"}[spec.accent]
    text(
        ax,
        x,
        179,
        f"#{spec.number}   {spec.accent}     /     {gap} mm gap",
        12,
        shade,
        True,
        "center",
    )
    # Two parallel block faces. The near corners end 26 mm below the axle.
    for edge, side in [(left, -1), (right, 1)]:
        width = 43 - gap / 2
        ax.add_patch(
            Rectangle(
                (edge if side > 0 else edge - width, AXLE - 26), width, 58, fc="#eaf1ee", lw=0
            )
        )
        line(ax, (edge, AXLE - 26), (edge, AXLE + 32), TEAL, 1.25)
        line(ax, (edge, AXLE - 26), (edge + width * side, AXLE - 26), TEAL, 0.75)
        text(
            ax, edge + side * width / 2, AXLE + 15, "BLOCK", 7.6, TEAL, True, "center", rotation=90
        )
    # Draw the front and rear bars in their actual, unequal resting positions.
    view = box(-43, -98, 43, 32)

    def depth(item):
        return item.matrix[2, 3] + item.matrix[2, 2] * item.solid.bounding_box()[5] / 2

    for p in sorted(parts, key=depth):
        cut = project(p).intersection(view)
        if cut.area < 1e-4:
            continue
        if "link" in p.name:
            fill = spec.color
        elif "rubber" in p.name:
            fill = "#c9954c"
        elif p.name.endswith(("inner", "outer", "axle cap")):
            fill = "#ffffff" if p.name.startswith("Front") else "#cedddb"
        else:
            fill = "#bdced1" if p.group == "rear" else "#e6ecee"
        shape(ax, cut, x, AXLE, fill, INK, 0.47)
    for edge, side in [(left, -1), (right, 1)]:
        line(ax, (edge + 3 * side, AXLE), (edge - 2 * side, AXLE), TEAL, 1.05)
    for a, b in [((-2, 0), (2, 0)), ((0, -2), (0, 2))]:
        line(ax, (a[0] + x, AXLE + a[1]), (b[0] + x, AXLE + b[1]), TEAL, 0.8)
    front, rear = np.array(stops) - cam.OPEN
    text(ax, x, 35, f"Front {front:.1f} mm     /     Rear {rear:.1f} mm", 10, shade, True, "center")
    text(ax, x, 29, "Bar travel from fully open", 8.4, SUB, False, "center")


def main():
    fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(0, 210), aspect="equal")
    ax.axis("off")
    text(ax, 9, 199, "Toytem    /    Check the split trigger", 17, INK, True)
    text(ax, 288, 199, "A4    /    ACTUAL SIZE    /    TABLETOP TOY ONLY", 9, TEAL, True, "right")
    text(
        ax,
        9,
        190,
        "Use one column at a time. Align two smooth blocks with the green edges. Use blocks at least 50 mm tall.",
        10,
        SUB,
    )
    line(ax, (9, 185), (288, 185), RULE)
    for x, spec in zip([53.5, 148.5, 243.5], cam.SIZES.values(), strict=True):
        draw_test(ax, x, spec)
    line(ax, (9, 23), (288, 23), RULE)
    text(
        ax,
        9,
        17,
        "Squeeze both bars. Center the axle at the cross. Release the bars. Check that all four lobes touch.",
        9.6,
        INK,
        True,
    )
    text(
        ax,
        9,
        10,
        "Keep the toy unloaded. Squeeze to remove it. Both bars must return fully. Stop if a link catches.",
        9.6,
        SUB,
    )
    line(ax, (237, 11), (287, 11), INK, 1.1)
    for x in (237, 287):
        line(ax, (x, 9), (x, 13), INK, 0.9)
    text(ax, 262, 17, "Verify 50 mm at 100%", 8.8, INK, True, "center")
    fig.savefig(
        OUT,
        metadata={"Title": "Toytem tabletop trigger check", "CreationDate": None, "ModDate": None},
    )


if __name__ == "__main__":
    main()
