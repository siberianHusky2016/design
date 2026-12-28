"""Inspect Study 07 by selectively hiding geometry. No production design changes.

Run python -m design.products.blockdiamond.isosceles.inspection.render
with the same CAD and Mitsuba environment as the Study 07 renderer.
"""

import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from matplotlib.patches import Circle

from design.core.geometry import mesh, prism

from ... import model as m
from ... import render as studio
from ...rings import head
from ...sculpt import render as previous
from .. import cam, trim

ROOT = cam.OUT / "inspection" / "art"
INK = "#172c43"
BLUE = "#1656a1"
DIM = "#486074"
AMBER = "#ac4a00"
ORANGE = "ff7812"
LIP = "f8f7eb"
PAPER = "#fbfbfa"
plt = studio.plt
ANGLE = 38
T = ANGLE / m.SWEEP


def part(name, shape, color, steel=False):
    n, label = name.split("_", 1)
    return studio.Part(name, int(n), label, color.lstrip("#"), steel, shape)


@lru_cache(None)
def source():
    return cam.build(T)


def assembly(state):
    """Keep full 07 fastener seats when showing the lower-shield cutaway."""
    parts, leads = source()
    display = []
    for p in parts:
        n = int(p.label[:2])
        if state == 2 and n in (11, 12, 14, 15):
            continue
        if n in (2, 5, 13) or p.label == "04_dowel" or p.label == "16_splice":
            continue
        solid = p.geom
        code = p.color
        if state == 1 and n in (11, 12):
            # Intersect the finished part with the full-depth axle bar.
            cut = prism(trim.crown(), 70, -35)
            solid = solid ^ cut
            assert solid.volume() > 0
            assert np.isclose(solid.bounding_box()[1], -5.9, atol=0.002)
            assert np.allclose(
                np.asarray(solid.bounding_box())[[2, 5]],
                np.asarray(p.geom.bounding_box())[[2, 5]],
            )
        if p.side == p.sign == 1 and p.motion == "ring":
            code = ORANGE
        if p.side == p.sign == 1 and p.motion == "fan":
            # Highlight only the flange already moulded onto the outer lobe.
            lip, solid = solid.split_by_plane(
                (0.0, 0.0, 1.0), head.LAYERS[1][0] + head.THICK + 1.80
            )
            assert (
                lip.volume() > 0
                and abs(lip.volume() + solid.volume() - p.geom.volume()) < 1e-7
            )
            display.append(part("06_stud_lip", mesh(lip), LIP))
        display.append(part(p.label, mesh(solid), code, code == m.STEEL))
    for v in leads.values():
        display.append(part("17_cable", cam.a.tubing(v), m.STEEL))
    return display


def render(parts, w, H, field, spp, seed=107):
    # Keep a neutral studio plane immediately behind the rear assembly.
    z = min(p.shape.bounds[0, 2] for p in parts)
    for p in parts:
        p.shape.apply_translation([0, 0, 0.1 - z])
    data = {"field_mm": field, "width_px": w, "height_px": H, "spp": spp}
    return previous.rendered(parts, data, "markings")


def text(ax, x, y, s, size=10, color=INK, weight="normal", ha="left"):
    return ax.text(
        x,
        y,
        s,
        color=color,
        fontsize=size,
        fontweight=weight,
        ha=ha,
        va="center",
        family="DejaVu Sans",
    )


def callout(*args):
    obj = text(*args)
    obj.set_bbox(
        {
            "boxstyle": "round,pad=.24,rounding_size=.14",
            "facecolor": PAPER,
            "edgecolor": "none",
            "alpha": 0.97,
        }
    )
    return obj


def line(ax, x, y, u, v, col=INK, width=0.7):
    ax.plot([x, u], [y, v], color=col, lw=width, solid_capstyle="round")


def leader(ax, points, col=INK):
    a = np.asarray(points)
    ax.plot(
        *a.T, lw=2.65, color="white", solid_capstyle="round", solid_joinstyle="round"
    )
    ax.plot(*a.T, lw=1.16, color=col, solid_capstyle="round", solid_joinstyle="round")
    ax.add_patch(Circle(a[0], radius=0.55, fc=col, ec="white", lw=1.1, zorder=5))


def setup(w, h, figw, pixels):
    fig = plt.figure(figsize=(figw, figw * h / w), dpi=pixels / figw, facecolor=PAPER)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, w), ylim=(h, 0))
    ax.set_axis_off()
    return fig, ax


def export(fig, out, name):
    fig.savefig(out / (name + ".png"), facecolor=fig.get_facecolor())
    fig.savefig(
        out / (name + ".pdf"), metadata={"CreationDate": None, "ModDate": None}, dpi=195
    )
    plt.close(fig)


def triptych(out, width, spp):
    field = 3 * 52.0
    top, bottom = 20.0, -30.0
    H = round(width * (top - bottom) / field)
    h = H * field / width
    parts = []
    for state in range(3):
        objects = assembly(state)
        for p in objects:
            p.shape.apply_translation([(state - 1) * 52, -(top + bottom) / 2, 0.0])
        parts.extend(objects)
    rgb = render(parts, width, H, field, spp)
    fig, ax = setup(field, h + 25.0, 12.0, width)
    ax.imshow(rgb, extent=[0, field, 10 + h, 10], aspect="auto")
    for x in [52, 104]:
        line(ax, x, 0, x, h + 25, PAPER, 3.4)
    for k, (title, desc, caption) in enumerate(
        [
            (
                "Complete cap",
                "The triangle covers the moving stud",
                "and the exposed part of the O-ring.",
            ),
            (
                "Lower shield hidden",
                "Both axle screws still sit in the bar.",
                "The lower loop is now exposed.",
            ),
            (
                "Cap and screws hidden",
                "The O-ring runs between a grooved",
                "axle bushing and a stud on the lobe.",
            ),
        ]
    ):
        c = 52 * k
        text(ax, c + 2.0, 5.2, f"{k + 1:02d}", 10.2, BLUE, "bold")
        text(ax, c + 8, 5.2, title, 12.7, INK, "bold")
        text(ax, c + 2.0, 15.1 + h, desc, 10.5, DIM)
        text(ax, c + 2.0, 20.0 + h, caption, 10.5, DIM)
    # All leaders use the same projected world coordinates as the CAD.
    x, y = head.stud(T)
    a = 10 + top
    leader(ax, [(26 - 10.2, a + 1.1), (11.6, a + 7.8), (3, a + 7.8)])
    callout(ax, 3, a + 10.3, "Axle bar", 9.1, INK, "bold")
    leader(ax, [(26 + 6.5, a + 14.1), (40, a + 17.5), (49.4, a + 17.5)])
    callout(ax, 49.4, a + 20, "Shield", 9.1, INK, "bold", "right")
    leader(ax, [(78 + x, a - y), (64.4, a + 16.3), (55, a + 16.3)])
    callout(ax, 55, a + 19, "Stud lip", 9.1, INK, "bold")
    path = head.ring_path(T, 1, 1)
    # Use a point from the right straight tangent.
    mark = path[84] * 0.57 + path[85] * 0.43
    leader(
        ax, [(78 + mark[0], a - mark[1]), (89.8, a + 14.8), (101.5, a + 14.8)], AMBER
    )
    callout(ax, 101.5, a + 17.5, "O-ring", 9.4, AMBER, "bold", "right")
    leader(ax, [(130 + m.HALF + 2.8, a), (145.3, a + 6.4), (153.4, a + 6.4)])
    callout(ax, 153.4, a + 9.2, "Bushing", 9.1, INK, "bold", "right")
    leader(ax, [(130 + x, a - y), (116.5, a + 16.3), (106.5, a + 16.3)])
    callout(ax, 106.5, a + 19, "Lobe stud", 9.1, INK, "bold")
    export(fig, out, "guard")
    (out / "guard.json").write_text(
        json.dumps(
            {
                "angle_deg": ANGLE,
                "field_mm": field,
                "camera": "axle view, same scale and pose",
                "states": [
                    "complete",
                    "both guard extensions hidden, screw seats intact",
                    "both end caps and screws hidden",
                ],
                "highlight": "orange outer ring, ivory top of integral lobe stud",
                "stud_center_mm": head.stud(T).tolist(),
                "spp": spp,
            },
            indent=2,
        )
        + "\n"
    )


def exploded(out, width, spp):
    """Separate the components of one end along the axle direction."""
    field = 121.0
    H = round(width * 52.0 / field)
    h = H * field / width
    # Apply offsets in world Z only, then rotate every part as one unit.
    rot = studio.rotate(-6, 0) @ studio.rotate(45, 1)
    origin = np.array([0, 0, head.LAYERS[1][0], 1])
    delta = np.array([19.0, 3.4, 0.0]) - (rot @ origin)[:3]
    delta[0] -= field / 2
    offsets = {6: 0.0, 19: 34.0, 10: 71.0, 11: 106.0}

    def pos(x, y, z, which):
        v = rot @ np.array([x, y, z + offsets[which], 1.0])
        return (v[0] + delta[0] + field / 2, h / 2 - v[1] - delta[1])

    parts = []
    for i in source()[0]:
        n = int(i.label[:2])
        if not (i.side == 1 and n in offsets and (n in (10, 11) or i.sign == 1)):
            continue
        shape = mesh(i.geom)
        shape.apply_translation([0, 0, offsets[n]])
        shape.apply_transform(rot)
        shape.apply_translation(delta)
        parts.append(part(i.label, shape, ORANGE if n == 19 else i.color))
    assert len(parts) == 5
    low = np.min([p.shape.bounds[0] for p in parts], axis=0)
    high = np.max([p.shape.bounds[1] for p in parts], axis=0)
    assert np.all(low[:2] > [-field / 2 + 2, -h / 2 + 2]) and np.all(
        high[:2] < [field / 2 - 2, h / 2 - 2]
    )
    rgb = render(parts, width, H, field, spp)
    fig, ax = setup(field, h + 23.5, 12.0, width)
    y0 = 12.0
    ax.imshow(rgb, extent=[0, field, y0 + h, y0], aspect="auto")
    text(ax, 2.4, 4.3, "What sits behind the cap?", 15, INK, "bold")
    text(
        ax,
        2.4,
        8.6,
        "Screw side, separated along the axles. The other lobes, screws, cables and stem are hidden.",
        10.2,
        DIM,
    )
    x, y = head.stud(T)

    def target(x, y, z, n):
        a, b = pos(x, y, z, n)
        return a, b + y0

    # A pair of registration lines crosses the two grooved bushings.
    for side in (-1, 1):
        paths = [
            target(side * m.HALF, 0.0, z, n)
            for n, z in [
                (6, head.LAYERS[1][0] + head.THICK),
                (19, head.GROOVES[1]),
                (10, head.CAP),
                (11, head.CAP + 0.5),
            ]
        ]
        for a, b, ta, tb in [(0, 1, 0.03, 1), (1, 2, 0.0, 0.77), (2, 3, 0.02, 0.77)]:
            p = np.array(paths[a])
            v = np.array(paths[b]) - p
            ax.plot(
                *(np.array([p + ta * v, p + tb * v])).T,
                color="#697f96",
                lw=0.85,
                ls=(0, (3, 3)),
            )
    a = target(x, y, head.LAYERS[1][0] + head.THICK + head.STUD_H, 6)
    b = target(x, y, head.GROOVES[1], 19)
    ax.plot([a[0], b[0]], [a[1], b[1]], color="#b75513", lw=1.0, ls=(0, (3, 3)))
    leader(ax, [a, (11, 52), (4, 52)])
    callout(ax, 4, 54.7, "Moving stud", 9.5, INK, "bold")
    s = target(m.HALF - head.GROOVE_D / 2, 0, head.GROOVES[1], 10)
    leader(ax, [s, (77, 19.7), (89, 19.7)], AMBER)
    callout(ax, 89, 17.0, "Seat for this ring", 9.5, AMBER, "bold", "right")
    s = target(0, -14, head.CAP + 2.1, 11)
    leader(ax, [s, (111, 47), (118, 47)])
    callout(ax, 118, 49.8, "Shield", 9.5, INK, "bold", "right")
    for x, words in [
        (22, "Outer lobe"),
        (47, "O-ring"),
        (72, "Grooved bushings"),
        (99, "End cap"),
    ]:
        text(ax, x, h + 17.7, words, 11.5, AMBER if x == 47 else INK, "bold", "center")
    export(fig, out, "exploded")
    (out / "exploded.json").write_text(
        json.dumps(
            {
                "lobe_turn_deg": ANGLE,
                "explosion_mm": offsets,
                "camera_yaw_deg": 45,
                "camera_pitch_deg": -6,
                "field_mm": field,
                "spp": spp,
            },
            indent=2,
        )
        + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT)
    parser.add_argument("--width", type=int, default=2130)
    parser.add_argument("--spp", type=int, default=81)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("scenes", nargs="*", default=["guard", "exploded"])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    studio.dr.set_thread_count(args.threads)
    if "guard" in args.scenes:
        triptych(args.out, args.width, args.spp)
    if "exploded" in args.scenes:
        exploded(args.out, args.width, args.spp)


if __name__ == "__main__":
    main()
