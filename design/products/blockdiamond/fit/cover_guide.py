"""Render longitudinal cuts and the actual J07 trial paths on a single A4 sheet."""

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle

from ..direct.cover_guide import BLACK, BLUE, INK, ORANGE, PAPER, SLATE, _fill
from . import cam
from . import cover as c

TEAL = "#008678"
AMBER = "#D7730D"


def _section(ax, t):
    """Show the x=0 section and project the two forward strands into the cut."""
    travel = cam.travel(t)
    grip = cam.BAR + travel
    length = grip - cam.TOP
    ax.set(xlim=(17, 103), ylim=(-12.5, 12.5))
    ax.axhspan(-13, 13, color=PAPER)
    cut = [[0, -1, 0, 0], [0, 0, 1, 0], [-1, 0, 0, 0]]
    spring = c.sleeve(length).rotate((-90, 0, 0)).translate((0, -grip, 0))
    guide = cam.guide().transform(cut).slice(0)
    _fill(ax, guide, BLUE, PAPER)
    for part, color in [
        (cam.trigger().translate((0, -travel, 0)), BLACK),
        (spring, BLACK),
        (cam.bridge(), "#D7E2EB"),
        (cam.upper_pin(), "#85A7CA"),
    ]:
        _fill(ax, part.transform(cut).slice(0), color, PAPER)
    ax.text(
        cam.ANCHOR,
        0,
        "Pin",
        ha="center",
        va="center",
        weight="bold",
        fontsize=7.6,
        color=INK,
    )
    ax.text(
        (cam.TOP + grip) / 2,
        0,
        "Fixed rail",
        ha="center",
        va="center",
        fontsize=8.6,
        color=SLATE,
    )
    for side, hue in [(-1, TEAL), (1, AMBER)]:
        xyz, _ = cam.lead(t, side, 1)
        path = xyz[xyz[:, 1] < -14]
        for color, width in [("white", 3.1), (hue, 1.55)]:
            ax.plot(-path[:, 1], path[:, 2], lw=width, c=color, solid_capstyle="round")
        _fill(ax, cam.splice(t, side).transform(cut).slice(0), SLATE)
    for end in [cam.TOP, grip]:
        ax.plot([end, end], [9.65, 11.9], lw=0.6, color=SLATE)
        # Indicate adhesive on the mating annulus only.
        for side in [-1, 1]:
            ax.plot([end, end], [side * 5.8, side * 7.04], lw=2.2, color="#CC355A")
    ax.annotate(
        "",
        xy=(cam.TOP, 10.8),
        xytext=(grip, 10.8),
        arrowprops={
            "arrowstyle": "<->",
            "shrinkA": 0,
            "shrinkB": 0,
            "color": SLATE,
            "lw": 0.8,
        },
    )
    ax.text(
        (cam.TOP + grip) / 2,
        10.8,
        f"{length:.2f} mm",
        color=INK,
        fontsize=9.0,
        ha="center",
        va="center",
        weight="bold",
        bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 1.5},
    )
    ax.text(
        (cam.TOP + grip) / 2,
        -10.6,
        f"{c.gap(length):.2f} mm between turns",
        fontsize=8.2,
        color=SLATE,
        ha="center",
        va="center",
    )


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

    text(13, 11, "BLOCKDIAMOND     /     B4     /     STUDY 10", 8.4, BLUE, True)
    text(197, 11, "J07     /     BLACK PETG", 8.4, SLATE, True, "right")
    rule(16)
    text(12.5, 25, "A slim rectangular spiral", 17, INK, True)
    text(
        13,
        34,
        "Both ends match the new guide and trigger. The sections show two of the four wires, with the fixed rail in gray.",
        9.25,
        SLATE,
    )
    for t, y, caption in [(0.0, 68, "RELEASED"), (1.0, 129, "PULLED")]:
        text(13, y - 29, caption, 8.2, BLUE, True)
        text(
            197,
            y - 29,
            f"Trigger travel   {cam.travel(t):.2f} mm",
            8.2,
            SLATE,
            True,
            "right",
        )
        _section(panel(105, y, 184, 53.5), t)
    page.plot([13.5, 17], [160.5, 160.5], color="#CC355A", lw=2.4)
    text(
        20,
        160.5,
        "Bond the flat end faces only. Keep adhesive off the ribs, rail and cable passages.",
        9.2,
        INK,
        True,
    )
    rule(166.5)
    text(13, 174, "Print on the long flat", 13.4, INK, True)
    text(
        197,
        174,
        f"A1    /    {seconds // 60} min {seconds % 60:02d} s    /    {stats['estimate_g']:.2f} g    /    1 part",
        9.3,
        BLUE,
        True,
        "right",
    )
    text(
        13,
        181,
        "Use J07 at 100% in black PETG. Keep the saved orientation, aligned seam and 0.20 mm layers. No brim or supports.",
        8.65,
        SLATE,
    )
    # In this view the short bed flat is at the bottom. This face points
    # toward the screw heads (+Z) after the sleeve is on the rail.
    ax = panel(42, 203, 48, 36)
    ax.set(xlim=(-10.6, 10.6), ylim=(-9.5, 9.5))
    _fill(ax, c.body_section(), BLACK)
    _fill(ax, cam.bridge().rotate((90, 0, 0)).slice(-53), "#B4C9DF")
    for side in (-1, 1):
        for sign in (-1, 1):
            ax.add_patch(
                Circle(
                    (sign * cam.LANE_X, side * cam.LANE_Z),
                    cam.wire.WIRE / 2,
                    fc=TEAL if side < 0 else AMBER,
                )
            )
    ax.plot([-c.BRIDGE, c.BRIDGE], [c.ROOF] * 2, color=ORANGE, lw=1.8)
    ax.plot([-3.02, 3.02], [-c.BED_FLAT] * 2, color=ORANGE, lw=1.8)
    text(42, 224, "10.0 × 14.2 mm", 9.0, INK, True, "center")
    text(
        42,
        230,
        f"{stats['minimum_wire_gap_mm']:.2f} mm minimum wire gap",
        8.4,
        SLATE,
        False,
        "center",
    )

    for x, z, title, note, color in [
        (105, 0.2, "First layer", "Keep all nine bands separate", BLUE),
        (
            168,
            c.BED_FLAT + c.ROOF + 0.2,
            "Bore roof",
            f"Inspect the {2 * c.BRIDGE:.1f} mm bridge for sag",
            TEAL,
        ),
    ]:
        ax = panel(x, 203, 57, 34)
        ax.set(xlim=(-17.7, 17.7), ylim=(-7.0, 7.0))
        layer = [p for p in paths if abs(p[4] - z) < 0.001]
        ax.add_collection(
            LineCollection(
                [[[s[0], s[1]], [s[2], s[3]]] for s in layer],
                colors=[ORANGE if s[-1] == "Bridge" else color for s in layer],
                linewidths=0.88,
                capstyle="round",
            )
        )
        text(x, 224, title, 9.0, INK, True, "center")
        text(x, 230, note, 8.4, SLATE, False, "center")
    rule(236)
    text(13, 244, "Check the extension before final assembly", 12.5, INK, True)
    for i, line in enumerate(
        [
            "Face the long bed flat toward the screw heads. Check that each end seats fully with the wires clear.",
            "Keep both ends parallel. Extend to 36, 40, 44 and 47.17 mm. Stop for cracks, white spots or permanent stretch.",
            "Check all four wire paths before you bond the ends. After the adhesive cures, test each lobe for a full return.",
        ],
        1,
    ):
        text(13, 245 + 7 * i, f"{i:02d}", 8.8, BLUE, True)
        text(22, 245 + 7 * i, line, 8.8)
    rule(272)
    text(
        13,
        279,
        f"Sliced cuff to nominal socket clearance is {stats['minimum_nominal_socket_gap_mm']:.2f} mm. Allow for shrinkage, bead variation and sag.",
        8.6,
        SLATE,
    )
    text(
        13,
        288,
        "Unprinted tabletop souvenir. Never use for climbing or load support.",
        9,
        INK,
        True,
    )
    fig.savefig(
        out / "cover-guide.pdf", metadata={"CreationDate": None, "ModDate": None}
    )
    fig.savefig(out / "cover-guide.png", dpi=170)
    plt.close(fig)
