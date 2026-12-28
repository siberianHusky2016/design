"""A4 bench template for the B4 open pose, handed lobes and cable marks.

All coordinates on the page are in millimeters. The sheet is a registration
reference for unloaded parts. It is not a fixture or a physical fit result.
"""

import argparse
from pathlib import Path

import matplotlib as mpl
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon

from design.components.hardware import wire

from . import model as m
from .assembly import OUT, routed

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path as Curve

INK = "#182D2B"
SUB = "#46615B"
GRAY = "#9BAEAC"
RULE = "#BFCDC9"
LIGHT = "#EDF3F1"
INNER = "#275C93"
OUTER = "#057459"
PIN = "#B55509"
FILL = {-1: "#DDECF9", 1: "#DCF1E8"}
EDGE = {-1: INNER, 1: OUTER}
PAPER = (210, 297)


def generate(folder: Path = OUT):
    folder.mkdir(exist_ok=True, parents=True)
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=tuple(np.array(PAPER) / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, PAPER[0]), ylim=(PAPER[1], 0))
    ax.set_axis_off()

    def text(x, y, body, size=9, color=INK, bold=False, align="left"):
        return ax.text(
            x,
            y,
            body,
            fontsize=size,
            color=color,
            va="center",
            ha=align,
            weight="bold" if bold else "normal",
            zorder=20,
        )

    def line(x, y, u, v, color=RULE, width=0.5, dashed=False, order=4):
        ax.plot(
            [x, u],
            [y, v],
            color=color,
            lw=width,
            linestyle=(0, (2.5, 2.5)) if dashed else "-",
            solid_capstyle="butt",
            zorder=order,
        )

    def rule(y):
        line(13, y, 197, y, RULE, 0.8)

    def circle(x, y, radius, color, fill="white", width=0.55, order=9):
        ax.add_patch(
            Circle(
                (x, y), radius, edgecolor=color, facecolor=fill, lw=width, zorder=order
            )
        )

    def contour(poly, X, Y, color, face, width=0.55, order=4, dashed=False):
        verts = []
        codes = []
        for ring in (poly.exterior, *poly.interiors):
            pts = np.asarray(ring.coords) * [1, -1] + [X, Y]
            verts.extend(pts)
            codes.extend(
                [Curve.MOVETO] + [Curve.LINETO] * (len(pts) - 2) + [Curve.CLOSEPOLY]
            )
        ax.add_patch(
            PathPatch(
                Curve(np.asarray(verts), codes),
                edgecolor=color,
                facecolor=face,
                lw=width,
                joinstyle="round",
                linestyle=(0, (2, 2)) if dashed else "-",
                zorder=order,
            )
        )

    def half_lobe(side, sign, cx, cy, rank=6):
        """Look toward the center from side ±Z. On paper the stem points down."""
        hand = side * sign
        profile = affinity.scale(m.outline(), xfact=hand, yfact=1, origin=(0, 0))
        loose = rank == 6
        contour(
            profile,
            cx,
            cy,
            INK if loose else EDGE[sign],
            LIGHT if loose else FILL[sign],
            order=rank,
        )
        if not loose:
            return
        marks_on_lobe(hand, cx, cy, rank + 1)

    def marks_on_lobe(hand, cx, cy, order):
        # The paired centers use the port tool pitch, not the loop centerline.
        for p in (-1, 1):
            pos = m.cable_eye(0) + p * m.polar(wire.PAIR, m.START)
            sx, sy = cx + hand * pos[0], cy - pos[1]
            circle(sx, sy, wire.PORT / 2, INK, "white", 0.6, order)
            circle(sx, sy, 0.17, INK, INK, 0.15, order)
        px, py = m.pin(0)
        circle(cx + hand * px, cy - py, m.PIN_R, PIN, "#FDC679", 0.65, order)

    text(13, 11.5, "BLOCKDIAMOND     /     B4", 8.3, OUTER, True)
    text(
        197,
        11.5,
        "ALIGNMENT     /     A4     /     1 : 1     /     mm",
        8.3,
        SUB,
        True,
        "right",
    )
    rule(16.5)
    text(13, 25, "Open stops and cable marks", 17.4, INK, True)
    text(
        13,
        34,
        "Print at 100%. Turn off Fit to page. Check both ends of the 50 mm bar with a ruler.",
        9,
        SUB,
    )
    line(145, 26, 195, 26, INK, 1.0)
    for j in range(51):
        line(
            145 + j,
            26,
            145 + j,
            26 + (2.8 if j % 10 == 0 else 1.9 if j % 5 == 0 else 1),
            INK,
            0.7 if j % 5 == 0 else 0.36,
        )
    text(170, 22.0, "50 mm check", 8.0, INK, True, "center")
    rule(40)
    span = 2 * m.outline().bounds[2]
    text(13, 47, "1    Match the open head", 12.4, INK, True)
    text(
        197,
        47,
        f"Span {span:.2f} mm   /   Axle pitch {2 * m.HALF:.2f} mm",
        8.6,
        SUB,
        True,
        "right",
    )
    line(105, 52, 105, 113, RULE, 0.65)
    for side, X, title in [
        (1, 58, "Screw heads · Cap 11"),
        (-1, 152, "Hex nuts · Cap 12"),
    ]:
        Y = 85.5
        text(X, 55, title, 10.3, INK, True, "center")
        for pos in (-1, 1):
            sign = side * pos
            text(
                X + pos * 23,
                61,
                ("Inner" if sign < 0 else "Outer") + ("  07" if pos < 0 else "  06"),
                8.8,
                EDGE[sign],
                True,
                "center",
            )
        # Simplified stem and collar registration lines. Only the lobes are full CAD outlines.
        stem = Polygon(
            [
                (-5.45, -1),
                (5.45, -1),
                (5.45, -17.6),
                (3.3, -17.6),
                (3.3, -27),
                (-3.3, -27),
                (-3.3, -17.6),
                (-5.45, -17.6),
            ]
        )
        contour(stem, X, Y, GRAY, LIGHT, 0.35, 1)
        for dx in (-1, 1):
            # End view of each pusher in the same vertical plane as its pin.
            x = X + dx * m.FINGER_X
            h = m.PIN_R - m.pin(0)[1]
            ax.add_patch(
                Rectangle(
                    (x - m.TIP_WIDTH / 2, Y + h),
                    m.TIP_WIDTH,
                    6 - h,
                    edgecolor=GRAY,
                    facecolor="white",
                    lw=0.37,
                    zorder=2,
                )
            )
            ax.add_patch(
                Rectangle(
                    (x - 1.65, Y + 6),
                    3.3,
                    m.COLLAR - 6,
                    edgecolor=GRAY,
                    facecolor=LIGHT,
                    lw=0.34,
                    zorder=2,
                )
            )
        ax.add_patch(
            Rectangle(
                (X - 9.1, Y + m.COLLAR - 5.4),
                18.2,
                5.4,
                edgecolor=SUB,
                facecolor=LIGHT,
                lw=0.45,
                zorder=3,
            )
        )
        line(X, Y - 23, X, Y + m.COLLAR + 1.7, GRAY, 0.42, True)
        # A transparent registration view preserves both pin locations.
        half_lobe(side, -1, X, Y, 5)
        half_lobe(side, 1, X, Y, 7)
        for sign in (-1, 1):
            marks_on_lobe(sign * side, X, Y, 10)
        for dx in (-1, 1):
            x = X + dx * m.HALF
            circle(x, Y, m.AXLE_R, INK, "white", 0.45, 10)
            line(x - 4.1, Y, x + 4.1, Y, INK, 0.45, False, 11)
            line(x, Y - 4.1, x, Y + 4.1, INK, 0.45, False, 11)
            circle(x, Y, 0.40, INK, "white", 0.5, 12)
        line(X - 28, Y, X - 10.8, Y, GRAY, 0.5, True, 10)
        line(X + 10.8, Y, X + 28, Y, GRAY, 0.5, True, 10)
        for dx in (-1, 1):
            pos = X + dx * span / 2
            line(pos, Y - 17, pos, Y + 9, GRAY, 0.45, True, 1)
            line(pos, Y + 8.7, X + dx * 10, Y + 8.7, SUB, 0.5)
        line(X + 27, Y, X + 27, Y + m.COLLAR, SUB, 0.6)
        line(X + 25.5, Y, X + 28.5, Y, SUB, 0.6)
        line(X + 9.1, Y + m.COLLAR, X + 28.5, Y + m.COLLAR, SUB, 0.6)
        text(X + 25, Y + 17, f"{m.COLLAR:.0f} mm", 8.0, SUB, True, "right")
        text(X + 25, Y + 22, "to collar", 7.4, SUB, False, "right")
        text(X - 13, Y + m.COLLAR - 2.7, "Collar 03", 7.8, SUB, False, "right")

    text(
        13,
        119,
        "Look along each axle with the stem down. Center both crosses on the axles. Hold all four lobes at their open stops.",
        8.6,
        INK,
    )
    text(
        13,
        125,
        "Caps and leads are hidden. Orange circles show both pins through the stack. Each pair of white holes takes one cable.",
        8.5,
        SUB,
    )
    rule(131)
    text(13, 138, "2    Sort the loose lobes with the pins up", 12.0, INK, True)
    for sign, X in [(-1, 36.5), (1, 67.5)]:
        half_lobe(1, sign, X, 166)
        text(
            X + sign * 5.4,
            177,
            ("07   Left" if sign == -1 else "06   Right"),
            8.8,
            INK,
            True,
            "center",
        )
    text(99, 147, "Pins face away from the spine at both ends.", 9.1, INK, True)
    text(99, 154, "From the screw side, fit 07 inside and 06 outside.", 8.6, INK)
    text(99, 160, "From the nut side, fit 06 inside and 07 outside.", 8.6, INK)
    text(99, 167, "Use the round bore for the pivot and the curved slot", 8.5, SUB)
    text(99, 172, "for the stop. The long cable exits the port nearer", 8.5, SUB)
    text(99, 177, "the pivot. The short tail exits the farther port.", 8.5, SUB)
    rule(184)
    text(13, 191, "3    Mark four straight cables", 12.3, INK, True)
    text(
        197,
        191,
        f"Ø{wire.WIRE:.2f} × {wire.BLANK:.0f} mm   /   Eight fresh #2 tubes",
        8.6,
        SUB,
        True,
        "right",
    )
    text(
        13,
        198,
        "Start at the lobe end. Mark the four crimp centers on each blank. Do not cut at the marks.",
        8.7,
        INK,
    )
    start = (210 - wire.BLANK) / 2
    for sign, y, name in [(-1, 219, "INNER PAIR"), (1, 247, "OUTER PAIR")]:
        (points, _) = routed(0, 1, sign)
        marks, _ = wire.marks(points)
        second, _ = wire.marks(routed(0, -1, sign)[0])
        assert np.allclose(marks, second)
        color = EDGE[sign]
        text(13, y - 13, name + "   × 2", 9.1, color, True)
        text(
            197,
            y - 13,
            f"B–C center spacing   {marks[2] - marks[1]:.2f} mm",
            8.5,
            color,
            True,
            "right",
        )
        line(start, y, start + wire.BLANK, y, INK, 0.78)
        line(start + marks[1], y, start + marks[2], y, color, 1.9)
        for k, v in enumerate([0, *marks, wire.BLANK]):
            x = start + v
            line(x, y - 3, x, y + 3, color if 0 < k < 5 else INK, 0.9)
            if k in [0, 5]:
                text(x, y - 5.8, f"{v:.0f}", 8.2, INK, True, "center")
            else:
                text(
                    x, y - 5.8, f"{'ABCD'[k - 1]}  {v:.2f}", 8.4, color, True, "center"
                )
        text(start, y + 5.4, "Lobe end", 7.7, SUB)
        text(start + wire.BLANK, y + 5.4, "Trigger end", 7.7, SUB, False, "right")
        text(105, y + 5.4, "Long run between the two crimps", 7.7, SUB, False, "center")
    rule(258)
    text(
        13,
        264,
        "Bring A and B together in the upper tube. Bring C and D together in the lower tube.",
        8.8,
        INK,
        True,
    )
    text(
        13,
        270,
        "Before the final crimp, check the open stops and level the trigger. Remove slack without closing a lobe.",
        8.6,
        INK,
    )
    text(
        13,
        276,
        "Nominal marks assume equal trim at both ends. Bend radius, tails and crimp shape affect the final length.",
        8.4,
        SUB,
    )
    text(
        13,
        285,
        "Unprinted tabletop souvenir only. Never use for climbing or load support.",
        8.6,
        INK,
        True,
    )
    fig.savefig(
        folder / "alignment.pdf",
        metadata={"Title": "BlockDiamond B4 · Open stops and cable marks"},
    )
    fig.savefig(folder / "alignment.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=OUT)
    generate(p.parse_args().output)
