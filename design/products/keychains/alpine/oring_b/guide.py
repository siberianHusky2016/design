"""Draw the A1 layout, O-ring path and assembly order from the Alpine O-ring CAD."""

import matplotlib as mpl
import numpy as np
from shapely import Point

from design.core.geometry import mesh_of, prism
from design.products.toytem.parts.geometry import rot

from ..pull import plate
from . import band
from . import mechanism as m
from .insertion import HOLD, THREAD, thread_shape

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path

mpl.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
ink, sub, line = "#172C38", "#425964", "#BBCACD"
gold, steel, frame, rubber, sleeve, metal = (
    "#EEB346",
    "#94ABB7",
    "#DAE3E6",
    "#F04028",
    "#CAD6DB",
    "#A7B3BD",
)
colors = {
    "Frame": frame,
    "Inner": steel,
    "Outer": gold,
    "O-ring": rubber,
    "Screw": metal,
    "Nut": "#869AAB",
    "Sleeve": sleeve,
}


def text(x, y, s, sz=9, b=False, c=ink, a="left"):
    ax.text(
        x,
        y,
        s,
        fontsize=sz,
        fontweight="bold" if b else "normal",
        color=c,
        ha=a,
        va="center",
        zorder=12,
    )


def rule(x, y, u, v):
    ax.plot([x, u], [y, v], color=line, lw=0.7, zorder=3)


def arrow(x, y, u, v):
    ax.annotate(
        "",
        (u, v),
        (x, y),
        arrowprops={
            "arrowstyle": "->",
            "color": ink,
            "lw": 1.1,
            "shrinkA": 0,
            "shrinkB": 0,
        },
        zorder=10,
    )


def draw(obj, x, y, k, col, depth=None):
    section = obj.project() if depth is None else obj.slice(depth)
    verts = []
    codes = []
    for ring in section.simplify(0.014).to_polygons():
        if len(ring) < 3:
            continue
        verts.extend(np.vstack((ring, ring[0])) * [k, -k] + [x, y])
        codes.extend([Path.MOVETO] + [Path.LINETO] * (len(ring) - 1) + [Path.CLOSEPOLY])
    if verts:
        ax.add_patch(
            PathPatch(Path(verts, codes), lw=0.48, ec=ink, fc=col, joinstyle="round")
        )


def page(n, title):
    global ax
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0), aspect="equal")
    ax.axis("off")
    text(11, 13, "Alpine O-ring B", 18.6, True)
    text(199, 11, title, 10, True, ink, "right")
    text(199, 17, f"BENCH TRIAL    /    {n} OF 2", 7.8, True, sub, "right")
    rule(11, 23, 199, 23)
    ax.add_patch(Rectangle((0, 284), 210, 13, color=ink, lw=0))
    text(
        11,
        290.5,
        "Wear eye protection. Keep fingers out of the mechanism. Never use for climbing or load support.",
        8.3,
        True,
        "white",
    )
    return fig


def notes(x, y, title, rows):
    text(x, y, title, 10.7, True)
    for i, s in enumerate(rows):
        text(x, y + 6.6 + 5.1 * i, s, 8.9, False, sub)


def label(x, y, s):
    text(x, y, s, 8.5, True, sub, "center")


# The front has the screw head and both grips.
STACK = (
    "Sleeve L",
    "Outer L",
    "Frame",
    "Inner L",
    "O-ring",
    "Inner R",
    "Outer R",
    "Sleeve R",
)
PRINTED = tuple(name for name in STACK if name != "O-ring")
NUMBER = {name: f"{i:02}" for i, name in enumerate(PRINTED, 1)}
NUMBER["O-ring"] = "Ring"


def color(name):
    return colors[name.split()[0]]


def front(x, y, k, angle=0):
    group = m.assembly(angle, angle)
    for name in (*STACK, "Screw"):
        draw(group[name], x, y, k, color(name))
    # The center bore is narrower than the head recess seen from the front.
    draw(group["Sleeve R"], x, y, k, "none", group["Sleeve R"].bounding_box()[5] - 0.20)
    ax.add_patch(Rectangle((x - k * 1.05, y - k * 1.05), k * 2.1, k * 2.1, fc=ink))


def plate_map(x, y):
    parts = m.printable()
    meshes = [mesh_of(p) for p in parts.values()]
    plate._layout(meshes)
    bounds = np.array([p.bounds for p in meshes])
    span = bounds[:, 1].max(axis=0) - bounds[:, 0].min(axis=0)
    k = min(93 / span[0], 78 / span[1])
    for key, solid, mesh in zip(PRINTED, parts.values(), meshes, strict=True):
        delta = mesh.bounds[0] - np.asarray(solid.bounding_box()[:3])
        u, v = x + (delta[0] - 128) * k, y - (delta[1] - 128) * k
        draw(solid, u, v, k, color(key))
        if key.startswith(("Sleeve", "Inner", "Outer")):
            draw(solid, u, v, k, "none", solid.bounding_box()[5] - 0.25)
        label(
            x + k * (mesh.bounds[:, 0].mean() - 128),
            y - k * (mesh.bounds[1, 1] - 128) - 3.2,
            NUMBER[key],
        )


def stack_section(x, y, k):
    group = m.assembly()
    for name in (*STACK, "Screw", "Nut"):
        section = group[name].trim_by_plane((0, 1, 0), -12).rotate((0, 90, 0))
        draw(section, x, y, k, color(name), 0)


def stack_order(x, y, k):
    # Spread the layers apart without changing their order or orientation.
    group = m.assembly()
    centers = [group[key].bounding_box() for key in STACK]
    for i, (key, box) in enumerate(zip(STACK, centers, strict=True)):
        u = x + (i - (len(STACK) - 1) / 2) * 92 / (len(STACK) - 1)
        obj = group[key].rotate((0, 90, 0))
        v = u - (box[2] + box[5]) * k / 2
        draw(obj, v, y, k, color(key))
        draw(obj, v, y, k, "none", 0)
        label(u, y + 33, NUMBER[key])
    label(x - 46, y - 19, "REAR")
    label(x + 46, y - 19, "FRONT")


def parts(pdf):
    fig = page(1, "Parts and axle fit")
    text(
        11,
        31,
        f"{len(PRINTED)} PETG parts   ·   1 round-head #6-32 × 3/8 in screw   ·   1 #6-32 hex nut   ·   1 rubber O-ring",
        9.20,
        True,
    )
    text(
        11,
        38,
        "A1 full plate   43 min 32 s   ·   4.62 g PETG       Upgrade   Replace 01, 04 and 05 together   ·   26 min 44 s   ·   2.22 g",
        9,
        False,
        sub,
    )
    label(61, 48, "A1 PLATE  /  TOP VIEW")
    label(158, 48, "FRONT  /  GRIPS RELEASED")
    plate_map(61, 96)
    front(158, 81.4, 1.82)
    rule(114, 46, 114, 138)
    rule(11, 144, 199, 144)
    for x, items in [
        (
            11,
            [
                ("01", "Rear axle half with 9.2 mm groove"),
                ("02 · 03", "Rear outer lobe and frame"),
                ("04", "Rear inner lobe with left peg"),
            ],
        ),
        (
            107,
            [
                ("05", "Front inner lobe with right grip and peg"),
                ("06", "Front outer lobe with left grip"),
                ("07", "Front axle half with round recess"),
            ],
        ),
    ]:
        for i, (nums, title) in enumerate(items):
            text(x, 151 + i * 6.8, nums, 8.9, True)
            text(x + 15, 151 + i * 6.8, title, 8.9, False, sub)
    rule(11, 171, 199, 171)
    notes(
        11,
        179,
        "Check the parts",
        [
            "Use the saved orientations, a 0.4 mm nozzle and 0.20 mm layers. Leave supports off.",
            "Check for burrs on the groove and pegs. Set aside a length of fine, smooth thread.",
            "Use an 11 mm inside diameter O-ring with a 1 mm round cross section.",
        ],
    )
    # An unstretched ring, shown separately from the printed parts.
    ax.add_patch(Circle((177, 187), 13, fc=rubber, ec=ink, lw=0.55))
    ax.add_patch(Circle((177, 187), 11, fc="white", ec=ink, lw=0.55))
    ax.annotate(
        "",
        (188, 187),
        (166, 187),
        arrowprops={
            "arrowstyle": "<->",
            "color": ink,
            "lw": 0.9,
            "shrinkA": 0,
            "shrinkB": 0,
        },
    )
    label(177, 183, "11 mm")
    text(193, 176, "1 mm", 7.5, True, sub, "center")
    arrow(193, 178, 186.5, 180.3)
    rule(11, 203, 199, 203)
    notes(
        11,
        211,
        "1   Test the axle first",
        [
            "Fit the nut in 01. Insert the pilot on",
            "07 into 01. Start the 3/8 in screw in the",
            "front recess. Turn it by hand.",
            "Check that the barrels meet and that",
            "both metal ends sit below the flanges.",
            "Take the axle apart for assembly.",
        ],
    )
    label(141, 211, "LAYER ORDER  /  FROM THE SIDE")
    stack_order(141, 236, 0.94)
    rule(80, 208, 80, 278)
    for side, x in [("L", 29), ("R", 61)]:
        half = m.fixed()["Sleeve " + side]
        level = (half.bounding_box()[2] if side == "L" else half.bounding_box()[5]) + (
            0.2 if side == "L" else -0.2
        )
        draw(half, x, 259, 1.65, sleeve, level)
        label(x, 276, "01 · nut" if side == "L" else "07 · head")
    pdf.savefig(fig)
    plt.close(fig)


THREAD_COLOR = "#006C74"


def rear_stack(x, y, k):
    group = m.assembly(HOLD, HOLD)
    for name in STACK[:4]:
        draw(group[name], x, y, k, color(name))
    z = band.Z
    for key in ("Sleeve L", "Inner L", "Outer L"):
        draw(group[key], x, y, k, color(key), z)
    px, py = rot(-HOLD) @ m.P
    arrow(x + (px + 8) * k, y - (py - 4.5) * k, x + (px + 1.8) * k, y - (py - 1.1) * k)
    peg = band.peg(-1, HOLD)
    arrow(x - 13 * k, y - 11 * k, x + (peg[0] - 1.6) * k, y - (peg[1] + 0.2) * k)


def routing(x, y, k, with_thread):
    # Look down the axle at the plane of the ring. Omit the outer posts.
    group = m.assembly(HOLD, HOLD)
    z = band.Z
    ax.add_patch(Circle((x, y), 9.1 * k, fc="#F3F6F7", ec="none"))
    for key in ("Sleeve L", "Inner L", "Inner R"):
        if key == "Inner R" and with_thread:
            continue
        section = (
            group[key]
            if key.startswith("Sleeve")
            else group[key].trim_by_plane((0, 1, 0), 3)
        )
        draw(section, x, y, k, color(key), z)
    if with_thread:
        # Centerline of a taut loop around the hub, rear peg and thread.
        seats = thread_shape()
        radius, _ = band.section(seats.length)
        draw(prism(seats.buffer(2 * radius) - seats, 1), x, y, k, rubber)
        fx, fy = band.peg(1, HOLD)
        assert seats.contains(Point(fx, fy).buffer(m.LIP_R))
        ax.add_patch(
            Circle(
                (x + k * fx, y - k * fy),
                m.LIP_R * k,
                fc="white",
                ec=ink,
                lw=0.8,
                ls=(0, (2, 2)),
            )
        )
        tx, ty = THREAD
        ax.plot(
            x + k * np.array([7.35, tx - 0.37, tx, tx + 0.4, 8.2]),
            y - k * np.array([13, ty + 0.35, ty - 0.18, ty, 12.6]),
            lw=1.2,
            c=THREAD_COLOR,
            solid_joinstyle="round",
        )
        arrow(x + 10 * k, y - 5.5 * k, x + (fx + 1.4) * k, y - (fy - 0.4) * k)
    else:
        draw(group["O-ring"], x, y, k, rubber)
        ax.add_patch(Circle((x, y), band.AXLE_R * k, ec=ink, fc="none", lw=0.4))


def fit(pdf):
    fig = page(2, "Route the O-ring and fit the grips")
    notes(
        11,
        31,
        "2   Set the rear parts on the axle",
        [
            "Rest 01 on its flange with the nut recess down.",
            "Add 02 with its long post up on the right. Slide",
            "03 over the axle with the eye down and the post",
            "between the right stops. Fit 04 with its peg up.",
        ],
    )
    notes(
        108,
        31,
        "3   Leave room for the second peg",
        [
            "Fold the thread around the O-ring. Leave it untied.",
            "Fit the O-ring around the axle groove and left peg.",
            "Pull both thread ends gently toward the upper",
            "right. Leave the dashed area clear for the next peg.",
        ],
    )
    rear_stack(54, 74, 1.24)
    routing(152, 89, 2.45, True)
    text(174, 58.5, "Thread", 8, True, THREAD_COLOR)
    label(54, 116, "SHORT PEG AT LEFT  /  LONG POST AT RIGHT")
    label(152, 116, "DASHED CIRCLE  /  PEG ON 05")
    rule(11, 122, 199, 122)
    notes(
        11,
        130,
        "4   Seat the right grip",
        [
            "Put the hole in 04 just inside the left stop.",
            "Nudge both sides 1° inward. Fit 05 on the right",
            "post with its short peg down inside the O-ring.",
            "Release the thread slowly. Pull one end to slide",
            "it out. Check that the rubber passes around both",
            "pegs and the groove without a twist. If the ring",
            "catches, lift 05 and reset it before you continue.",
        ],
    )
    text(11, 178, "Modeled O-ring stretch", 9.1, True)
    text(
        11,
        184,
        f"{band.pose().strain:.2%} released    ·    {band.pose(m.LIMIT, m.LIMIT).strain:.2%} fully pressed",
        8.9,
        False,
        sub,
    )
    routing(152, 158, 2.6, False)
    label(152, 189, "SEATED  /  BOTH PEGS INSIDE THE LOOP")
    rule(11, 196, 199, 196)
    notes(
        84,
        204,
        "5   Fit the left grip and close the axle",
        [
            "Keep the grips slightly squeezed. Pass the post on 06 through",
            "the hole in 04 and between the left stops on 03.",
            "Seat 07 with its round recess out. Hold the stack together.",
            "Put the nut into 01 from the back. Start the screw by hand",
            "from the front. Tighten gently until the barrel ends meet.",
            "Release the grips slowly. Both sides must still move freely.",
        ],
    )
    stack_section(44, 225, 1.38)
    label(44, 204, "AXLE SECTION")
    label(44, 247, "Rear nut     |     Front screw")
    rule(11, 253, 199, 253)
    notes(
        11,
        260,
        "6   Check the return and inspect the rubber",
        [
            "Press each grip separately, then both together. Each grip must turn two lobes and return on its own.",
            "Stop if the O-ring rolls out of its groove, slips off a peg or rubs a sharp edge. Replace worn or cut rubber.",
            "Check that the screw stays seated and the keyring clears both grips. Do not force the stops.",
        ],
    )
    pdf.savefig(fig)
    plt.close(fig)


def document():
    with PdfPages(
        m.HERE / "Alpine-oring-B-assembly.pdf",
        metadata={"Title": "Alpine O-ring B | Assembly and fit"},
    ) as pdf:
        parts(pdf)
        fit(pdf)


if __name__ == "__main__":
    document()
