"""Registered B4 Study 05 views from the open and pulled assembly GLBs.

Use the same Mitsuba environment as blockdiamond.render. Run from the checkout
with python -m design.products.blockdiamond.extend.render after the CAD build.
The centerline overlay uses the actual GLB wire meshes in each pose.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

import numpy as np

from .. import render as studio
from ..compare_shell import annotate
from ..direct import render as direct

ROOT = studio.BASE / "extend"
VIEWS = ("motion", "pin", "logo", "plain", "detail", "hero", "reveal", "xray", "crimps")
INK, BLUE, SUB = direct.INK, direct.BLUE, direct.SUB
AQUA = "#007469"
PAPER = "#edf2f5"
plt = studio.plt


def closeup(args, mode):
    """Frame the engraving and guide pin using their positions on the assembly."""
    path = args.source / (
        "open.glb" if mode in ("logo", "plain", "pin") else "closed.glb"
    )
    parts = studio.read_parts(path)
    pose = direct.stations(parts)
    if mode == "pin":
        roll, pitch, yaw = 0, 0, 90
        w, field, aspect = 1080, 39.5, 70 / 90
        pos = next(p for p in parts if p.label == "guide_pin").shape.bounds[:, 1].mean()
        aim = [0.0, pos, 0.0, 1.0]
    elif mode in ("logo", "plain"):
        if mode == "plain":
            # Hide only the optional cosmetic paint. The engraved trigger
            # geometry, camera, lights and all other hardware stay identical.
            blank = [p for p in parts if p.label != "badge"]
            assert len(blank) == len(parts) - 1
            parts = blank
        roll, pitch, yaw = 0, 5, -83
        w, field, aspect = 1280, 41.5, 0.50
        aim = [9.05, pose["trigger"] - 0.6, 0, 1]
    else:
        roll, pitch, yaw = 48, 15, -64
        w, field, aspect = 1530, 112.0, 0.77
        aim = [1.0, (pose["trigger"] + pose["nose"] + 9.0) / 2, 0.0, 1.0]
    tr = studio.rotate(roll, 2) @ studio.rotate(pitch, 0) @ studio.rotate(yaw, 1)
    for part in parts:
        part.shape.apply_transform(tr)
    zero = tr @ aim
    dz = 0.05 - direct.box(parts)[0, 2]
    for part in parts:
        part.shape.apply_translation([-zero[0], -zero[1], dz])
    width = args.width or w
    meta = {
        "sources": [
            {
                "file": f"{path.parent.name}/{path.name}",
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "parts": len(parts),
            }
        ],
        "width_px": width,
        "height_px": round(width * aspect),
        "field_mm": field,
        "rotation_degrees": [[roll, pitch, yaw]],
        "axle_xy_mm": [(-zero[:2]).tolist()],
        "spp": args.spp,
    }
    return parts, meta


def diagram(path, image, parts, meta, trace=False):
    """Two registered views. Read every witness line from the projected models."""
    h, w = image.shape[:2]
    a, b = meta["center_stations_mm"]
    mm = w / meta["field_mm"]
    gap = 12.6 * mm
    dpi = w / 10.2
    fig = plt.figure(figsize=(w / dpi, (h + gap) / dpi), dpi=dpi)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, w), ylim=(h + gap, 0))
    ax.set_axis_off()
    ax.imshow(
        image,
        extent=(0, w, h + gap, gap),
        aspect="auto",
        interpolation="none",
        alpha=0.29 if trace else 1,
    )
    axes = np.array(meta["axle_xy_mm"])
    xs = w / 2 + mm * axes[:, 0]
    common_y = gap + h / 2 - mm * axes[0, 1]
    assert abs(axes[0, 1] - axes[1, 1]) < 0.0001

    def ty(y):
        return common_y - y * mm

    def label(x, y, txt, size=10, color=INK, bold=True):
        ax.text(
            x,
            y,
            txt,
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
            va="center",
            ha="center",
        )

    def line(x, y, x1, y1, c=SUB, dotted=False, lw=0.8):
        ax.plot(
            [x, x1],
            [y, y1],
            lw=lw,
            color=c,
            ls=(0, (2.4, 2.6)) if dotted else "solid",
            solid_capstyle="round",
        )

    if trace:
        # The four tubes retain the same orientation and wire order in each GLB.
        paths = sorted(
            [direct.mids(p) for p in parts if direct.is_lead(p)], key=lambda q: q[0, 0]
        )
        assert len(paths) == 8
        records = []
        for q, col in zip(paths, direct.ROUTES * 2, strict=True):
            x = w / 2 + mm * q[:, 0]
            y = gap + h / 2 - mm * q[:, 1]
            assert x.min() > 0 and x.max() < w and y.min() > gap and y.max() < h + gap
            thickness = 0.61 * mm * 72 / dpi
            for stroke, width in [("white", thickness + 0.85), (col, thickness)]:
                ax.plot(
                    x,
                    y,
                    lw=width,
                    color=stroke,
                    solid_capstyle="round",
                    solid_joinstyle="round",
                )
            records.append(
                {
                    "color": col,
                    "stations": len(q),
                    "path_length_mm": round(
                        float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum()), 4
                    ),
                }
            )
        for r1, r2 in zip(records[:4], records[4:], strict=True):
            assert abs(r1["path_length_mm"] - r2["path_length_mm"]) < 0.001
        meta["projected_leads"] = records

    for ix, (x, s, word) in enumerate(
        zip(xs, (a, b), ("Released", "Pulled"), strict=True)
    ):
        color = INK if not ix else BLUE
        label(x, 0.33 * gap, word, 15.2, color)
        text = (
            f"{s['guard_length']:.2f} mm between spiral seats"
            if not trace
            else ("Four direct cables" if not ix else "Two crimps below the trigger")
        )
        label(x, 0.71 * gap, text, 10.6, SUB, False)
    line(w / 2, 0.21 * gap, w / 2, 0.79 * gap, "#c0ced9")
    line(0, gap, w, gap, "#c0ced9")
    # Leader ends sit just outside the common edge of the blue guide.
    x0 = w / 2
    y0 = ty(a["nose"])
    for sign, x in zip((-1, 1), xs, strict=True):
        axx = x - sign * 20.5 * mm
        line(axx, y0, x0 + sign * 10.2 * mm, y0, AQUA, True, 1)
        ax.plot(axx, y0, "o", ms=3, color=AQUA)
    label(x0, y0, "Fixed guide", 11.1, AQUA)
    ytop = ty(a["guard"] - a["guard_length"])
    yend = ty(b["guard"] - b["guard_length"])
    for sign, x, y in zip((-1, 1), xs, (ytop, yend), strict=True):
        x1 = x - sign * 11.1 * mm
        line(x1, y, x0 + sign * 2.1 * mm, y, BLUE, True)
        line(x0 - 2.1 * mm, y, x0 + 2.1 * mm, y, BLUE, False, 1.0)
    ax.annotate(
        "",
        (x0, yend),
        (x0, ytop),
        arrowprops={
            "arrowstyle": "<->",
            "lw": 1.35,
            "color": BLUE,
            "shrinkA": 1.2,
            "shrinkB": 1.2,
        },
    )
    label(x0, ytop - 7.4 * mm, "Trigger travel", 10.4, SUB, False)
    label(x0, ytop - 3.8 * mm, f"{meta['motion_mm']['trigger']:.2f} mm", 12.1, BLUE)
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)


def pin_diagram(path, rgb, source, meta):
    """Section the real meshes along the guide pin. Body coordinates are mm."""
    import shapely as sh

    items = studio.read_parts(source)
    pin = next(p for p in items if p.label == "guide_pin")
    station = pin.shape.bounds[:, 1].mean()

    def cut(part):
        seg = studio.tm.intersections.mesh_plane(
            part.shape, plane_normal=[0, 1, 0], plane_origin=[0, station, 0]
        )
        # Looking down from the lobes. Back face at top, BD side at bottom.
        coords = np.round(seg[:, :, [2, 0]] * [-1, 1], 5)
        result = sh.build_area(sh.multilinestrings(sh.linestrings(coords)))
        assert result.is_valid and result.area > 0.1, part.name
        return result

    rail = cut(next(p for p in items if p.number == 1))
    guide = cut(next(p for p in items if p.label == "barrel"))
    rod = cut(pin)
    rot = studio.rotate(-65, 1)
    leads = sorted(
        [p for p in items if direct.is_lead(p)],
        key=lambda p: (rot[:3, :3] @ direct.mids(p)[0])[0],
    )
    wires = [cut(p) for p in leads]
    assert len(wires) == 4
    all_parts = [guide, rod, rail, *wires]
    assert all(
        a.intersection(b).area < 1.0e-6
        for j, a in enumerate(all_parts)
        for b in all_parts[:j]
    )
    meta["section_mm"] = {
        "distance_from_axles": round(float(-station), 4),
        "pin_length": round(float(rod.bounds[3] - rod.bounds[1]), 4),
        "wire_centers_zx": [
            [round(-c.centroid.x, 3), round(c.centroid.y, 3)] for c in wires
        ],
    }

    dpi = 186
    fig = plt.figure(figsize=(10.0, 5.15))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 200), ylim=(103, 0))
    ax.set_axis_off()

    def label(x, y, txt, size=10, color=INK, bold=False, align="left"):
        ax.text(
            x,
            y,
            txt,
            va="center",
            ha=align,
            color=color,
            fontsize=size,
            weight="bold" if bold else "normal",
        )

    label(6, 7, "Rear of the guide", 13, INK, True)
    label(102, 7, "Section through the pin", 13, BLUE, True)
    ax.imshow(rgb, extent=(6, 96, 83, 13), aspect="auto")
    # Keep the two panels separate so the section can use a larger scale.
    x0, y0, scale = 148, 48, 2.78
    ax.fill_between([102, 194], 13, 83, facecolor=PAPER)

    def shape(poly, color, edge):
        for g in sh.get_parts(poly):
            for i, bound in enumerate((g.exterior, *g.interiors)):
                x, y = np.asarray(bound.coords).T
                ax.fill(
                    x0 + x * scale,
                    y0 + y * scale,
                    color=color if i == 0 else "white",
                    edgecolor=edge,
                    lw=0.62,
                )

    orange = "#e89434"
    sky = "#83bed6"
    shape(guide, "#2e4255", "#192f42")
    shape(rail, sky, "#438399")
    shape(rod, orange, "#914911")
    for wire, col in zip(wires, direct.ROUTES, strict=True):
        shape(wire, col, col)
    label(106, 17, "BACK", 7.3, SUB, True)
    label(106, 79, "FRONT", 7.3, SUB, True)
    # The dashed line on the rear view is the section plane.
    for x1, x2 in [(6, 19), (83, 96)]:
        ax.plot([x1, x2], [48, 48], c=INK, lw=1.1, ls=(0, (2, 2)))
    label(6, 89, "Insert the pin from the back of the guide.", 9.45, INK, True)
    label(
        6, 96, f"The pin center sits {abs(station):.2f} mm below the axles.", 9.3, SUB
    )
    for x, col, txt in [
        (104, orange, "Pin"),
        (122, sky, "Rail"),
        (142, "#2e4255", "Guide"),
    ]:
        ax.scatter(x, 89, s=34, marker="s", c=col)
        label(x + 3.1, 89, txt, 9, INK, True)
    label(102, 96, "Four cable passages clear the pin and rail.", 9.3, SUB)
    fig.savefig(path.with_suffix(".png"), dpi=dpi)
    fig.savefig(
        path.with_suffix(".pdf"),
        dpi=dpi,
        metadata={"Title": "BlockDiamond B4 · Pinned cable guide"},
    )
    plt.close(fig)


def make(args, mode):
    start = monotonic()
    if mode in ("detail", "logo", "plain", "pin"):
        parts, meta = closeup(args, mode)
    else:
        parts, meta = direct.layout(args, mode)
    field, w, h = meta["field_mm"], meta["width_px"], meta["height_px"]
    scene = studio.studio(
        parts,
        field,
        w,
        h,
        args.spp,
        "markings" if mode in ("logo", "plain", "crimps", "pin") else mode,
    )
    rgb = np.asarray(studio.mi.render(scene, seed=287))[:, :, :3] * 1.17
    limit = 0.74
    rgb = np.minimum(rgb, limit) + (1 - limit) * (
        1 - np.exp(-np.maximum(0, rgb - limit) / (1 - limit))
    )
    bitmap = studio.mi.Bitmap(np.ascontiguousarray(rgb)).convert(
        studio.mi.Bitmap.PixelFormat.RGB, studio.mi.Struct.Type.UInt8, True
    )
    path = args.output / mode
    bitmap.write(str(path.with_suffix(".jpg")), quality=96)
    if mode == "plain":
        painted = args.output / "logo.jpg"
        if painted.exists():
            other = json.loads((args.output / "logo.json").read_text())
            assert other["sources"][0]["sha256"] == meta["sources"][0]["sha256"]
            assert (
                other["rotation_degrees"] == meta["rotation_degrees"]
                and other["field_mm"] == field
            )
            left, right = plt.imread(path.with_suffix(".jpg")), plt.imread(painted)
            if left.shape == right.shape:
                annotate(
                    args.output / "finish.png",
                    np.concatenate([left, right], axis=1),
                    ("Bare black PETG", "White paint in the recess"),
                )
    elif mode == "motion":
        a, b = meta["center_stations_mm"]
        meta["motion_mm"]["guard_length"] = round(
            b["guard_length"] - a["guard_length"], 4
        )
        diagram(path.with_suffix(".png"), np.asarray(bitmap), parts, meta)
        diagram(
            args.output / "path-motion.png", np.asarray(bitmap), parts, meta, trace=True
        )
    elif mode == "pin":
        pin_diagram(path, np.asarray(bitmap), args.source / "open.glb", meta)
    elif mode == "xray":
        direct.trace_wires(path.with_suffix(".png"), np.asarray(bitmap), parts, meta)
    elif mode == "reveal":
        annotate(
            path.with_suffix(".png"),
            np.asarray(bitmap),
            ("Spiral in place", "Spiral removed"),
        )
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{mode} {w}×{h} {monotonic() - start:.1f}s", flush=True)


def sheet(args):
    """Make a dimensioned one-page overview from the same registered projections."""
    studio.mpl.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    art = args.output
    images = {}
    for name in ("motion", "xray", "detail", "logo"):
        meta = json.loads((art / f"{name}.json").read_text())
        for src in meta["sources"]:
            p = args.source / Path(src["file"]).name
            assert sha256(p.read_bytes()).hexdigest() == src["sha256"], (
                f"Stale image {name}"
            )
        images[name] = plt.imread(
            art / (name + (".png" if name in ("motion", "xray") else ".jpg"))
        )
    a, b = [
        direct.stations(studio.read_parts(args.source / file))
        for file in ("open.glb", "closed.glb")
    ]
    travel = a["trigger"] - b["trigger"]
    assert abs(a["nose"] - b["nose"]) < 0.001 and abs(a["guard"] - b["guard"]) < 0.001
    assert abs((b["guard_length"] - a["guard_length"]) - travel) < 0.001

    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
    ax.set_axis_off()

    def label(x, y, s, size=9.2, c=INK, bold=False, align="left"):
        ax.text(
            x,
            y,
            s,
            fontsize=size,
            ha=align,
            va="center",
            color=c,
            weight="bold" if bold else "normal",
        )

    def rule(y):
        ax.plot([13, 197], [y, y], lw=0.68, c="#b2c3d3")

    def photo(name, x, y, w, h):
        img = images[name]
        ratio = img.shape[0] / img.shape[1]
        pw = min(w, h / ratio)
        ph = pw * ratio
        left = x + (w - pw) / 2
        top = y + (h - ph) / 2
        ax.imshow(img, extent=(left, left + pw, top + ph, top), aspect="auto")

    label(13, 11, "BLOCKDIAMOND    /    B4    /    BLUE .3", 9.1, BLUE, True)
    label(197, 11, "STUDY  05", 9.1, INK, True, "right")
    rule(16)
    label(12.7, 26, "The guide stays fixed as the spiral extends", 17.5, INK, True)
    label(
        13,
        36,
        "Four cables slide through the guide to the trigger. One O-ring on each lobe opens the cam on release.",
        9.2,
        SUB,
    )
    photo("motion", 13, 41, 121, 121)
    label(167, 45, "Inside the spiral", 10.4, AQUA, True, "center")
    photo("xray", 138, 51, 59, 103)
    label(167, 158, "One color per cable", 8.3, SUB, False, "center")
    rule(167)
    label(13, 177, "What moves when you pull", 12.4, INK, True)
    photo("detail", 13, 184, 98, 76)
    label(117, 189, "Where the spiral attaches", 9.4, BLUE, True)
    for i, s in enumerate(
        (
            "A pin holds the guide on the rail. The top",
            "of the spiral stays on the guide.",
            f"The bottom moves {travel:.2f} mm with the",
            "trigger. Both ends need a secure bond.",
        )
    ):
        label(117, 196 + i * 5.0, s, 8.9, SUB)
    photo("logo", 117, 219, 80, 40)
    label(13, 267, "Full pull", 9.5, INK, True)
    label(117, 267, "BD monogram", 9.5, INK, True)
    label(13, 274, "The spiral opens between its end seats.", 8.7, SUB)
    label(117, 274, "White paint in the recess is optional.", 8.7, SUB)
    rule(282)
    label(
        13,
        289,
        "CAD motion only. Fit, bond strength and fatigue need a physical test.",
        7.65,
        SUB,
    )
    label(197, 289, "Souvenir only. Never for climbing.", 7.65, INK, True, "right")
    fig.savefig(
        art / "study.pdf",
        dpi=225,
        metadata={
            "Title": "BlockDiamond B4 Blue .3 · Fixed guide and extending spiral"
        },
    )
    fig.savefig(art / "study.png", dpi=180)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("modes", nargs="*", default=list(VIEWS))
    p.add_argument("--source", type=Path, default=ROOT)
    p.add_argument("--output", type=Path, default=ROOT / "art")
    p.add_argument("--width", type=int)
    p.add_argument("--spp", type=int, default=100)
    p.add_argument("--threads", type=int, default=7)
    p.add_argument("--sheet-only", action="store_true")
    args = p.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    studio.dr.set_thread_count(args.threads)
    if not args.sheet_only:
        for mode in args.modes:
            if mode not in VIEWS:
                p.error(mode)
            make(args, mode)
    if args.sheet_only or set(VIEWS) <= set(args.modes):
        sheet(args)


if __name__ == "__main__":
    main()
