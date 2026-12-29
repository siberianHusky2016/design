"""Compare released openings at 1:1. These are spans, not lobe lengths or ratings."""

import json

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from design.core.geometry import mesh
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.specs import SIZES

from ..rings.head import outline
from . import cam

OUT = cam.OUT / "sizes"
REFERENCES = {
    "Z4": "https://s3-us-west-2.amazonaws.com/catsy.865/M13581_G_Camalot-Z4-IS-WEB.pdf#page=1",
    "C4": "https://s3.us-west-2.amazonaws.com/catsy.865/13747_G_Camalot_C4-ULC4_IS-WEB.pdf#page=1",
}
INK = "#152f46"
SUB = "#465d70"
BLUE = "#1253a9"


def mild(n):
    model = MildCountry(SIZES[n])
    pieces = [
        mesh(p.solid).apply_transform(frame)
        for p, frame in zip(model.build(), model.transforms(0))
        if "lobe" in p.name.lower()
    ]
    assert len(pieces) == 4
    return float(np.ptp(np.vstack([p.vertices for p in pieces])[:, 0]))


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [
        (3, "Blue", "Blue", 87.9, 22.6, BLUE),
        (2, "Yellow", "Orange", 64.9, 16.3, "#d87816"),
        (1, "Red", "Red", 52.1, 13.8, "#c33d44"),
    ]
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 210), ylim=(297, 0))
    ax.axis("off")

    def label(x, y, s, size=10, c=INK, weight="normal", ha="left"):
        ax.text(x, y, s, fontsize=size, ha=ha, va="center", color=c, weight=weight)

    def line(x, y, x1, y1, color="#b7c9d3", lw=0.7):
        ax.plot([x, x1], [y, y1], c=color, lw=lw)

    def measure(x, y, length, color):
        ax.add_patch(
            Rectangle((x - length * 0.5, y - 1.1), length, 2.2, facecolor=color)
        )
        for endpoint in [x - length * 0.5, x + length * 0.5]:
            line(endpoint, y - 2.25, endpoint, y + 2.25, color, 1.1)

    label(13, 11, "BLOCKDIAMOND    /    B4     ·     STUDY 10", 9.3, BLUE, "bold")
    label(197, 11, "A4    /    1:1", 9.3, INK, "bold", "right")
    line(13, 17, 197, 17)
    label(13, 27, "Same colors, different sizes", 18, INK, "bold")
    label(
        13,
        37,
        "Each line is the full opening across opposing lobes. The decimal in .3 matters.",
        10.1,
        SUB,
    )
    label(
        13,
        45,
        "Print at actual size. Check the 50 mm line below before you compare physical pieces.",
        9.2,
        SUB,
    )
    data = []
    for j, (n, c, plastic, standard, micro, color) in enumerate(rows):
        val = mild(n)
        data.append(
            {
                "color": c,
                "print_accent": plastic,
                "z4": f".{n}",
                "z4_mm": micro,
                "c4": n,
                "c4_mm": standard,
                "mildcountry_mm": val,
            }
        )
        y = 58 + j * 52
        line(13, y - 3, 197, y - 3)
        label(
            13,
            y + 3,
            c + ("   /   orange filament" if n == 2 else ""),
            11.3,
            color,
            "bold",
        )
        for k, (name, length, paint) in enumerate(
            [
                (f"Camalot C4  #{n}", standard, color),
                (f"MildCountry  #{n}   CAD", val, color),
                (f"Camalot Z4  .{n}", micro, "#be9200" if n == 2 else color),
            ]
        ):
            Y = y + 14 + 11 * k
            label(13, Y, name, 10.1)
            measure(118, Y, length, paint)
            label(196, Y, f"{length:.1f} mm", 10.1, INK, "bold", "right")
    y = 212
    line(13, y, 197, y)
    label(13, y + 7, "BlockDiamond prototype", 11.2, INK, "bold")
    span = 2 * outline().bounds[2]
    for j, (desc, length, col) in enumerate(
        [
            ("Study 10   ·   existing head", span, BLUE),
            ("Blue .3   ·   target", 22.6, "#0b776f"),
        ]
    ):
        yy = y + 18 + j * 10
        label(13, yy, desc, 9.9)
        measure(118, yy, length, col)
        label(196, yy, f"{length:.1f} mm", 10, INK, "bold", "right")
    label(
        13,
        250,
        "The three Z4 openings are targets for distinct B4 sizes. Only the enlarged blue head has a working design.",
        8.8,
        SUB,
    )
    line(13, 257, 197, 257)
    label(13, 266, "50 mm scale check", 9.4)
    measure(91, 266, 50, INK)
    label(
        13,
        278,
        "Published maxima from Black Diamond C4 and Z4 instructions. MildCountry V2.7 values come from released meshes.",
        8.05,
        SUB,
    )
    label(
        13,
        285,
        "These spans describe geometry only. The printed cams are souvenirs. Never use them for climbing.",
        8.35,
        INK,
        "bold",
    )
    assert np.isclose(
        np.ptp(ax.transData.transform([[0, 0], [50, 0]])[:, 0]) * 25.4 / fig.dpi, 50
    )
    fig.savefig(
        OUT / "families.pdf",
        metadata={"Title": "Color and full opening comparison at 1:1"},
    )
    fig.savefig(OUT / "families.png", dpi=160)
    plt.close(fig)
    (OUT / "families.json").write_text(
        json.dumps(
            {"comparisons": data, "b4_open_mm": span, "sources": REFERENCES}, indent=2
        )
        + "\n"
    )
    print(data)


if __name__ == "__main__":
    build()
