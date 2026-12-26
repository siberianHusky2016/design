"""Draw the V4.1 reference chart and unloaded spring study from the release and CAD.

Run as python -m cams.Toytem.docs.v4.figures from the repository root.
The mass inputs belong to the V4.1 Bambu Studio slices, not future CAD revisions.
"""

import json
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from scipy.optimize import brentq

from design.products.toytem import motion
from design.products.toytem.parts import spring
from design.products.toytem.parts.geometry import rot
from shared.cams.paths import ROOT

HERE = Path(__file__).resolve().parent
RELEASE = ROOT / "releases/toytem/v4.1"
INK, MUTED, GRID = "#152933", "#42596a", "#d7e1e6"
TEAL, ORANGE = "#167467", "#DA5D11"

# Totem MT, Totem Cam, Specs. https://www.totemmt.com/product/totem-cam/
CATALOG = [
    ("0.50", "Black", "#30373f", 11.7, 18.9),
    ("0.65", "Blue", "#2364c4", 13.8, 22.5),
    ("0.80", "Yellow", "#efbb20", 17, 27.7),
    ("1.00", "Purple", "#8053ad", 20.9, 34.2),
    ("1.25", "Green", "#128058", 25.7, 42.3),
    ("1.50", "Red", "#cd3440", 31.6, 52.2),
    ("1.80", "Orange", "#ed7620", 39.7, 64.2),
]


def canvas(title, caption):
    fig = Figure(figsize=(13.4, 7), dpi=160)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    ax.set(xlim=(0, 1340), ylim=(700, 0))

    def label(x, y, text, size=12, color=INK, bold=False, align="left"):
        ax.text(
            x,
            y,
            text,
            ha=align,
            va="center",
            weight="bold" if bold else "normal",
            fontsize=size,
            color=color,
        )

    label(45, 42, "TOYTEM    /    V4.1", 11, MUTED, True)
    label(1295, 42, "TABLETOP PROTOTYPES ONLY", 10, MUTED, True, "right")
    label(45, 92, title, 23, bold=True)
    label(45, 139, caption, 13, MUTED)
    ax.plot([45, 1295], [645, 645], color=GRID, lw=1)
    return fig, ax, label


def sizes():
    kits = {}
    for path in RELEASE.glob("*/kit.json"):
        data = json.loads(path.read_text())
        kits[data["spec"]["size"]] = data
    assert len(kits) == 3
    fig, ax, label = canvas(
        "Where the three toys fit in Totem’s range",
        "Bars show Totem’s published spans. White marks show the fully pulled Toytem heads.",
    )
    for left, name in [
        (45, "TOTEM"),
        (193, "SIZE"),
        (286, "OPENING   /   MM"),
        (852, "TOTEM   /   MM"),
        (1036, "TOYTEM   /   MM"),
    ]:
        label(left, 190, name, 11, MUTED, True)
    ax.add_patch(Rectangle((32, 433), 1276, 175, color="#eef3f6", lw=0))

    def axis(mm):
        return 286 + (mm - 10) * 9.4

    for tick in range(10, 66, 10):
        ax.plot([axis(tick)] * 2, [209, 609], color=GRID, lw=0.8)
        label(axis(tick), 625, str(tick), 10, MUTED, align="center")
    for index, (size, name, color, lo, hi) in enumerate(CATALOG):
        y = 233 + index * 57.5
        ax.scatter([54], [y], s=110, c=color, lw=0)
        label(77, y, name, bold=True)
        label(193, y, size)
        ax.plot([axis(lo), axis(hi)], [y, y], lw=9, solid_capstyle="round", color=color)
        label(852, y, f"{lo:.1f} – {hi:.1f}")
        if size not in kits:
            label(1036, y, "—", color=MUTED)
            continue
        spec, span = kits[size]["spec"], kits[size]["span_mm"]
        assert spec["reference_mm"] == [lo, hi]
        ax.plot([axis(span["pulled"])] * 2, [y - 5.7, y + 5.7], color="white", lw=1.8)
        ax.scatter([1044], [y], s=110, c=spec["color"], lw=0)
        label(1065, y, spec["name"], bold=True)
        label(1295, y, f"{span['pulled']:.2f} – {span['open']:.2f}", align="right")
    label(45, 671, "Source    /    Totem MT · Totem Cam, Specs", 11, MUTED)
    label(
        1295,
        671,
        "The Toytem 1.25 uses blue PETG in place of green.",
        11,
        INK,
        True,
        "right",
    )
    fig.savefig(HERE / "color-sizes.png")


def angles(pull, extra):
    """Solve the common motion with the same length error in all four cables."""
    t = pull / motion.STROKE
    result = []
    for j in range(2):
        change = motion.lower(t, 0, 1, j) - motion.lower(0, 0, 1, j)
        change += motion.LOWER_MARK - motion.bottom_distance(t, 0, 1, j) - extra
        result.append(
            brentq(
                lambda a, j=j, change=change: (
                    motion.upper_span(0, j) - motion.upper_span(a, j) - change
                ),
                -18,
                80,
            )
        )
    return np.array(result)


def force(width, preload, extra, pull=0):
    """Virtual work at level pull. Return spring force and gravity opposing it, in N."""
    # Orange full kit. Deposit weights and centroids from object extrusion moves,
    # without support or brim, at 1.25 g/cm³. The grip includes 4.579 g of steel.
    mass_g = [11.49484, 11.48008]  # two inner lobes, two outer lobes
    centers_mm = [(4.97238, 0.95298), (-4.99736, 0.88511)]
    grip_g = 12.61923
    a = angles(pull, extra)
    gradient = (
        np.radians(angles(pull + 0.005, extra) - angles(pull - 0.005, extra)) / 0.01
    )
    rise = [h * (rot(h * theta) @ c)[0] for h, theta, c in zip((-1, 1), a, centers_mm)]
    gravity = 0.00981 * (grip_g - mass_g @ (rise * gradient))
    # Subtract modeled rotational play at the hub (2.382°) and tip (1.072°).
    bend = preload + a.sum() - 3.45456

    def energy(degrees):
        delta_k = spring.profile(degrees)[3]
        return np.trapezoid(delta_k**2 * spring.SPEED, spring.Q) / 2

    ei = 1700 * spring.DEPTH * width**3 / 12
    torque = (energy(bend + 0.01) - energy(bend - 0.01)) * ei / np.radians(0.02)
    return 2 * torque * gradient.sum(), gravity


def orange():
    fig, ax, label = canvas(
        "Orange 1.80  /  Spring return at the open stop",
        "The heavier head leaves less force to overcome friction in the last 2 mm of trigger travel.",
    )
    ax.plot([473, 473], [190, 608], color=GRID, lw=1)
    label(45, 196, "FRONT SPRING  /  CURRENT KIT", 11, MUTED, True)
    # Section through the actual strip. Project the raised drive key onto the rim.
    for polygon in spring.spring(spring.PRELOAD).slice(2).to_polygons():
        ax.fill(244 + polygon[:, 0] * 13.7, 405 - polygon[:, 1] * 13.7, color=INK, lw=0)
    tip = np.array(spring.tip_key().exterior.coords)
    ax.fill(244 + tip[:, 0] * 13.7, 405 - tip[:, 1] * 13.7, color="#ff8c35", lw=0)
    label(244, 588, "0.90 mm strip  ·  26° preload", 14, INK, True, "center")
    label(244, 615, "Orange marks the drive key.", 11, MUTED, align="center")
    label(516, 196, "RETURN FORCE AFTER GRAVITY   /   N", 11, MUTED, True)
    for x, color, caption in [
        (516, ORANGE, "Nominal cables"),
        (830, MUTED, "Each cable 0.5 mm longer"),
    ]:
        ax.add_patch(Rectangle((x, 223), 18, 14, color=color, lw=0))
        label(x + 29, 230, caption, 12, MUTED)
    for j, (w, p, caption) in enumerate(
        [(0.9, 26, "Current kit"), (0.95, 26, "Wider strip"), (0.9, 30, "More preload")]
    ):
        y = 310 + j * 120
        label(516, y - 12, caption, 14, INK, True)
        label(516, y + 17, f"{w:.2f} mm  /  {p}°", 12, MUTED)
        for offset, extra, color in [(-15, 0, ORANGE), (15, 0.5, MUTED)]:
            drive, weight = force(w, p, extra)
            net = drive - weight
            length = net * 4100
            ax.add_patch(
                Rectangle((724, y + offset - 10), length, 20, color=color, lw=0)
            )
            label(739 + length, y + offset, f"{net:.3f} N", 13, INK, True)
    label(516, 610, "The two alternatives are simulations only.", 12, MUTED)
    label(
        45,
        671,
        "Head up   /   Assumed PETG modulus 1.7 GPa   /   No friction or creep",
        11,
        MUTED,
    )
    label(
        1295, 671, "Check the physical return after assembly.", 11, INK, True, "right"
    )
    fig.savefig(HERE / "orange-spring.png")


if __name__ == "__main__":
    sizes()
    orange()
