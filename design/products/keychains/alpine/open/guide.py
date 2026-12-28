"""Draw the A1 layout, spring preload and cross-coupled lobes from the open CAD."""

import matplotlib as mpl
import numpy as np

from design.core.geometry import mesh_of
from design.products.toytem.parts.geometry import rot

from ..enclosed import spiral
from ..pull import plate
from . import mechanism as m
from .insertion import ENTRY, HOLD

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
    "#F1F3F4",
    "#A7B3BD",
)
colors = {
    "Frame": frame,
    "Inner": steel,
    "Outer": gold,
    "Spring": spring,
    "Core": "#748D9F",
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
    text(11, 13, "Alpine Open", 18.6, True)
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


def front(x, y, k, angle=0):
    group = m.assembly(angle, angle)
    for name in (
        "Outer L",
        "Inner L",
        "Spring L",
        "Frame",
        "Spring R",
        "Inner R",
        "Outer R",
        "Sleeve R",
        "Screw R",
    ):
        draw(group[name], x, y, k, colors[name.split()[0]])
    ax.add_patch(Rectangle((x - k * 1.05, y - k * 1.05), k * 2.1, k * 2.1, fc=ink))


def plate_map(x, y, k):
    parts = m.printable()
    meshes = [mesh_of(p) for p in parts.values()]
    plate._layout(meshes)
    fills = [
        colors["Core"],
        frame,
        spring,
        spring,
        steel,
        steel,
        gold,
        gold,
        sleeve,
        sleeve,
    ]
    for i, (solid, mesh, col) in enumerate(
        zip(parts.values(), meshes, fills, strict=True), 1
    ):
        delta = mesh.bounds[0] - np.asarray(solid.bounding_box()[:3])
        u, v = x + (delta[0] - 128) * k, y - (delta[1] - 128) * k
        draw(solid, u, v, k, col)
        if i == 1:
            draw(solid, u, v, k, frame, 3.2)
        elif i >= 5:
            # Show the drive forks, posts and sleeves facing the nozzle.
            cut = solid.bounding_box()[5] - 0.3
            draw(solid, u, v, k, "none", cut)
        label(
            x + k * (mesh.bounds[:, 0].mean() - 128),
            y - k * (mesh.bounds[1, 1] - 128) - 3.1,
            f"{i:02}",
        )


def axial(x, y, k, exploded=False):
    group = m.assembly()
    if exploded:
        p = m.frame().trim_by_plane((0, 1, 0), -9).rotate((0, 90, 0))
        draw(p, x + k * 17, y, k, "#F1F4F5")
        draw(p, x + k * 17, y, k, frame, 0)
        arrow(x + 13.5 * k, y, x + 6.5 * k, y)
        group = {
            name: p for name, p in group.items() if name.startswith(("Core", "Nut"))
        }
    for name, solid in group.items():
        if exploded and name.startswith("Nut"):
            solid = solid.translate((0, 11.5, 0))
            arrow(
                x + np.sign(solid.bounding_box()[2]) * 2.6 * k,
                y - 6.3 * k,
                x + np.sign(solid.bounding_box()[2]) * 2.6 * k,
                y - 1.2 * k,
            )
        crop = solid.trim_by_plane((0, 1, 0), -12 if not exploded else -7)
        if exploded:
            draw(crop.rotate((0, 90, 0)), x, y, k, "#F1F4F5")
        draw(crop.rotate((0, 90, 0)), x, y, k, colors[name.split()[0]], 0)


def spring_face(x, y, k, deg=None):
    # Both springs look alike when viewed from their respective outer faces.
    draw(m.frame(), x, y, k, frame)
    draw(m.core(), x, y, k, colors["Core"])
    if deg is None:
        draw(spiral.printable(), x, y, k, spring)
        angle = np.radians(spiral.TIP + spiral.PRELOAD)
        arrow(
            x + k * 17,
            y - k * 14,
            x + k * 12.5 * np.cos(angle),
            y - k * 12.5 * np.sin(angle),
        )
        return
    # The free tab lines up with the center of the fork one degree before contact.
    inner = m.lobe(True, True).rotate((0, 0, -deg))
    coil = spiral.spring(max(deg, -spiral.PRELOAD))
    draw(inner, x, y, k, "#E5EDF0")
    draw(coil, x, y, k, spring)
    draw(inner, x, y, k, steel, m.SPRING_Z + 1)
    angle = np.deg2rad(spiral.TIP - deg)
    arrow(
        x + 18.1 * k * np.cos(angle),
        y - 18.1 * k * np.sin(angle),
        x + 13.5 * k * np.cos(angle),
        y - 13.5 * k * np.sin(angle),
    )


def parts(pdf):
    fig = page(1, "Parts and fixed center")
    text(
        11,
        31,
        "10 PETG prints   +   two #6-32 × 3/8 in round-head screws   +   two plain #6-32 hex nuts",
        9.75,
        True,
    )
    text(
        11,
        38,
        "A1 estimate    57 min   ·   6.18 g PETG   ·   One print color. The drawings use colors to identify parts.",
        9,
        False,
        sub,
    )
    label(61, 48, "A1 PLATE  /  TOP VIEW")
    label(158, 48, "FRONT  /  GRIPS RELEASED")
    plate_map(61, 96, 0.68)
    front(158, 81.4, 1.82)
    rule(114, 46, 114, 138)
    rule(11, 144, 199, 144)
    for x, items in [
        (
            11,
            [
                ("01", "Nut core"),
                ("02", "Open frame with keyring eye"),
                ("03 · 04", "Two identical spiral springs"),
            ],
        ),
        (
            107,
            [
                ("05 · 06", "Inner lobes with forks and post holes"),
                ("07 · 08", "Front and rear outer lobes with posts"),
                ("09 · 10", "Two shorter flanged sleeves for Alpine Open"),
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
            "Parts 03 and 04 print without brims. Remove loose strands. Check that the spiral turns are separate.",
            "Test each screw with its sleeve, core and nut. Check that the tip reaches the far nut face. Remove the hardware.",
        ],
    )
    rule(11, 203, 199, 203)
    notes(
        11,
        211,
        "1   Load the nuts before the frame",
        [
            "Slide both nuts into the top slots of 01, corner first.",
            "Align the screw holes. Slide 02 over the core flats.",
            "Center the frame and point its keyring eye down.",
        ],
    )
    notes(
        109,
        211,
        "2   Fit one spring on each face",
        [
            "Slide each spring onto the two flats of the core.",
            "Turn the assembly over with the eye still down.",
            "The tab must be at upper right on each face.",
        ],
    )
    axial(46, 257, 1.44, True)
    spring_face(151, 246, 0.90)
    label(55, 277, "01    ←    02      /      SIDE SECTION")
    label(153, 277, "03 OR 04    /    LOOKING AT EITHER FACE")
    pdf.savefig(fig)
    plt.close(fig)


def fit(pdf):
    fig = page(2, "Connect the lobes and test the return")
    # One degree of clearance at each flank of the relaxed tab.
    opened = spiral.PRELOAD + ENTRY
    squeezed = HOLD
    notes(
        11,
        31,
        "3   Fit the spring tabs into the forks",
        [
            "Keep the eye down. Fit inner lobe 05 on the front and 06 on the back. Point each fork toward its spring.",
            f"Start {opened:g}° wider than the released position. Guide each fork over the tab at the outer end of its spring.",
            f"Face each side in turn. Rotate its lobe about {opened + squeezed:g}° clockwise. Ask a helper to hold both lobes slightly closed.",
        ],
    )
    label(52, 56, "TAB SEATED  /  SPRING RELAXED")
    label(154, 56, "SLIGHTLY CLOSED  /  READY FOR POSTS")
    spring_face(52, 81, 1.37, -opened)
    spring_face(154, 81, 1.37, squeezed)
    arrow(89, 83, 119, 83)
    label(104, 77, f"{opened + squeezed:g}° clockwise")
    label(104, 94, "FRONT CUTAWAY")
    rule(11, 127, 199, 127)
    notes(
        11,
        135,
        "4   Connect the two lobe pairs",
        [
            "Hold both inner lobes slightly closed.",
            "Keep each post between the two stops",
            "on its side of the frame.",
            "Pass the post of front lobe 07 into rear lobe 06.",
            "Pass the post of rear lobe 08 into front lobe 05.",
            "Both grips must now be on the front.",
            "Hold the stack together. Do not force the posts.",
        ],
    )
    group = m.assembly(squeezed, squeezed)
    for x, key, num in [(124, "Inner L", "06"), (171, "Inner R", "05")]:
        draw(group[key], x, 153, 1.27, steel)
        sign = 1 if num == "05" else -1
        px, py = rot(-squeezed) @ m.P
        u, v = x + sign * px * 1.27, 153 - py * 1.27
        ax.add_patch(Circle((u, v), m.PEG / 2 * 1.27, fc=gold, ec=ink, lw=0.55))
        arrow(u + sign * 7, 174, u + sign * 2.5, 169.2)
        label(x, 189, "07 into 06" if sign < 0 else "08 into 05")
    label(148, 133, "POST LOCATIONS  /  FROM FRONT")
    rule(11, 196, 199, 196)
    notes(
        94,
        204,
        "5   Insert both sleeves from the outside",
        [
            "Pass 09 through 07 and 05. Pass 10 through 08 and 06.",
            "Keep both wide flanges outside. Start both screws by hand.",
            "Use the short sleeves from this plate. Seat the heads gently.",
            "If a sleeve tilts or a lobe binds, stop. Check the alignment.",
            "Release the grips slowly. The lobes must turn freely.",
        ],
    )
    axial(49, 226, 1.33)
    label(49, 202, "AXLE SECTION")
    label(49, 248, "Rear    10 · 08 · 06     |     05 · 07 · 09    Front")
    rule(11, 253, 199, 253)
    notes(
        11,
        260,
        "6   Check the return before adding a ring",
        [
            "Press the ribbed edges one at a time, then together. Each grip must move two lobes and return on its own.",
            "Stop if a spring slips out of its fork or a screw loosens. Fit a ring and check that it clears both grips.",
            "The exposed springs can snag fabric. Keep fingers, loose fibers and keyring hardware away from the coils.",
        ],
    )
    pdf.savefig(fig)
    plt.close(fig)


def document():
    with PdfPages(
        m.HERE / "Alpine-open-assembly.pdf",
        metadata={"Title": "Alpine Open | Assembly and fit"},
    ) as pdf:
        parts(pdf)
        fit(pdf)


if __name__ == "__main__":
    document()
