"""Draw the sleeve, its horizontal print orientation and actual slice paths on A4."""

import argparse
import json
from pathlib import Path

import matplotlib as mpl
import numpy as np

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle, Polygon

from . import BED_FLAT, CLOSED, FREE, INSTALLED, ROOF, gap, sleeve
from .paths import paths

INK = "#172E2B"
SUB = "#425B57"
RULE = "#C4D3CC"
GREEN = "#00734E"
ORANGE = "#AF5508"
MUTED = "#E6EFEB"


def generate(root):
    report = json.loads((root / "checks.json").read_text())
    stats = report["slice"]
    calc = report["ideal_model"]
    sec = round(stats["estimate_seconds"])
    xy = paths(root / "slice")
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    canvas = fig.add_axes([0, 0, 1, 1], xlim=(0, 210), ylim=(297, 0))
    canvas.set_axis_off()

    def label(x, y, t, sz=9, col=INK, bold=False, align="left"):
        canvas.text(
            x,
            y,
            t,
            fontsize=sz,
            color=col,
            weight="bold" if bold else "normal",
            ha=align,
            va="center",
        )

    def line(y, x0=13, x1=197, col=RULE):
        canvas.plot([x0, x1], [y, y], color=col, lw=0.7)

    def inset(x, y, w, h):
        panel = fig.add_axes(
            [(x - w / 2) / 210, (297 - y - h / 2) / 297, w / 210, h / 297]
        )
        panel.set_aspect("equal")
        panel.set_axis_off()
        return panel

    label(13, 11, "BLOCKDIAMOND     /     B4", 8, GREEN, True)
    label(197, 11, "SPRING TRIAL     /     BLACK PETG", 8, SUB, True, "right")
    line(16)
    label(12.5, 24.5, "One spring for four lobes", 19, INK, True)
    label(
        13,
        33,
        "A single helical slit turns the sleeve into a spring. Fit it between the fixed seat and the sliding collar.",
        9.2,
        SUB,
    )
    canvas.imshow(plt.imread(root / "poses.jpg"), extent=[13, 197, 105, 37.5])
    for u, name, height, force in [
        (45.3, "Free", FREE, 0),
        (105, "Installed", INSTALLED, calc["axial_open_N"]),
        (164.7, "Fully pulled", CLOSED, calc["axial_pulled_N"]),
    ]:
        label(
            u,
            110.5,
            name + "  ·  " + f"{height:.2f} mm",
            10.6,
            GREEN if force else INK,
            True,
            "center",
        )
        label(u, 116.6, f"{gap(height):.2f} mm regular gap", 8.8, SUB, False, "center")
        label(
            u,
            122.2,
            f"{force:.2f} N axial estimate" if force else "Print one in this state",
            8.8,
            SUB,
            False,
            "center",
        )
    line(128)
    label(13, 136, "Print on the long flat", 13, INK, True)
    label(
        197,
        136,
        f"A1   /   {sec // 60} min {sec % 60:02d} s   /   {stats['estimate_g']:.2f} g   /   1 part",
        9,
        GREEN,
        True,
        "right",
    )
    label(
        13,
        143,
        "Use the saved orientation. Keep supports and brim out of the slit. Open the 3MF as a project.",
        9.0,
        SUB,
    )
    for x, z in [(42, 0.2), (107, BED_FLAT + ROOF + 0.2)]:
        ax = inset(x, 169, 59, 37)
        ax.set(xlim=(-15, 15), ylim=(-9.5, 9.5))
        if z > 0.2:
            ax.axhspan(-1.59, 1.59, color="#FFDFBA")
        items = [p for p in xy if abs(p[4] - z) < 0.001]
        xyxy = [[[a, b], [c, d]] for a, b, c, d, *_ in items]
        colors = [
            ORANGE
            if z > 0.2 and (min(abs(q[1]), abs(q[3])) < 1.75 or q[1] * q[3] < 0)
            else GREEN
            for q in items
        ]
        ax.add_collection(
            LineCollection(xyxy, colors=colors, linewidths=0.8, capstyle="round")
        )
        title = "Layer 1  ·  Bed contact" if z < 1 else "Layer 66  ·  Bore roof"
        label(x, 192, title, 9.1, INK, True, "center")
        label(
            x,
            198,
            "Five separate bands" if z < 1 else "3.18 mm nominal bridge",
            8.5,
            SUB,
            False,
            "center",
        )

    ax = inset(171, 169, 48, 40)
    ax.set(xlim=(-10.2, 10.2), ylim=(-9.0, 9.2))
    for ring in sleeve(FREE).slice(0.5).to_polygons():
        ccw = (
            np.sum(
                np.cross(
                    np.c_[ring, np.zeros(len(ring))],
                    np.c_[np.roll(ring, -1, axis=0), np.zeros(len(ring))],
                )[:, 2]
            )
            > 0
        )
        ax.add_patch(
            Polygon(
                ring, facecolor=INK if ccw else "white", edgecolor=INK, linewidth=0.7
            )
        )
    ax.add_patch(Circle((0, 0), 4.0, fc=MUTED, ec=GREEN, lw=1))
    ax.plot([-9.2, 9.2], [-BED_FLAT, -BED_FLAT], color=ORANGE, lw=1.25)
    ax.plot([-1.59, 1.59], [ROOF, ROOF], color=ORANGE, lw=1.25)
    ax.text(
        0, 0, "Ø8", ha="center", va="center", fontsize=8.4, color=GREEN, weight="bold"
    )
    label(171, 192, "End view  ·  Ø8 gauge", 9.1, INK, True, "center")
    label(171, 198, "Ø9.6 bore  /  Ø16.8 outside", 8.5, SUB, False, "center")
    label(
        13,
        206,
        "First two views show sliced extrusion paths. Orange marks the bridge zone and the flat that touches the bed.",
        8.5,
        SUB,
    )
    line(212)
    label(13, 220, "Check the return before assembly", 13, INK, True)
    for i, (no, body) in enumerate(
        [
            (
                "01",
                "Let the part cool. Check for joined turns, loose strands, cracks and sag inside the bore.",
            ),
            (
                "02",
                "Slide it onto the guide by hand. Fit both end faces flat. Do not hammer or twist the sleeve.",
            ),
            (
                "03",
                "Start at 27.0 mm. Compress to 23.1 mm between parallel faces. Stop if any turns touch.",
            ),
            (
                "04",
                "Release five times. Check the free length again after 100 cycles and an overnight rest.",
            ),
        ]
    ):
        label(13, 229 + 6.7 * i, no, 8.5, GREEN, True)
        label(22, 229 + 6.7 * i, body, 8.9, INK)
    line(256)
    label(13, 262, "Model limits", 8.8, INK, True)
    label(
        13,
        268,
        "The estimate uses 3.5 active turns, 1.7 GPa elastic modulus and 0.39 Poisson ratio. It excludes friction, layer bonds,",
        8.1,
        SUB,
    )
    label(
        13,
        273,
        "creep and local stress. The diagram shows the same part at three lengths. No physical return or fatigue test exists.",
        8.1,
        SUB,
    )
    label(
        13,
        279,
        f"Bambu Studio {stats['studio_version']}   /   0.4 mm nozzle   /   0.20 mm layers   /   PETG Basic   /   textured PEI   /   no supports",
        8.1,
        SUB,
    )
    label(
        13,
        287,
        "Unrated tabletop souvenir only. Never use for climbing or load support.",
        8.8,
        INK,
        True,
    )
    fig.savefig(
        root / "spring-guide.pdf",
        dpi=240,
        metadata={"Title": "BlockDiamond B4 • Helical spring trial"},
    )
    fig.savefig(root / "spring-guide.png", dpi=160)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("build/blockdiamond/spring")
    )
    generate(parser.parse_args().output)
