"""Draw the A1 layout, shared spiral and assembly order from the Alpine Single CAD."""

import matplotlib as mpl
import numpy as np

from design.core.geometry import mesh_of
from design.products.toytem.parts.geometry import rot

from ..pull import plate
from . import mechanism as m
from . import spiral

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path

mpl.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
ink, sub, line = "#172C38", "#425964", "#BBCACD"
gold, steel, frame, spring, sleeve, metal = (
    "#EEB346",
    "#94ABB7",
    "#DAE3E6",
    "#E98132",
    "#CAD6DB",
    "#A7B3BD",
)
colors = {
    "Frame": frame,
    "Inner": steel,
    "Outer": gold,
    "Spring": spring,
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
    text(11, 13, "Alpine Single", 18.6, True)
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
    "Spring",
    "Inner R",
    "Outer R",
    "Sleeve R",
)
NUMBER = {name: f"{i:02}" for i, name in enumerate(STACK, 1)}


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
    for key, solid, mesh in zip(STACK, parts.values(), meshes, strict=True):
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
        u = x + (i - 3.5) * 13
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
        "8 PETG prints    +    one #6-32 × 3/8 in round-head screw    +    one plain #6-32 hex nut",
        9.75,
        True,
    )
    text(
        11,
        38,
        "A1 estimate    44 min 35 s   ·   4.82 g PETG   ·   One print color. The drawings use colors to identify parts.",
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
                ("01", "Rear axle half with hex recess"),
                ("02 · 03", "Rear outer lobe and frame"),
                ("04 · 05", "Rear inner lobe and shared spring"),
            ],
        ),
        (
            107,
            [
                ("06", "Front inner lobe with right grip"),
                ("07", "Front outer lobe with left grip"),
                ("08", "Front axle half with round recess"),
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
        "Prepare the prints",
        [
            "Use the saved orientations, a 0.4 mm nozzle and 0.20 mm layers. Leave supports off.",
            "Let the plate cool. Remove loose strands. Check that the spring turns are separate and the posts are straight.",
            "Both grips go on the front. In all front views, the teeth point up and the keyring eye points down.",
        ],
    )
    rule(11, 203, 199, 203)
    notes(
        11,
        211,
        "1   Test the axle first",
        [
            "Fit the nut in 01. Fit its raised pilot",
            "into 08. Start the 3/8 in screw in the",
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
        label(x, 276, "01 · nut" if side == "L" else "08 · head")
    pdf.savefig(fig)
    plt.close(fig)


START_LEFT = -16
HOLD = 1


def stage(x, y, k, through):
    """Front view of the stack up to a particular printed part."""
    left = START_LEFT if through < 7 else HOLD
    group = m.assembly(HOLD, HOLD)
    group["Inner L"] = m.moving(-1, left)[0]
    if left == START_LEFT:
        # Center the relaxed spring slots on the two drive keys before winding.
        group["Spring"] = spiral.printable().rotate((0, 0, left + 2))
    for name in STACK[:through]:
        if name == "Inner R":
            # The front inner lobe is cut away to show the spring tab in its fork.
            draw(group[name], x, y, k, "#EDF2F4")
            draw(group["Spring"], x, y, k, spring)
            draw(group[name], x, y, k, steel, m.SPRING_Z + 1.4)
        else:
            draw(group[name], x, y, k, color(name))
    # Expose the two small drive keys and the post where they pass through holes.
    if through >= 5:
        draw(group["Inner L"], x, y, k, steel, m.SPRING_Z + 0.6)
    px, py = rot(-HOLD) @ m.P
    dx, dy = x + k * px, y - k * py
    # A projection alone hides the boundary of the post on its outer lobe.
    draw(group["Outer L"], x, y, k, gold, m.SPRING_Z + 1.4)
    if through == 3:
        arrow(dx + k * 8, dy + k * 5, dx + k * 1.8, dy + k * 1.1)
    if through == 5:
        angle = np.deg2rad(spiral.TIP + spiral.PRELOAD + left + 2)
        arrow(
            x + k * 22,
            y - k * 8,
            x + k * 14.15 * np.cos(angle),
            y - k * 14.15 * np.sin(angle),
        )
    if through == 6:
        px, py = rot(left) @ (-m.P[0], m.P[1])
        dx, dy = x + k * px, y - k * py
        # Show the bore moving toward the matching stop gap.
        tx, ty = rot(HOLD) @ (-m.P[0], m.P[1])
        target = (x + k * tx, y - k * ty)
        ax.add_patch(
            Circle(
                target,
                k * m.PORT / 2,
                ec=ink,
                ls=(0, (2, 2)),
                lw=0.9,
                fc="none",
                zorder=9,
            )
        )
        ax.annotate(
            "",
            target,
            (dx, dy),
            arrowprops={
                "arrowstyle": "->",
                "connectionstyle": "arc3,rad=0.18",
                "lw": 1.2,
                "color": ink,
                "shrinkA": 2,
                "shrinkB": 0,
            },
            zorder=10,
        )


def fit(pdf):
    fig = page(2, "Stack the lobes and set the spring")
    notes(
        11,
        31,
        "2   Start on the rear axle half",
        [
            "Set 01 on its flange with the hex recess down.",
            "Slide 02 onto 01 with its post up on the right.",
            "Add frame 03 with the post between its stops.",
            "Hold 02 just off the open stop, about 1° inward.",
        ],
    )
    notes(
        108,
        31,
        "3   Fit the rear inner lobe and spring",
        [
            "Place 04 on the left with both raised keys up.",
            "Turn it 16° clockwise from its released position.",
            "Center both slots in 05 over the two keys. Aim",
            "the outer tab about 8° above horizontal to the right.",
        ],
    )
    stage(54, 74, 1.25, 3)
    stage(152, 74, 1.25, 5)
    label(54, 116, "RIGHT POST BETWEEN THE STOPS")
    label(152, 116, "FREE SPRING  /  TAB ON THE RIGHT")
    rule(11, 122, 199, 122)
    notes(
        11,
        130,
        "4   Engage the fork and wind the spring",
        [
            "Lower 06 over the right post. Face its fork down.",
            "Check that both prongs straddle the spring tab.",
            "Hold 06 and the frame still. From the front, turn",
            "04 counterclockwise about 17°. Its small hole",
            "must line up between the left stops.",
            "Keep both sides slightly squeezed. Ask a helper",
            "to hold the stack while you insert the left post.",
        ],
    )
    stage(152, 146, 1.25, 6)
    label(152, 189, "FRONT CUTAWAY  /  TURN 04 TO THE DASHED HOLE")
    rule(11, 196, 199, 196)
    notes(
        84,
        204,
        "5   Add the left grip and close the axle",
        [
            "Pass the post on 07 through 04 and between the left stops.",
            "Seat 08 from the front with the round recess facing out.",
            "Hold the stack together. Seat the nut in 01 from the back.",
            "Start the screw from the front by hand. Tighten gently until",
            "the two barrel ends meet. The lobes must still turn freely.",
            "Release the grips slowly. Do not force the stops.",
        ],
    )
    stack_section(44, 225, 1.38)
    label(44, 204, "AXLE SECTION")
    label(44, 247, "Rear nut     |     Front screw")
    rule(11, 253, 199, 253)
    notes(
        11,
        260,
        "6   Check both grips",
        [
            "Press each ribbed edge separately, then both together. Each grip must turn two lobes and return on its own.",
            "Stop if a post slips out, the spring shifts or the screw loosens. Check that your ring clears both grips.",
            "The exposed spring can snag fabric. Keep loose fibers and fingers away from the coil.",
        ],
    )
    pdf.savefig(fig)
    plt.close(fig)


def document():
    with PdfPages(
        m.HERE / "Alpine-single-assembly.pdf",
        metadata={"Title": "Alpine Single | Assembly and fit"},
    ) as pdf:
        parts(pdf)
        fit(pdf)


if __name__ == "__main__":
    document()
