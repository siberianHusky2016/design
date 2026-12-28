"""Draw a section through the actual liner and two layers from the D07 trial."""

import matplotlib as mpl
import numpy as np

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle, Polygon

from . import cam
from . import cover as c

INK = "#142F4B"
BLUE = "#1555B4"
SLATE = "#425D73"
ORANGE = "#BA570C"
PAPER = "#F2F6FA"
BLACK = "#252932"


def _fill(ax, cross, color, background="white"):
    """Draw the outer contour before its holes."""
    rings = cross.to_polygons()
    for a in sorted(rings, key=lambda a: -abs(np.ptp(a[:, 0]) * np.ptp(a[:, 1]))):
        area = np.sum(a[:, 0] * np.roll(a[:, 1], -1) - a[:, 1] * np.roll(a[:, 0], -1))
        ax.add_patch(Polygon(a, fc=color if area > 0 else background, ec="none"))


def _section(ax):
    # Project a pair of leads from opposite sides onto a central longitudinal cut.
    # The second pair is behind the section on the other face of the liner.
    ax.set(xlim=(22, 86), ylim=(-14, 14))
    ax.axhspan(-14, 14, color=PAPER)
    transform = [[0, -1, 0, 0], [0, 0, 1, 0], [-1, 0, 0, 0]]
    cover = c.sleeve(c.INSTALLED).rotate((-90, 0, 0)).translate((0, -cam.BAR, 0))
    for part, color in [(cam.guide(), BLUE), (cam.trigger(), BLACK), (cover, BLACK)]:
        _fill(ax, part.transform(transform).slice(0.0), color, PAPER)
    _fill(ax, cam.bridge().transform(transform).slice(0.0), "#DCE5EE")
    ax.text(
        54,
        0,
        "Stationary spine",
        ha="center",
        va="center",
        color=SLATE,
        weight="bold",
        fontsize=9.1,
    )
    for side, color in [(-1, "#00927D"), (1, "#EF8B2E")]:
        xyz, _ = cam.lead(0, side, 1)
        lines = xyz[xyz[:, 1] < -15]
        for hue, width in [("white", 3.1), (color, 1.5)]:
            ax.plot(-lines[:, 1], lines[:, 2], lw=width, c=hue, solid_capstyle="round")
        _fill(ax, cam.splice(0, side).transform(transform).slice(0.0), SLATE)
    ax.annotate(
        "",
        xy=(cam.TOP, 11),
        xytext=(cam.BAR, 11),
        arrowprops={
            "arrowstyle": "<->",
            "shrinkA": 0,
            "shrinkB": 0,
            "color": SLATE,
            "lw": 0.75,
        },
    )
    ax.text(
        (cam.TOP + cam.BAR) / 2,
        11,
        "27.60 mm fitted",
        color=INK,
        fontsize=9.3,
        ha="center",
        va="center",
        weight="bold",
        bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 2},
    )
    for x in (cam.TOP, cam.BAR):
        ax.plot([x, x], [9.6, 12.2], lw=0.55, color=SLATE)


def guide(out, report, paths):
    stats = report["slice"]
    seconds = round(stats["estimate_seconds"])
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    page = fig.add_axes([0, 0, 1, 1], xlim=(0, 210), ylim=(297, 0))
    page.axis("off")

    def text(x, y, body, size=9.3, color=INK, strong=False, align="left"):
        page.text(
            x,
            y,
            body,
            fontsize=size,
            color=color,
            va="center",
            ha=align,
            weight="bold" if strong else "normal",
        )

    def rule(y):
        page.plot([13, 197], [y, y], lw=0.65, c="#B8C7D5")

    def panel(x, y, w, h):
        ax = fig.add_axes(
            [(x - w / 2) / 210, (297 - y - h / 2) / 297, w / 210, h / 297]
        )
        ax.set_aspect("equal")
        ax.axis("off")
        return ax

    text(13, 11, "BLOCKDIAMOND     /     B4     /     STUDY 04", 8.4, BLUE, True)
    text(197, 11, "D07     /     BLACK PETG", 8.4, SLATE, True, "right")
    rule(16)
    text(12.5, 25, "Fit the spiral over the cable guide", 18.5, INK, True)
    text(
        13,
        34,
        "The bonded guide and trigger move together. The spiral stays the same length as you pull.",
        9.6,
        SLATE,
    )
    _section(panel(105, 80, 184, 80.5))
    for x, s, col in [
        (39, "03   Cable guide", BLUE),
        (109, "13   Spiral protector", INK),
        (171, "05   Trigger", INK),
    ]:
        text(x, 126, s, 9.1, col, True, "center")
    text(
        13,
        133,
        "The section highlights the guide in blue. Two of the four cables are shown running to crimps under the trigger.",
        8.6,
        SLATE,
    )
    rule(139)
    text(13, 147, "Print on the long flat", 13.4, INK, True)
    text(
        197,
        147,
        f"A1    /    {seconds // 60} min {seconds % 60:02d} s    /    {stats['estimate_g']:.2f} g    /    1 part",
        9.3,
        BLUE,
        True,
        "right",
    )
    text(
        13,
        154,
        "Open the D07 project at full size. Keep the saved orientation, four walls, and no supports or brim.",
        9.1,
        SLATE,
    )
    for x, z, name, note in [
        (42, 0.2, "Layer 1  ·  Bed contact", "Five separate bands"),
        (
            106,
            c.BED_FLAT + c.ROOF + 0.2,
            "Layer 73  ·  Bore roof",
            f"{report['roof_span_mm']:.2f} mm bridge span",
        ),
    ]:
        ax = panel(x, 178.5, 59, 37)
        ax.set(xlim=(-15, 15), ylim=(-9.5, 9.5))
        layer = [p for p in paths if abs(p[4] - z) < 0.001]
        lines = [[[a, b], [u, v]] for a, b, u, v, *_ in layer]
        hues = [
            ORANGE
            if z > 1 and min(a[1], b[1]) < c.BRIDGE and max(a[1], b[1]) > -c.BRIDGE
            else BLUE
            for a, b in lines
        ]
        ax.add_collection(
            LineCollection(lines, colors=hues, linewidths=0.86, capstyle="round")
        )
        text(x, 201, name, 9.1, INK, True, "center")
        text(x, 207, note, 8.6, SLATE, False, "center")
    ax = panel(170, 178.5, 48, 38)
    ax.set(xlim=(-10.2, 10.2), ylim=(-9.0, 9.2))
    _fill(ax, c.sleeve().slice(0.4), BLACK)
    ax.add_patch(Circle((0, 0), c.GUIDE / 2, fc="#BDD9FA", ec=BLUE, lw=0.8))
    ax.plot([-9.2, 9.2], [-c.BED_FLAT] * 2, color=ORANGE, lw=1.25)
    ax.plot([-c.BRIDGE, c.BRIDGE], [c.ROOF] * 2, color=ORANGE, lw=1.25)
    ax.text(
        0, 0, "Ø11.6", ha="center", va="center", color=BLUE, fontsize=9.2, weight="bold"
    )
    text(170, 201, "End view  ·  Guide fit", 9.1, INK, True, "center")
    text(170, 207, "Ø12.6 bore  /  Ø16.8 outside", 8.6, SLATE, False, "center")
    rule(214)
    text(13, 222, "Test the fit before threading the cables", 13.1, INK, True)
    for i, line in enumerate(
        [
            "Let the part cool. Check the bore for sag and the helical slit for fused turns or loose strands.",
            "Slide it over part 03 by hand. Check both end rims for seam bumps. Do not force the fit.",
            "Seat the two ends. The 28.40 mm sleeve shortens by 0.80 mm to fit between the two shoulders.",
            "After assembly, pull the trigger. Both rims should stay seated. Check that the O-rings reopen the lobes.",
        ],
        1,
    ):
        text(13, 224 + 7 * i, f"{i:02d}", 8.8, BLUE, True)
        text(22, 224 + 7 * i, line, 9.1)
    rule(259)
    text(
        13,
        266,
        f"The sliced paths leave a Ø{stats['sampled_bore_clear_diameter_mm']:.2f} mm opening. Check the actual print for shrinkage and bridge sag.",
        8.7,
        SLATE,
    )
    text(
        13,
        272,
        "The old Ø9.6 mm sleeve will not fit. Use part 13 from this revision. Physical fit remains untested.",
        8.7,
        SLATE,
    )
    text(
        13,
        278,
        f"Bambu Studio {stats['studio_version']}    /    0.4 mm nozzle    /    0.20 mm layers    /    PETG Basic    /    textured PEI",
        8.4,
        SLATE,
    )
    text(
        13,
        288,
        "Tabletop souvenir only. Never use for climbing or load support.",
        9.2,
        INK,
        True,
    )
    fig.savefig(
        out / "cover-guide.pdf", metadata={"CreationDate": None, "ModDate": None}
    )
    fig.savefig(out / "cover-guide.png", dpi=170)
    plt.close(fig)
