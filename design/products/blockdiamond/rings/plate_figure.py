"""Plot the sliced groove and post sections. Use print coordinates, mm."""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from . import head

BLUE = "#2464AA"
GRAY = "#536F88"
ORANGE = "#BC5922"
INK = "#162F49"


def plot(out, jobs):
    """Compare parts 08 and 10 with a section of one lobe stud."""
    fig = Figure(figsize=(12, 6.35), facecolor="#F9FAF8")
    fig.text(
        0.042,
        0.918,
        "BlockDiamond   /   Four independent returns",
        fontsize=22,
        weight="bold",
        color=INK,
    )
    fig.text(
        0.042,
        0.856,
        "Sliced cross sections in mm. Orange circles show the 1 mm ring cross section at its nominal seat.",
        fontsize=11,
        color=GRAY,
    )
    view = [
        ("08", "Inner bushing", GRAY),
        ("10", "Outer bushing", GRAY),
        ("06", "Lobe stud", BLUE),
    ]
    for i, (key, title, ink) in enumerate(view):
        job = next(j for j in jobs if key in j.get("_section", {}))
        heights, outer, inner, r, z = job["_section"][key]
        is_stud = key == "06"
        cx = 0.048 + i * 0.323
        fig.text(cx, 0.77, key + "    " + title, fontsize=14, weight="bold", color=ink)
        ax = fig.add_axes((cx, 0.247, 0.261, 0.465), facecolor="none")
        ax.set_xlim(-4.12, 4.12)
        ax.set_ylim(-0.04, 7.55)
        ax.set_aspect("equal")
        ax.set_axisbelow(True)
        ax.set_yticks([0, 2, 4, 6])
        ax.set_xticks([-4, -2, 0, 2, 4])
        ax.grid(color="#DCE4E5", lw=0.65)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(axis="both", labelsize=9, colors=GRAY, length=0, pad=4)
        ax.axvline(0, color="#778A92", lw=0.65, ls="--")
        previous = np.r_[0.0, heights[:-1]]
        if is_stud:
            previous[0] = head.THICK
        for sign in [-1, 1]:
            ax.barh(
                previous + 0.006,
                np.multiply(sign, np.subtract(outer, inner)),
                height=heights - previous - 0.012,
                left=sign * np.array(inner),
                color=ink,
                edgecolor="none",
                align="edge",
            )
            ax.add_patch(
                Circle(
                    (sign * r, z),
                    0.50,
                    facecolor="#FFEAB9",
                    edgecolor=ORANGE,
                    lw=1.1,
                    zorder=4,
                )
            )
        if is_stud:
            ax.fill_between([-4.1, 4.1], 0, head.THICK, color="#D9E6F2")
            ax.text(
                0,
                1.62,
                "Lobe body",
                horizontalalignment="center",
                size=10,
                weight="bold",
                color=BLUE,
            )
            legend = f"Stem Ø{job['checks']['minimum_stud_diameter_mm']:.2f}  ·  Lip Ø{job['checks']['minimum_lip_diameter_mm']:.2f}"
        else:
            legend = f"Groove center at {z:.2f} mm"
        fig.text(cx, 0.157, legend, fontsize=10, weight="bold", color=ink)
    narrow = next(j["checks"] for j in jobs if "groove_samples" in j["checks"])
    fig.text(
        0.042,
        0.089,
        f"Arachne uses one {narrow['groove_line_width_mm'][0]:.2f}–{narrow['groove_line_width_mm'][1]:.2f} mm bead at the narrow wall. Inspect all eight grooves for splits before fitting the rings.",
        size=11,
        color=INK,
        weight="bold",
    )
    fig.text(
        0.042,
        0.041,
        "Each section uses the maximum and minimum sliced radii of one part at each layer. Ring symbols show position only. Actual fit remains untested.",
        size=9.5,
        color=GRAY,
    )
    fig.savefig(out / "ring-seats.png", dpi=145)
    fig.savefig(out / "ring-seats.pdf")
