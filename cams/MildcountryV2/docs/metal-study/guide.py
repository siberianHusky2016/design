"""Generate an annotated wiring diagram from the printed sections and wire datums."""

from pathlib import Path

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from matplotlib.patches import Polygon as Patch
from shapely.geometry import box

import mechanism as a

HERE = Path(__file__).resolve().parent
INK = "#182C35"
SOFT = "#48606A"
GRID = "#CBD5D4"
GOLD = "#F4B536"
TEAL = "#017568"
WHITE = "#FFFFFF"
PAPER = "#F4F6F3"
WIRE = "#195C8C"
ORANGE = "#AD5704"


def draw():
    fig = Figure(figsize=(12, 8.5), dpi=180, facecolor=PAPER)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 1200), ylim=(850, 0))
    ax.axis("off")

    def text(x, y, s, fs=11, color=INK, bold=False, ha="left"):
        ax.text(
            x,
            y,
            s,
            fontsize=fs,
            fontweight="bold" if bold else "normal",
            va="center",
            ha=ha,
            color=color,
            fontfamily="DejaVu Sans",
            linespacing=1.46,
        )

    def line(pts, col=GRID, lw=1):
        ax.plot(*np.asarray(pts).T, lw=lw, color=col, solid_capstyle="round", zorder=2)

    def rect(x, y, w, h, c, r=10):
        ax.add_patch(
            FancyBboxPatch((x, y), w, h, fc=c, ec="none", boxstyle=f"round,pad=0,rounding_size={r}")
        )

    def label(x, y, n, title):
        rect(x, y, 30, 30, INK, 6)
        text(x + 15, y + 15, n, 10, WHITE, True, "center")
        text(x + 44, y + 15, title, 14, INK, True)

    text(
        44,
        36,
        "MILDCOUNTRY   /   GOLD #2                                       WIRE ASSEMBLY",
        9,
        TEAL,
        True,
    )
    text(42, 85, "One cable per lobe", 25, INK, True)
    text(1155, 48, "0.61 mm  ·  49 strands", 13, INK, True, "right")
    text(1155, 82, "4 cables   /   8 straight #2 tubes", 11, SOFT, False, "right")
    rect(40, 126, 1120, 206, WHITE, 14)
    label(65, 147, "1", "Mark a 180 mm blank from the L end")
    text(1135, 161, "Use the printed guide or a ruler. Dimensions in mm.", 10, SOFT, False, "right")
    xs = [90, *(90 + 1020 * a.cable_marks() / a.BLANK), 1110]
    for i, col in ((1, ORANGE), (3, TEAL)):
        x, x2 = xs[i : i + 2]
        line([(x, 226), (x, 216), (x2, 216), (x2, 226)], col, 1.3)
        text(
            (x + x2) / 2,
            202,
            "L   /   Lobe loop" if i == 1 else "T   /   Trigger loop",
            10,
            col,
            True,
            "center",
        )
    line([(90, 246), (1110, 246)], WIRE, 2.5)
    for i, (x, val) in enumerate(zip(xs, [0, *a.cable_marks(), a.BLANK])):
        col = [INK, ORANGE, ORANGE, TEAL, TEAL, INK][i]
        line([(x, 235), (x, 257)], col, 2)
        text(x, 278, f"{val:.1f}" if 0 < i < 5 else str(int(val)), 11, col, True, "center")
    text(
        600,
        310,
        "Bring the two L marks together inside one tube. The two T marks meet inside the other.",
        10,
        SOFT,
        False,
        "center",
    )
    rect(40, 352, 690, 433, WHITE, 14)
    label(65, 374, "2", "Loop around each printed bridge")
    text(65, 432, "Pass down one hole and back through its neighbour.", 11, SOFT)

    # Use CAD cuts and the actual 1.85 mm wire centreline radius in the sections.
    # Rotate each section to show the mouth at left and the turn at right.
    def section(cx, cy, turn, depth, accent, left=False):
        part = a.prism(box(-5, -2, 5, 2), depth) - a.ports(turn)
        rot = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], float)
        scale = 13
        sense = -1 if left else 1

        def xy(points):
            arr = np.asarray(points)
            return arr * np.array([sense * scale, scale]) + [cx, cy]

        for polygon in part.transform(rot).slice(0).to_polygons():
            ax.add_patch(Patch(xy(polygon), fc=accent, ec=INK, lw=0.9))
        # Schematic free span. The actual upper leads also bend out of plane.
        theta = np.linspace(-np.pi / 2, np.pi / 2, 51)
        curve = np.stack([turn + a.ARCH * np.cos(theta), a.ARCH * np.sin(theta)], axis=1)
        points = xy([(-10, -0.4), (0, -a.ARCH), *curve, (0, a.ARCH), (-10, 0.4)])
        line(points, WIRE, 3.6)
        return points[0], points[-1]

    l1, l2 = section(193, 575, a.HEAD_TURN, 6, GOLD, True)
    t1, t2 = section(576, 575, a.WING_TURN, 6.15, "#9BB1B4")
    line([l1, t1], WIRE, 3.6)
    for s, pt in [(1, l2), (-1, t2)]:
        x, y = pt
        line([(x, y), (x + s * 25, y)], WIRE, 3.6)
        rect(x - 13, 560, 26, 30, "#ADBDC6", 3)
        line([(x - 13, 561), (x - 13, 589)], INK, 1.2)
        line([(x + 13, 561), (x + 13, 589)], INK, 1.2)
    text(155, 480, "LOBE", 10, ORANGE, True, "center")
    text(615, 480, "TRIGGER", 10, TEAL, True, "center")
    for x, c, s in ((l2[0], ORANGE, "L + L"), (t2[0], TEAL, "T + T")):
        text(x, 510, s, 10, c, True, "center")
        line([(x, 528), (x, 552)], c, 1.2)
    text(385, 631, "One strand between tubes", 10, WIRE, True, "center")
    text(65, 687, "Seat each U in the recessed channel. Both tails point", 11, INK)
    text(65, 712, "inward. Keep both passes parallel inside each tube.", 11, INK)
    text(65, 753, "Schematic sections. The upper wire turns into the gap between lobes.", 9, SOFT)
    rect(750, 352, 410, 433, WHITE, 14)
    label(774, 374, "3", "Check before crimping")
    text(778, 441, "First use the two test pieces.", 11, INK, True)
    text(
        778,
        485,
        "On the cam, close the L tube with\nthe lobe off the head. Fit the stack.",
        10.6,
        SOFT,
    )
    text(
        778,
        555,
        "Hold the trigger at the open stop.\nAdjust the T loop until the lobe\nmatches the open view.",
        10.6,
        SOFT,
    )
    text(
        778,
        648,
        "Test the stroke, then form the T tube.\nCheck for slip and sharp ends before\ntrimming the tails.",
        10.6,
        SOFT,
    )
    rect(774, 710, 362, 51, "#E5F3EE", 8)
    text(955, 736, "44.9 mm between tube centres", 10.8, TEAL, True, "center")
    text(42, 817, "Tabletop toy only   /   Never use for climbing or load support", 10, INK, True)
    text(1156, 817, "Nominal geometry   ·   Diagram is not to scale", 9.5, SOFT, False, "right")
    fig.savefig(HERE / "Wire guide.png", dpi=180)


if __name__ == "__main__":
    draw()
