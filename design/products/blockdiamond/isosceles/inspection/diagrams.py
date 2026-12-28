"""Teaching diagrams derived from the Study 07 motion, guard and axial sections."""

import subprocess
from functools import lru_cache

import matplotlib as mpl
import numpy as np

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, PathPatch
from matplotlib.path import Path
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from ... import model as m
from ...rings import head as h
from .. import cam, trim
from .geometry import ANCHOR, AXLE, OUT, axial, lobe, ring, trail

PAPER = "#f9faf8"
INK = "#132f43"
MUTED = "#475f71"
GREY = "#dce4ea"
FAINT = "#e9eef2"
BLUE = "#1a5fa5"
DARK = "#153c63"
TEAL = "#057b74"
ORANGE = "#e66a16"
RUST = "#9a410b"
SLATE = "#263849"
RULE = "#b9c9d4"
mpl.rcParams.update(
    {"pdf.fonttype": 42, "font.family": "DejaVu Sans", "svg.fonttype": "none"}
)


def text(ax, x, y, s, pt=12, color=INK, bold=False, ha="left", **kwargs):
    return ax.text(
        x,
        y,
        s,
        fontsize=pt,
        color=color,
        fontweight="bold" if bold else "normal",
        va="center",
        ha=ha,
        zorder=50,
        **kwargs,
    )


def line(ax, xy, c=MUTED, w=0.9, style="-", z=30):
    ax.plot(
        *zip(*xy),
        color=c,
        lw=w,
        ls=style,
        zorder=z,
        solid_capstyle="round",
        solid_joinstyle="round",
    )


def poly(ax, obj, face, edge="none", lw=0.8, z=2, style="-"):
    for piece in getattr(obj, "geoms", [obj]):
        if not isinstance(piece, Polygon) or piece.is_empty:
            continue
        g = orient(piece)
        p = Path.make_compound_path(
            *[Path(np.array(r.coords), closed=True) for r in (g.exterior, *g.interiors)]
        )
        ax.add_patch(
            PathPatch(
                p,
                facecolor=face,
                edgecolor=edge,
                lw=lw,
                zorder=z,
                linestyle=style,
                joinstyle="round",
            )
        )


def dot(ax, x, y, r, face, edge="none", z=25, lw=1):
    ax.add_patch(Circle((x, y), r, fc=face, ec=edge, lw=lw, zorder=z))


def canvas(w, h):
    fig = plt.figure(figsize=(w / 100, h / 100), facecolor=PAPER)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, w), ylim=(h, 0))
    ax.set_axis_off()
    return fig, ax


def save(fig, name):
    OUT.mkdir(exist_ok=True, parents=True)
    for ext in ("png", "svg", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=170, facecolor=PAPER)
    plt.close(fig)


def cad(obj, x, y, k):
    return affinity.affine_transform(obj, [k, 0, 0, -k, x, y])


def side(ax, x, y, k, t, show_lobe=True):
    P = lambda a, b: (x + k * a, y - k * b)
    if show_lobe:
        poly(ax, cad(lobe(t), x, y, k), "#c7dff6", BLUE, 1.2)
    poly(ax, cad(trim.shield(), x, y, k), "none", "#7c91a2", 1.15, 4, (0, (4, 3)))
    for xx in (-m.HALF, m.HALF):
        dot(ax, *P(xx, 0), k * 3.5, "#e1e9f0", "#6a8396", 6)
        dot(ax, *P(xx, 0), k * 2.15, PAPER, "#73899d", 7)
    dot(ax, *P(*AXLE), k * 0.65, BLUE, "none", 8)
    line(ax, [P(*AXLE), P(*h.stud(t))], BLUE, 1.0, (0, (3, 3)), 9)
    poly(ax, cad(ring(t), x, y, k), ORANGE, RUST, 0.58, 14)
    dot(ax, *P(*h.stud(t)), k * h.LIP_D / 2, TEAL, PAPER, 16, 1.3)
    dot(ax, *P(*h.stud(t)), k * h.STUD_D / 2, "#b4e6df", TEAL, 17, 0.8)
    dot(ax, *P(*h.stud(t)), k * 0.46, TEAL, "none", 18)
    return P


def motion():
    fig, ax = canvas(1200, 626)
    text(ax, 28, 33, "Where the outer O-ring travels", 20, INK, True)
    text(
        ax,
        1171,
        34,
        "B4   /   SCREW SIDE   /   1 OF 4 LOBES",
        10.2,
        MUTED,
        True,
        "right",
    )
    line(ax, [(28, 64), (1172, 64)], RULE, 0.8)
    for j, lab in enumerate(["Released", "Full pull", "Entire stroke"]):
        text(ax, 29 + j * 398, 97, lab, 15, INK, True)
    for j in (1, 2):
        line(ax, [(j * 398 + 1, 84), (j * 398 + 1, 593)], RULE, 0.75)
    k = 8.1
    for j, pose in enumerate([0, 1]):
        x, y = 191 + j * 398, 293
        P = side(ax, x, y, k, pose)
        tip = P(*h.stud(pose))
        if j == 0:
            line(ax, [P(-6.6, 0), P(-13.5, 0), P(-16, 2.7), P(-20, 2.7)], DARK, 1)
            text(ax, x - k * 20, y - 4.35 * k, "Pivot", 11.1, DARK, True)
            line(ax, [P(6.6, 0), P(10, 0), P(15, -11.4), P(22, -11.4)], INK, 1.0)
            text(
                ax, x + k * 22, y + 13.5 * k, "Fixed bushing", 10.8, INK, True, "right"
            )
            line(
                ax, [(tip[0] - 10, tip[1] + 8), P(-5, -15.1), P(-20, -15.1)], TEAL, 1.05
            )
            text(ax, x - k * 20, y + 17.4 * k, "Moving stud", 11, TEAL, True)
        else:
            a = P(*h.stud(0))
            line(
                ax,
                [P(*h.stud(t)) for t in np.linspace(0, 0.72, 27)],
                TEAL,
                1.3,
                (0, (2.5, 2)),
            )
            dot(ax, *a, k * 2.4, "none", TEAL, 21, 1.15)
            ax.annotate(
                "",
                xy=P(*h.stud(0.785)),
                xytext=P(*h.stud(0.63)),
                arrowprops={"arrowstyle": "-|>", "lw": 1.5, "color": TEAL},
                zorder=30,
            )
            line(ax, [P(-6.6, 0), P(-15.6, 0), P(-17.0, 2)], DARK, 1)
            text(ax, x - k * 20, y - 4 * k, "Pivot", 11, DARK, True)
        text(
            ax,
            28 + j * 398,
            551,
            ["The ring pulls on the lobe stud.", "The stud swings left and down."][j],
            12.2,
            INK,
            True,
        )
        text(
            ax,
            28 + j * 398,
            580,
            f"O-ring path   {h.path_length(pose):.1f} mm",
            11.9,
            MUTED,
        )
    x, y = 956, 239
    k = 8.9
    poly(ax, cad(trim.shield(), x, y, k), "#e3e9ed", "#7991a2", 1.05, 2)
    poly(ax, cad(trail().simplify(0.006), x, y, k), "#f7b478", RUST, 0.95, 3)
    poly(ax, cad(trim.crown(), x, y, k), SLATE, "none", 0, 6)
    for cx in (-m.HALF, m.HALF):
        dot(ax, x + k * cx, y, k * 3.3, "#afbbc3", "#6e8292", 7, 1)
        dot(ax, x + k * cx, y, k * 1.6, "#7991a2", "none", 8)
    text(ax, x, 146, "Axle bar", 11.4, SLATE, True, "center")
    line(ax, [(x, 160), (x, 197)], SLATE, 1)
    end = y - k * trail().bounds[1]
    toe = y - k * trim.shield().bounds[1]
    for y0 in [y, end, toe]:
        line(
            ax,
            [(x + (112 if y0 == y else 0), y0), (1118, y0)],
            MUTED,
            0.85,
            (0, (3, 2)),
        )
    for a, b, lab, c in [(y, end, "15.9 mm", RUST), (end, toe, "11.5 mm", INK)]:
        line(ax, [(1112, a), (1112, b)], c, 1)
        for yy in (a, b):
            line(ax, [(1106, yy), (1118, yy)], c, 1.2)
        text(ax, 1125, (a + b) / 2, lab, 10.3, c, True, ha="center", rotation=90)
    text(ax, 823, 447, "Extra tip", 11.3, MUTED, False)
    line(ax, [(896, 447), (948, 447)], MUTED, 0.9)
    dot(ax, 948, 447, 2.4, MUTED, "none", 48)
    extension = trim.shield() - trim.crown()
    pct = (trail() & extension).area / extension.area
    text(ax, 824, 551, f"{pct:.0%} of the added face area", 12.2, INK, True)
    text(ax, 824, 580, "overlaps the ring or stud during motion.", 11.2, MUTED)
    save(fig, "sweep")


@lru_cache(None)
def section(t=0.5):
    """Cut perpendicular to the center-to-center line through the stud."""
    s = h.stud(t)
    v = np.asarray(ANCHOR) - s
    x, y = v / np.linalg.norm(v)
    frame = np.array(
        [[-y, x, 0.0, 0.0], [0.0, 0.0, 1.0, -axial()["lobe_face"]], [x, y, 0.0, 0.0]]
    )
    result = {}
    for p in cam.head_parts(t):
        if p.side != 1 or not (p.sign == 1 or p.label.startswith("11_")):
            continue
        sect = p.geom.translate((-s[0], -s[1], 0.0)).transform(frame).slice(0.0)
        result[p.label] = [
            Polygon(r).intersection(box(-4.0, -1.16, 4.0, 4.10))
            for r in sect.to_polygons()
        ]
    assert len(result["19_return"]) == 2
    return result


def cutaway():
    fig, ax = canvas(1200, 650)
    text(ax, 28, 32, "What keeps the ring on the stud?", 19.8, INK, True)
    text(ax, 1171, 34, "B4   /   SECTION THROUGH THE STUD", 10.3, MUTED, True, "right")
    line(ax, [(28, 64), (1172, 64)], RULE, 0.8)
    text(ax, 30, 99, "Cut location", 14.5, INK, True)
    text(ax, 454, 99, "Looking across the stud", 14.5, INK, True)
    line(ax, [(410, 88), (410, 548)], RULE, 0.85)
    px, py = 191, 286
    k = 8.2
    P = side(ax, px, py, k, 0.5)
    s = h.stud(0.5)
    a = np.array(ANCHOR) - s
    a = np.array([-a[1], a[0]]) / np.linalg.norm(a)
    for sign in [-1, 1]:
        end = P(*(s + a * sign * 8.0))
        line(ax, [P(*s), end], INK, 1.3, (0, (4, 2)))
        pos = P(*(s + a * sign * 9.8))
        dot(ax, *pos, 11, INK, "none", 31)
        text(ax, *pos, "A", 10.5, "white", True, "center")
    text(ax, 190, 540, "Half pull · outer lobe", 11, MUTED, False, "center")
    x, y = 766, 440
    sc = 67
    Z = lambda a, b: (x + sc * a, y - sc * b)
    for key, objs in section().items():
        fc, ec = {
            "06_right": ("#c5dcf3", BLUE),
            "11_head_cap": (SLATE, SLATE),
            "19_return": ("#ff913b", RUST),
        }[key]
        for shape in objs:
            poly(ax, cad(shape, x, y, sc), fc, ec, 1.25, 4)
    text(ax, x, 207, "Triangular shield", 13, "#ffffff", True, "center")
    text(ax, x, 474, "Outer lobe", 12.4, DARK, True, "center")
    text(ax, x, 355, "Stud", 12.5, DARK, True, "center")
    line(ax, [Z(-1.7, 2.34), Z(-3.20, 2.34), Z(-3.62, 2.05)], BLUE, 1.1)
    text(ax, 461, 318, "Lip", 11.6, DARK, True)
    dot(ax, *Z(-1.7, 2.34), 2.55, BLUE, "none", 42)
    line(ax, [Z(2.42, 1.22), Z(3.2, 1.22), Z(3.9, 0.8), Z(5.73, 0.8)], RUST, 1.15)
    text(ax, 1152, 412, "O-ring", 12, RUST, True, "right")
    dot(ax, *Z(2.42, 1.22), 2.6, RUST, "none", 42)
    for h0 in (2.50, 2.85):
        line(ax, [Z(1.2, h0), Z(4.26, h0)], "#58718b", 0.85, (0, (3, 2)))
    line(ax, [Z(4.14, 2.50), Z(4.14, 2.85)], TEAL, 1.6)
    for h0 in (2.50, 2.85):
        line(ax, [Z(4.05, h0), Z(4.23, h0)], TEAL, 1.6)
    text(ax, 1062, 250, "0.35 mm", 12.9, TEAL, True)
    text(ax, 1062, 273, "nominal gap", 10.8, MUTED)
    text(
        ax,
        773,
        540,
        "A–A   ·   One O-ring crosses the section twice.",
        11.5,
        MUTED,
        False,
        "center",
    )
    line(ax, [(28, 570), (1172, 570)], RULE, 0.8)
    text(
        ax,
        28,
        597,
        "The lip holds the ring on the stud. The shield may help if the ring lifts.",
        13.2,
        INK,
        True,
    )
    text(
        ax,
        28,
        625,
        "The gap varies from 0.20 to 0.50 mm with lobe play. The rubber is 1 mm thick. Retention still needs a physical test.",
        11.35,
        MUTED,
    )
    save(fig, "section")


def booklet():
    # The matching rendered views come from inspection.render.
    subprocess.run(
        [
            "pdfunite",
            OUT / "art/guard.pdf",
            OUT / "art/exploded.pdf",
            OUT / "sweep.pdf",
            OUT / "section.pdf",
            OUT / "B4-guard-inspection.pdf",
        ],
        check=True,
    )


if __name__ == "__main__":
    motion()
    cutaway()
    if (OUT / "art/guard.pdf").is_file() and (OUT / "art/exploded.pdf").is_file():
        booklet()
