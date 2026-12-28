"""Study 09. Studio views and transverse cuts of the two assembled B4 models.

Run python -m design.products.blockdiamond.square.render after the assembly
exports. All aligned views share one orthographic scale. The section figure
uses the actual middle turns of each sleeve, with both end cuffs excluded.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import shapely as sh
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

from .. import render as studio
from ..direct.render import box, stations
from ..isosceles.render import camera
from ..sculpt.render import BLUE, INK, SUB, panel_strip, rendered, source_record

ROOT = studio.BASE / "square"
PREVIOUS = studio.BASE / "bars" / "open.glb"
VIEWS = ("compare", "motion", "hero", "section")
plt = studio.plt
TEAL = "#067a70"
ACCENT = "#d66a20"
SLATE = "#25384a"
SOFT = "#c8d6e3"
RULE = "#b0bfcc"
PAPER = "#f7f9fb"


def read(path):
    items = studio.read_parts(path)
    assert len(items) == 47 and sum(p.number == 17 for p in items) == 4
    st = stations(items)
    assert np.isclose(st["guard"], -36.0, atol=0.001)
    ref = source_record(path, items)
    ref["stations_mm"] = {k: round(float(v), 5) for k, v in st.items()}
    return items, ref


def unchanged(first, second):
    count = 0
    for p, q in zip(first, second, strict=True):
        assert (p.name, p.color) == (q.name, q.color)
        if p.number != 13:
            assert np.allclose(p.shape.vertices, q.shape.vertices, atol=0.001), p.name
            count += 1
    return count


def pair(args, mode):
    """Two independent crops prohibit a trigger wing from casting a shadow in the other column."""
    paths = (
        (args.before, args.source / "open.glb")
        if mode == "compare"
        else (args.source / "open.glb", args.source / "closed.glb")
    )
    raw = [read(p) for p in paths]
    w = (args.width or 1660) // 2
    if mode == "compare":
        yaw, elev, field, top, bottom = -58, 14, 68.0, -19.0, -89.0
    else:
        yaw, elev, field, top, bottom = -62, 7, 73, -20.0, -102.3
    rot = studio.rotate(elev, 0) @ studio.rotate(yaw, 1)
    h = round(w * (top - bottom) / field)
    info = {
        "sources": [r for _, r in raw],
        "width_px": 2 * w,
        "height_px": h,
        "panel_field_mm": field,
        "axle_y_mm": -(top + bottom) / 2,
        "rotation_degrees": [0, elev, yaw],
        "spp": args.spp,
    }
    st1, st2 = [r["stations_mm"] for _, r in raw]
    if mode == "compare":
        info["matched_parts_outside_sleeve"] = unchanged(raw[0][0], raw[1][0])
        assert st1 == st2
    else:
        info["stroke_mm"] = round(st1["trigger"] - st2["trigger"], 5)
        assert (
            abs(info["stroke_mm"] - (st2["guard_length"] - st1["guard_length"]))
            < 1.0e-4
        )
    photos = []
    for parts, _ in raw:
        camera(parts, rot, 0, info["axle_y_mm"])
        lim = box([p for p in parts if p.number == 13])
        assert (
            np.abs(lim[:, 0]).max() < field / 2
            and np.abs(lim[:, 1]).max() < field * h / w / 2
        )
        photos.append(
            rendered(parts, dict(info, field_mm=field, width_px=w), "markings")
        )
    return np.concatenate(photos, axis=1), info


def hero(args):
    parts, ref = read(args.source / "open.glb")
    orientation = [-26, 11, -53]
    matrix = (
        studio.rotate(orientation[0], 2)
        @ studio.rotate(orientation[1], 0)
        @ studio.rotate(orientation[2], 1)
    )
    for p in parts:
        p.shape.apply_transform(matrix)
    lo, hi = box(parts)
    xy = -(lo + hi)[:2] / 2
    camera(parts, np.eye(4), *xy)
    w = args.width or 1130
    field = hi[0] - lo[0] + 21
    info = {
        "sources": [ref],
        "width_px": w,
        "height_px": round(w * (hi[1] - lo[1] + 22) / field),
        "field_mm": float(field),
        "rotation_degrees": orientation,
        "spp": args.spp,
    }
    return rendered(parts, info, "markings"), info


def scene(args, mode):
    if mode == "hero":
        rgb, meta = hero(args)
    else:
        rgb, meta = pair(args, mode)
    suffix = args.output / mode
    studio.mi.Bitmap(np.ascontiguousarray(rgb)).write(
        str(suffix.with_suffix(".jpg")), quality=97
    )
    if mode == "compare":
        panel_strip(
            suffix.with_suffix(".png"),
            rgb,
            ("08     /     Round", "09     /     Rounded square"),
            ("Rounded sides", "Flat faces and rounded corners"),
        )
    if mode == "motion":
        lengths = [item["stations_mm"]["guard_length"] for item in meta["sources"]]
        panel_strip(
            suffix.with_suffix(".png"),
            rgb,
            ("Released", "Full pull"),
            tuple(f"{n:.2f} mm between the spring seats" for n in lengths),
        )
    suffix.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print("Rendered", mode, meta["width_px"], meta["height_px"], flush=True)


def plane(part, depth):
    """Intersect XZ in the head-to-trigger view. Positive Y points to the head."""
    segments = studio.tm.intersections.mesh_plane(part.shape, [0, 1, 0], [0, -depth, 0])
    for precision in (5, 4, 3):
        xz = (segments[:, :, [0, 2]] * [1.0, -1.0]).round(precision)
        wires = sh.multilinestrings(sh.linestrings(xz))
        shape = sh.build_area(wires)
        if sh.is_valid(shape) and not sh.is_empty(shape):
            return sh.simplify(shape, 0.001)
    raise ValueError(f"{part.name} did not form a closed section")


def middle(items, depth):
    rib = next(p for p in items if p.number == 13)
    rail = plane(next(p for p in items if p.number == 1), depth)
    wires = [plane(p, depth) for p in items if p.number == 17]
    material = plane(rib, depth)
    # Project the body independently of the actual dark cut. Several parallel
    # cuts through one full pitch fill the slit, but do not fill the cable bore.
    other = sh.union_all(
        [plane(rib, d) for d in np.linspace(50.41, 54.57, 10)] + [material]
    )
    other = sh.simplify(sh.buffer(sh.buffer(other, 0.002), -0.002), 0.004)
    assert other.geom_type == "Polygon" and len(other.interiors) == 1
    assert material.area > 25 and material.area < other.area - 3
    for wire in wires:
        assert 0.24 < wire.area < 0.31
        assert np.allclose(
            abs(np.asarray(wire.centroid.coords)), [3.52, 3.52], atol=0.002
        )
        assert not wire.intersects(rail) and not wire.intersects(other)
    assert not rail.intersects(other)
    span = np.ptp(np.array(other.bounds).reshape(2, 2), axis=0)
    hull = np.asarray(other.convex_hull.exterior.coords)
    longest = np.linalg.norm(hull[:, None, :] - hull[None, :, :], axis=2).max()
    return (other, material, rail, wires), {
        "maximum_projected_span_mm": round(float(longest), 4),
        "section_plane_mm_below_axles": depth,
        "projected_middle_span_mm": span.round(3).tolist(),
        "rail_span_mm": np.ptp(np.array(rail.bounds).reshape(2, 2), axis=0)
        .round(3)
        .tolist(),
        "minimum_wire_clearance_to_projection_mm": round(
            min(w.distance(other) for w in wires), 4
        ),
        "cable_centers_mm": [
            np.asarray(w.centroid.coords[0]).round(3).tolist() for w in wires
        ],
    }


def fill(ax, g, fc, ec="none", lw=0.6):
    for p in sh.get_parts(g):
        if p.geom_type != "Polygon":
            continue
        a = sh.geometry.polygon.orient(p)
        path = MplPath.make_compound_path(
            *(
                MplPath(np.array(r.coords), closed=True)
                for r in (a.exterior, *a.interiors)
            )
        )
        ax.add_patch(
            PathPatch(path, facecolor=fc, edgecolor=ec, linewidth=lw, joinstyle="round")
        )


def profile(ax, shapes, fontsize=11.8):
    other, material, rail, wires = shapes
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set(xlim=(-9.65, 9.65), ylim=(-10.2, 8.7))
    fill(ax, other, SOFT, "#9aaec0")
    fill(ax, material, SLATE)
    fill(ax, rail, "#a1c8ec", BLUE, 0.96)
    for wire in wires:
        fill(ax, wire, ACCENT, "#ad4c0c", 0.55)
    xmin, _, xmax, _ = other.bounds
    t = -8.64
    for x in (xmin, xmax):
        ax.plot([x, x], [-7.1, t - 0.27], lw=0.70, color=SUB)
        s = 1 if x < 0 else -1
        ax.plot(
            [x + s * 0.41, x, x + s * 0.41], [t - 0.13, t, t + 0.13], color=SUB, lw=0.8
        )
        ax.plot([x, 0], [t, t], lw=0.73, color=SUB)
    ax.text(
        0,
        -9.51,
        f"{xmax - xmin:.2f} mm",
        ha="center",
        va="center",
        size=fontsize,
        weight="bold",
        color=INK,
    )


def section(args):
    refs = []
    geo = []
    measures = []
    depth = 53.014
    for path in (args.before, args.source / "open.glb"):
        parts, ref = read(path)
        refs.append(ref)
        shapes, record = middle(parts, depth)
        geo.append(shapes)
        measures.append(record)
    assert measures[0]["cable_centers_mm"] == measures[1]["cable_centers_mm"]
    assert measures[0]["rail_span_mm"] == measures[1]["rail_span_mm"]
    fig = plt.figure(figsize=(10.20, 6.1), facecolor="white")

    def put(x, y, text, size=11, c=INK, b=False, a="left"):
        fig.text(
            x,
            y,
            text,
            fontsize=size,
            color=c,
            weight="bold" if b else "normal",
            ha=a,
            va="center",
        )

    put(0.036, 0.942, "Across the middle of the spiral", 17, INK, True)
    put(
        0.036,
        0.889,
        f"View from the head toward the trigger   /   Cut {depth:.2f} mm below the axles",
        10.2,
        SUB,
    )
    for j, name in enumerate(["08    /    Round", "09    /    Rounded square"]):
        x = 0.258 + 0.484 * j
        put(x, 0.806, name, 12.9, BLUE if j else INK, True, "center")
        profile(fig.add_axes((x - 0.212, 0.159, 0.424, 0.612)), geo[j])
    for x, name, color in [
        (0.056, "Rib at cut", SLATE),
        (0.249, "Other turns behind it", SOFT),
        (0.551, "Center rail", "#92bce9"),
        (0.751, "Four cables", ACCENT),
    ]:
        fig.add_artist(
            studio.mpl.patches.Rectangle(
                (x, 0.079),
                0.016,
                0.026,
                facecolor=color,
                edgecolor="none",
                transform=fig.transFigure,
            )
        )
        put(x + 0.024, 0.092, name, 10.4, INK)
    put(
        0.5,
        0.031,
        "Both profiles use the same scale. Widths refer to the active turns, clear of the end cuffs.",
        9.35,
        SUB,
        False,
        "center",
    )
    for suffix in ("pdf", "png"):
        fig.savefig(args.output / ("section." + suffix), dpi=180)
    plt.close(fig)
    record = {"sources": refs, "measurements_mm": measures}
    (args.output / "section.json").write_text(json.dumps(record, indent=2) + "\n")
    print("Sections:", measures, flush=True)


def sheet(args):
    """Compose a single A4 comparison page from the verified scene pixels."""
    studio.mpl.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    records = {}
    for name in VIEWS:
        records[name] = json.loads((args.output / f"{name}.json").read_text())
        for ref in records[name]["sources"]:
            sources = {
                f"{p.parent.name}/{p.name}": p
                for p in (
                    args.before,
                    args.source / "open.glb",
                    args.source / "closed.glb",
                )
            }
            q = sources[ref["file"]]
            assert sha256(q.read_bytes()).hexdigest() == ref["sha256"], q
    shapes = [
        middle(read(f)[0], 53.014)[0] for f in (args.before, args.source / "open.glb")
    ]
    target = np.array(
        records["section"]["measurements_mm"][1]["projected_middle_span_mm"]
    )
    assert records["compare"]["matched_parts_outside_sleeve"] == 46
    assert np.allclose(target, 14.8, atol=0.01), target
    relaxed, pulled = [
        a["stations_mm"]["guard_length"] for a in records["motion"]["sources"]
    ]
    stroke = records["motion"]["stroke_mm"]
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
    ax.set_axis_off()

    def text(x, y, t, pt=8.7, c=INK, b=False, ha="left"):
        ax.text(
            x,
            y,
            t,
            fontsize=pt,
            color=c,
            weight="bold" if b else "normal",
            ha=ha,
            va="center",
        )

    def rule(y):
        ax.plot([13, 197], [y, y], lw=0.7, color=RULE)

    def place(name, x, y, w, h):
        image = plt.imread(args.output / f"{name}.jpg")
        factor = min(w / image.shape[1], h / image.shape[0])
        ih, iw = np.array(image.shape[:2]) * factor
        left = x + (w - iw) / 2
        top = y + (h - ih) / 2
        ax.imshow(image, extent=(left, left + iw, top + ih, top), aspect="auto")
        return left, iw

    text(13, 10.2, "BLOCKDIAMOND    /    B4    /    BLUE .3", 9.0, BLUE, True)
    text(197, 10.2, "STUDY 09     /     PART 13", 9.0, INK, True, "right")
    rule(15)
    text(12.7, 25, "A rounded-square spiral", 18.9, INK, True)
    text(
        13,
        34,
        "The ribs have flatter faces and rounded corners. Both end cuffs retain their circular seat profiles.",
        9.45,
        SUB,
    )
    x0, w0 = place("compare", 13, 47, 184, 96)
    text(x0 + w0 * 0.25, 42.1, "08    /    Round", 10.0, INK, True, "center")
    text(x0 + w0 * 0.75, 42.1, "09    /    Rounded square", 10.0, BLUE, True, "center")
    text(
        105,
        148.2,
        "Same camera angle and scale. Only the black spiral changes.",
        8.5,
        SUB,
        False,
        "center",
    )
    rule(154)
    text(13, 163.6, "Across the middle", 12.3, INK, True)
    for j, (label, geom) in enumerate(zip(["08", "09"], shapes, strict=True)):
        left = 13 + j * 52
        panel = fig.add_axes((left / 210, (297 - 217.0) / 297, 49.3 / 210, 48.3 / 297))
        profile(panel, geom, 8.7)
        text(left + 2.8, 171.3, label, 8.0, BLUE if j else SUB, True)
    diagonal = records["section"]["measurements_mm"][1]["maximum_projected_span_mm"]
    text(
        122, 173.9, f"The new ribs span {target[0]:.2f} × {target[1]:.2f} mm", 8.65, SUB
    )
    text(122, 179.0, f"across flats and about {diagonal:.2f} mm", 8.65, SUB)
    text(122, 184.1, "across the rounded corners.", 8.65, SUB)
    for j, (col, what) in enumerate(
        [
            (SLATE, "Rib at the cut"),
            (SOFT, "Adjacent turns"),
            ("#92bce9", "Fixed center rail"),
            (ACCENT, "Four cables"),
        ]
    ):
        yy = 192.7 + j * 6.1
        ax.add_patch(
            studio.mpl.patches.Rectangle(
                (122, yy - 1.45), 3.3, 2.9, facecolor=col, edgecolor="none"
            )
        )
        text(128.0, yy, what, 8.5, INK)
    rule(222.5)
    text(13, 231, "Trigger travel", 12.3, INK, True)
    x1, w1 = place("motion", 13, 236.5, 88, 47.5)
    text(x1 + w1 / 4, 287.5, "Released", 8.0, SUB, True, "center")
    text(x1 + w1 * 3 / 4, 287.5, "Full pull", 8.0, BLUE, True, "center")
    place("hero", 103.5, 236.5, 32.5, 47.5)
    for j, (what, n) in enumerate(
        [("At rest", relaxed), ("At full pull", pulled), ("Travel", stroke)]
    ):
        yy = 242.0 + j * 9.1
        text(142, yy, what, 8.65, SUB)
        text(197, yy, f"{n:.2f} mm", 9, BLUE if j == 2 else INK, True, "right")
    text(142, 270.2, "CAD motion only. Check both", 8, SUB)
    text(142, 275.1, "bonds and the spring return", 8, SUB)
    text(142, 280, "on a physical sample.", 8, SUB)
    text(197, 292.4, "Unprinted souvenir. Never for climbing.", 7.5, SUB, True, "right")
    fig.savefig(
        args.output / "study.pdf",
        dpi=265,
        metadata={"Title": "BlockDiamond B4 Study 09 · A rounded-square spiral"},
    )
    fig.savefig(args.output / "study.png", dpi=186)
    plt.close(fig)
    print("A4 overview ready.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("views", nargs="*", default=list(VIEWS))
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--before", type=Path, default=PREVIOUS)
    parser.add_argument("--output", type=Path, default=ROOT / "art")
    parser.add_argument("--sheet-only", action="store_true")
    parser.add_argument("--width", type=int)
    parser.add_argument("--spp", type=int, default=100)
    parser.add_argument("--threads", type=int, default=6)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    studio.dr.set_thread_count(args.threads)
    if args.sheet_only:
        sheet(args)
        return
    for mode in args.views:
        if mode == "section":
            section(args)
        elif mode in VIEWS:
            scene(args, mode)
        else:
            parser.error(mode)
    if set(args.views) >= set(VIEWS):
        sheet(args)


if __name__ == "__main__":
    main()
