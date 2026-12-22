"""Generate an A4 return diagram and a life-size cord setup sheet."""

from pathlib import Path

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
from shapely import affinity as af

from cams.MildcountryV2.src import model as m
from shared.cams.grip_sheet import INK, RULE, SUB, line, shape, text

OUT = Path(__file__).resolve().parents[1] / "docs" / "cord-setup.pdf"
BLUE = "#15589B"
TEAL = "#086858"
BAND = "#B44815"
GOLD = "#F7C764"


def page(title, sub, n):
    fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 297), ylim=(0, 210), aspect="equal")
    ax.axis("off")
    text(ax, 11, 196, title, 17.5, INK, True)
    text(ax, 286, 196, f"MILDCOUNTRY V2    /    {n} of 2", 9, TEAL, True, "right")
    text(ax, 11, 186, sub, 10, SUB)
    line(ax, (11, 179), (286, 179), RULE)
    line(ax, (11, 14), (286, 14), RULE)
    text(
        ax,
        11,
        9,
        "Tabletop prototype only   /   Never climb or support weight with this toy.",
        9,
        INK,
        True,
    )
    text(ax, 286, 9, "Dimensions in millimetres", 8.5, SUB, False, "right")
    return fig, ax


def profile(spec, h, angle=0, scale=1):
    arc = af.rotate(m.outline(spec), -angle, origin=(0, 0))
    return af.scale(af.translate(arc, xoff=-m.HALF), h * scale, scale, origin=(0, 0))


def dot(ax, x, y, radius, fill, stroke=INK):
    ax.add_patch(Circle((x, y), radius, facecolor=fill, edgecolor=stroke, lw=0.7, zorder=3))


def route_sheet():
    fig, ax = page(
        "How the four lobes return",
        "Right end of #2, seen from outside. The stem points down. Both views show the released position with the end plate removed.",
        1,
    )
    spec = m.SIZES[2]
    scale, cy = 2.12, 109
    for h, start, title, fill, first, second in (
        (
            -1,
            11,
            "01    Inner lobe     /     part 13",
            "#D5E0E4",
            "The round bore turns on B. Stretch the band from the stud to A.",
            "The stud faces the bridge. The band is behind the lobe.",
        ),
        (
            1,
            157,
            "02    Outer lobe     /     part 16",
            GOLD,
            "The round bore turns on A. Stretch the band from the stud to B.",
            "The stud faces the end plate. The band is in front of the lobe.",
        ),
    ):
        cx = start + 64 - 8 * h
        text(ax, start, 171, title, 11.6, INK, True)
        shape(ax, profile(spec, h, scale=scale), cx, cy, fill, INK, 0.86)
        for sign, label in [(-1, "A"), (1, "B")]:
            x = cx + sign * m.HALF * scale
            dot(ax, x, cy, 2.8 * scale, "#FAFAF8")
            text(ax, x, cy, label, 11.5, INK, True, "center", zorder=5)
        loop = np.array(m.loop_path(spec, 0))
        ax.plot(
            cx + h * scale * (loop[:, 0] - m.HALF),
            cy + loop[:, 1] * scale,
            color=BAND,
            lw=2.75,
            ls="--" if h < 0 else "-",
            zorder=4,
        )
        x = cx + h * scale * (m.STUD[0] - m.HALF)
        y = cy + m.STUD[1] * scale
        dot(ax, x, y, scale * 2.1, BAND, BAND)
        x0, y0 = spec.anchor(0)
        a = cx + h * scale * x0, cy + scale * y0
        b = cx + h * scale * m.EYE_X, cy - scale * spec.rest
        t = (80 - a[1]) / (b[1] - a[1])
        line(ax, a, (a[0] + t * (b[0] - a[0]), 80), BLUE, 1.65, zorder=5)
        dot(ax, *a, 2.13, BLUE, BLUE)
        text(ax, start, 71, first, 9.6, INK, True)
        text(ax, start, 64, second, 9.4, SUB)
    line(ax, (148, 61), (148, 173), RULE)
    line(ax, (11, 57), (286, 57), RULE)
    text(
        ax,
        11,
        49,
        "The orange loop stays on the stud and the axle in the curved slot.",
        10.6,
        BAND,
        True,
    )
    text(
        ax,
        11,
        41.5,
        "Slip a spacer onto each axle between the lobes. The two free cord runs share the gap between the lobes.",
        9.7,
    )
    text(
        ax,
        11,
        33.5,
        "Blue shows the pull cord. Route the inner lobe to the front trigger half (03) and the outer lobe to the back half (04).",
        9.7,
        BLUE,
        True,
    )
    text(
        ax,
        11,
        25.5,
        "Knot on the stud side. Pull the tail through the lobe, then down through the trigger. Repeat on the left with parts 08 and 11.",
        9.7,
    )
    return fig


def scale_sheet():
    fig, ax = page(
        "Set the cords with the trigger released",
        "Print this page at 100% on A4. Check the 50 mm bar first. Match both axle centres and the lobe outlines before tying the lower knots.",
        2,
    )
    line(ax, (230, 171), (280, 171), INK, 1.2)
    for x in (230, 280):
        line(ax, (x, 169), (x, 173), INK, 1.2)
    text(ax, 225, 171, "50 mm", 8.5, INK, True, "right")
    text(
        ax,
        11,
        171,
        "Right side at actual size   /   Bright outline outer lobe   /   Grey outline inner lobe",
        9.6,
        SUB,
        True,
    )
    cy = 124
    for spec, cx, tone in zip(m.SIZES.values(), [47, 136, 238], ["#B42A3D", "#956305", "#006993"]):
        y = cy - spec.rest
        for h in (-1, 1):
            shape(ax, profile(spec, h), cx, cy, "none", tone if h > 0 else "#77848C", 0.78)
            dot(ax, cx + h * m.HALF, cy, 2.8, "#FAFAF8")
            text(ax, cx + h * m.HALF, cy, "B" if h == 1 else "A", 7.2, INK, True, "center", zorder=4)
            x0, y0 = spec.anchor(0)
            a = (cx + h * x0, cy + y0)
            b = (cx + h * m.EYE_X, y)
            line(ax, a, b, BLUE, 1.1)
            for q in [a, b]:
                dot(ax, *q, 0.9, BLUE, BLUE)
        ax.add_patch(
            Rectangle((cx - m.TRIGGER, y - 6.15), 2 * m.TRIGGER, 6.15, fc="#E5EFF3", ec=SUB, lw=0.75)
        )
        line(ax, (cx - 18, y), (cx + 18, y), BLUE, 0.72)
        text(ax, cx, y - 13, f"#{spec.size}   {spec.accent}", 11.2, tone, True, "center")
        text(ax, cx, y - 20, f"{spec.length:.1f} mm free span", 9.7, BLUE, True, "center")
        text(ax, cx, y - 26.5, f"{spec.travel:.1f} mm trigger travel", 8.8, SUB, False, "center")
    text(
        ax,
        11,
        19.7,
        "The blue line runs from the lobe eye to the top of the trigger hole. Leave extra cord for threading and knots. Trim after testing.",
        9.6,
        INK,
        True,
    )
    return fig


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    with PdfPages(OUT, metadata={"Title": "MildCountry V2 cord setup", "CreationDate": None}) as pdf:
        pdf.savefig(route_sheet())
        pdf.savefig(scale_sheet())
