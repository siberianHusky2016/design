"""Render the paired rail sections and paths from a checked A1 slice."""

import sys
from pathlib import Path

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from shapely import LineString

from .model import RAIL_BED
from .rail_paths import RED as RED_SLOT
from .rail_paths import bed_frame, paths, shape

INK, GRAY, PAPER, RED = "#20292e", "#56656c", "#faf9f6", "#c52937"
OUTPUT = Path(__file__).resolve().parents[2] / "docs/v3/stem.png"


def build(folder):
    rows, _ = paths(folder / "plate_1.gcode")
    _, origin = bed_frame()
    rows = rows.copy()
    rows[:, :4] -= np.tile(origin[:2], 2)
    # The front leg is at negative bed X relative to the part center.
    leg = rows[(rows[:, 0] < -8) & (rows[:, 2] < -8)]
    fig = Figure(figsize=(12, 8.35), facecolor=PAPER)

    def note(x, y, text, size, color=INK, bold=False, ha="left"):
        fig.text(
            x,
            y,
            text,
            size=size,
            color=color,
            va="center",
            ha=ha,
            weight="bold" if bold else "normal",
        )

    note(
        0.045,
        0.949,
        "TOYTEM   /   RED V3.10      •      A1   /   0.4 mm NOZZLE      •      0.20 mm PETG",
        9,
        RED,
        True,
    )
    note(0.045, 0.887, "Red stripes on both faces", 23, INK, True)
    note(
        0.045,
        0.829,
        "Each stripe runs 46.8 mm from the guide to the trigger. The same four layers carry all the red.",
        12,
        GRAY,
    )
    note(0.045, 0.755, "01    Across the rail", 13, INK, True)
    note(0.457, 0.755, "02    Along the rail", 13, INK, True)
    # Fill the actual mid-layer width of this CAD section. Keep layer
    # boundaries legible. This is not a prediction of infill or voids.
    section = fig.add_axes((0.031, 0.170, 0.393, 0.502), aspect="equal")
    section.axis("off")
    section.set(xlim=(-3.1, 6.85), ylim=(-0.72, 4.78))
    station = origin[1] - 56
    widths = []
    for k in range(22):
        area = shape(round(RAIL_BED + 0.2 * (k + 1), 1))
        clip = area.intersection(
            LineString([(origin[0] - 22, station), (origin[0] - 7, station)])
        )
        widths.append((clip.bounds[0], clip.bounds[2]))
    center = np.mean(widths[10])
    for k, (lo, hi) in enumerate(widths):
        section.add_patch(
            FancyBboxPatch(
                (lo - center, k * 0.2 + 0.01),
                hi - lo,
                0.18,
                boxstyle="round,pad=0,rounding_size=0.074",
                linewidth=0,
                facecolor=RED if k < 2 or k >= 20 else INK,
            )
        )
    section.plot([-2.95, 2.95], [-0.06, -0.06], color="#428179", lw=2.5, ls=(0, (2, 1)))
    section.text(
        0, -0.43, "Removable support", ha="center", va="center", size=10, color=GRAY
    )
    for y, start, caption, count, color in [
        (4.2, 1.7, "0.4 mm", "2 red layers", RED),
        (2.2, 2.62, "3.6 mm", "18 black layers", INK),
        (0.2, 1.7, "0.4 mm", "2 red layers", RED),
    ]:
        section.plot([start, 3.25], [y, y], color=color, lw=0.8)
        section.text(
            3.43, y + 0.13, caption, va="center", size=11, weight="bold", color=color
        )
        section.text(3.43, y - 0.24, count, va="center", size=9.5, color=color)

    for k, y, title in [
        (22, 0.541, "Upper face"),
        (12, 0.346, "Black core"),
        (1, 0.151, "Support face"),
    ]:
        color = INK if k == 12 else RED
        note(
            0.457,
            y + 0.154,
            f"Layer {k + round(RAIL_BED / 0.2)}    /    {title}",
            10,
            color,
            True,
        )
        ax = fig.add_axes((0.456, y, 0.495, 0.133), aspect="equal")
        ax.set(xlim=(36.3, 86.1), ylim=(-4.8, 4.8))
        ax.axis("off")
        # Use real XY path centerlines. Increasing X on the chart goes
        # from the cable guide toward the trigger. Omit travel and priming.
        selected = leg[np.isclose(leg[:, 4], RAIL_BED + k * 0.2)]
        p = selected[:, :4].reshape(-1, 2, 2)
        # Rotate the drawing as a whole to keep the outside walls of the
        # full-width middle layer visible without changing their proportions.
        theta = np.radians(1.7)
        c, s = np.cos(theta), np.sin(theta)
        segments = np.stack([-p[:, :, 1] - 56, p[:, :, 0] + 11.96], axis=2)
        segments = segments @ np.array([[c, s], [-s, c]]) + [56, 0]
        assert np.any(selected[:, 8] == RED_SLOT) == (k != 12), (
            "Expected both red faces"
        )
        colors = [
            RED if s == RED_SLOT else INK if r > 0 else "#86949c"
            for s, r in selected[:, [8, 7]]
        ]
        ax.add_collection(
            LineCollection(segments, colors=colors, linewidths=1.05, capstyle="round")
        )
        ax.plot(
            [56 + 6 * s, 56 - 6 * s],
            [-6 * c, 6 * c],
            ls=(0, (2, 3)),
            lw=0.9,
            color="#6e858c",
        )
    note(0.460, 0.127, "Guide end", 9, GRAY)
    note(0.946, 0.127, "Trigger end", 9, GRAY, ha="right")
    note(
        0.045,
        0.076,
        "CAD section at 56 mm below the axle. Path views show the sliced extrusion centerlines.",
        9,
        GRAY,
    )
    note(
        0.045,
        0.037,
        "Tabletop prototype only. The slice cannot establish bond strength or durability.",
        9,
        RED,
        True,
    )
    fig.savefig(OUTPUT, dpi=150)


def thumb_sections():
    """Same-scale transverse sections. Positive Y points toward the trigger."""
    from .model import thumb_bridge, thumb_y

    fig = Figure(figsize=(12, 4.85), facecolor=PAPER)
    fig.text(
        0.043,
        0.911,
        "TOYTEM   /   RED V3.10      •      FRAME 01     /     SECTIONS AT THE SAME SCALE",
        color=RED,
        size=9,
        weight="bold",
    )
    fig.text(
        0.043, 0.776, "From round tube to thumb rest", color=INK, size=22, weight="bold"
    )
    fig.text(
        0.043,
        0.702,
        "Each cut is perpendicular to the axle. The thumb rests against the smooth lower edge.",
        color=GRAY,
        size=11,
    )
    for k, (z, heading) in enumerate(
        [(18, "Beside the eye"), (12, "At the transition"), (0, "At the center")]
    ):
        start = 0.024 + 0.317 * k
        fig.text(
            start + 0.157, 0.59, heading, ha="center", size=12, weight="bold", color=INK
        )
        ax = fig.add_axes((start, 0.10, 0.314, 0.455), aspect="equal")
        ax.axis("off")
        ax.set(xlim=(-6.35, 6.35), ylim=(-4.82, 2.65))
        (ring,) = thumb_bridge().slice(z).to_polygons()
        x, y = ring.T
        y = y - thumb_y(z)
        ax.fill(x, y, fc=INK, lw=0)
        a, b = x.min(), x.max()
        for edge in (a, b):
            ax.plot(
                [edge, edge],
                [-3.42, y[np.abs(x - edge).argmin()] - 0.22],
                color=GRAY,
                lw=0.75,
            )
        ax.annotate(
            "",
            (a, -3.15),
            (b, -3.15),
            arrowprops={
                "arrowstyle": "<->",
                "color": RED,
                "shrinkA": 0,
                "shrinkB": 0,
                "lw": 1.05,
            },
        )
        ax.text(
            0,
            -4.0,
            f"{b - a:.2f} mm",
            ha="center",
            va="center",
            size=11.5,
            color=RED,
            weight="bold",
        )
        fig.text(
            start + 0.157,
            0.06,
            "On centerline" if z == 0 else f"{z} mm from center",
            ha="center",
            color=GRAY,
            size=9,
        )
    fig.savefig(OUTPUT.with_name("thumb-sections.png"), dpi=155)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
    thumb_sections()
