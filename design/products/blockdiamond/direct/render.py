"""Render the actual B4 direct-drive GLBs, their cable centerlines and an A4 sheet.

Run python -m design.products.blockdiamond.direct.render from the repository
root after building the two poses. Requires Mitsuba and the same packages as
blockdiamond.render. --width 540 --spp 4 --output DIR makes small previews.
The comparison and face pairs use one scale with a common axle datum.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

import numpy as np

from .. import render as studio
from ..compare_shell import annotate

ROOT = studio.BASE / "direct"
# Image width in pixels, then in-plane roll, view elevation and yaw in degrees.
MODES = {
    "comparison": (1440, 0, 5, -66),
    "hero": (1080, -17, 8, -60),
    "faces": (1520, 0, 4, -90),
    "profile": (1580, 0, 86, -90),
    "detail": (1380, 73, 13, -64),
    "xray": (1040, 0, 0, -65),
    "motion": (1540, 0, 0, -65),
    "reveal": (1500, 0, 6, -67),
    "crimps": (1120, 0, -64, -30),
}
LABELS = {
    "comparison": ("03    /    Moving collar", "04    /    Direct cables"),
    "faces": ("Front", "Back"),
    "profile": ("03    /    Trigger from above", "04    /    Trigger from above"),
    "motion": ("Released", "Pulled"),
    "reveal": ("Spiral in place", "Spiral removed"),
}
INK = "#152d45"
SUB = "#41596c"
BLUE = "#135199"
ROUTES = ("#007c71", "#ae355b", "#1558b2", "#b95a0d")
SHEET_VIEWS = ("comparison", "xray", "faces", "profile")


def is_lead(part):
    return part.number == 17 and "cable" in part.label


def grip(part):
    return part.number == 5 or part.label in ("trigger", "grip")


def box(parts):
    limits = np.array([p.shape.bounds for p in parts])
    return np.array((limits[:, 0, :].min(0), limits[:, 1, :].max(0)))


def stations(items):
    """Measure the assembly vertically, before any camera transforms."""
    guard = box([v for v in items if v.number == 13])[:, 1]
    return {
        "trigger": float(box([v for v in items if grip(v)])[:, 1].mean()),
        "nose": float(box([v for v in items if v.number == 3])[1, 1]),
        "guard": float(guard[1]),
        "guard_length": float(np.ptp(guard)),
    }


def mids(part):
    """Recover wire centers from groups of ten radial vertices in assembly.tubing."""
    rings = part.shape.vertices.reshape((-1, 10, 3))
    centers = np.mean(rings, axis=1)
    r = np.linalg.norm(rings - centers[:, None, :], axis=2)
    assert np.max(np.abs(r - 0.305)) < 1.0e-4, part.name
    return centers


def layout(args, mode):
    w, roll, elev, yaw = MODES[mode]
    paths = [args.source / "open.glb"]
    if mode in ("comparison", "profile"):
        paths.insert(0, args.before)
    if mode == "motion":
        paths.append(args.source / "closed.glb")
    if mode in ("faces", "reveal"):
        paths.append(paths[0])
    groups, sources, views, landmarks = [], [], [], []
    for ix, path in enumerate(paths):
        angle = -yaw if mode == "faces" and ix else yaw
        view = studio.rotate(roll, 2) @ studio.rotate(elev, 0) @ studio.rotate(angle, 1)
        items = studio.read_parts(path)
        if mode == "reveal" and ix == 1:
            assert any(p.number == 13 for p in items)
            items = [p for p in items if p.number != 13]
        if mode == "crimps":
            # Hide the fixed stem. Leave the actual leads, sleeves and
            # finger bar in their assembled positions.
            items = [
                p for p in items if p.number in (3, 5, 13, 17) or p.label == "splice"
            ]
        if mode == "motion":
            landmarks.append(stations(items))
        if mode == "profile":
            items = [p for p in items if grip(p)]
            assert items, "Missing trigger geometry"
            middle = box(items).mean(axis=0)
            for part in items:
                part.shape.apply_translation(-middle)
        for item in items:
            if not np.isfinite(item.shape.vertices).all():
                raise ValueError(f"Invalid vertices on {item.name}")
            item.shape.apply_transform(view)
        groups.append(items)
        sources.append(
            {
                "file": f"{path.parent.name}/{path.name}",
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "parts": len(items),
            }
        )
        views.append([roll, elev, angle])
    all_parts = [p for group in groups for p in group]
    lo, hi = box(all_parts)
    width = args.width or w
    if mode == "hero":
        cx, cy = (lo[:2] + hi[:2]) / 2
        field = max((hi[0] - lo[0]) * 1.22, (hi[1] - lo[1]) * 1.11 / 1.67)
        vertical = field * 1.67
        xy = [(-cx, -cy)]
    elif mode == "detail":
        use = [p for p in all_parts if p.number not in {1, 2, 4}]
        ll, hh = box(use)
        cx, cy = (ll[:2] + hh[:2]) / 2
        field = max(hh[0] - ll[0] + 14, (hh[1] - ll[1] + 13) / 0.76)
        vertical = field * 0.76
        xy = [(-cx, -cy)]
    elif mode == "xray":
        floor = min(p.shape.bounds[0, 1] for p in all_parts if grip(p)) - 8
        top = hi[1] + 7
        vertical = top - floor
        field = max(2 * max(abs(hi[0]), abs(lo[0])) + 11, vertical / 1.54)
        xy = [(0, -(top + floor) / 2)]
    elif mode == "crimps":
        splices = [p for p in all_parts if p.label == "splice"]
        assert len(splices) == 2
        cx, cy = box(splices).mean(0)[:2]
        field, vertical = 34, 23.4
        xy = [(-cx, -cy)]
    else:
        hw = max(abs(hi[0]), abs(lo[0]))
        edge = 6 if mode == "profile" else 10
        lower, upper = lo[1] - edge, hi[1] + edge
        if mode in ("reveal", "motion"):
            lower = min(p.shape.bounds[0, 1] for p in all_parts if grip(p)) - 10
        elif mode == "faces":
            upper = max(p.shape.bounds[1, 1] for p in all_parts if grip(p)) + 20
        half = hw + (9.5 if mode == "comparison" else 7)
        vertical, field = upper - lower, half * 4
        xy = [(s * half, -(lower + upper) / 2) for s in (-1, 1)]
    height = round(width * vertical / field)
    # Keep each assembly tangent to its own background. Shadows sit behind
    # the same rendered surfaces at both ends of the motion.
    for group, (dx, dy) in zip(groups, xy, strict=True):
        dz = 0.05 - box(group)[0, 2]
        for part in group:
            part.shape.apply_translation([dx, dy, dz])
    meta = {
        "sources": sources,
        "width_px": width,
        "height_px": height,
        "field_mm": field,
        "rotation_degrees": views,
        ("part_xy_mm" if mode == "profile" else "axle_xy_mm"): np.array(xy).tolist(),
        "spp": args.spp,
    }
    if mode == "motion":
        meta["center_stations_mm"] = landmarks
        meta["motion_mm"] = {
            k: round(landmarks[0][k] - landmarks[1][k], 4) or 0.0 for k in landmarks[0]
        }
    return all_parts, meta


def trace_wires(path, rgb, parts, meta):
    """Use the rendered assembly as a light plate under a 1:1 cable projection."""
    plt = studio.plt
    height, width = rgb.shape[:2]
    points = [mids(p) for p in parts if is_lead(p)]
    count = len(meta["sources"])
    assert len(points) == 4 * count, (
        f"Expected one distinct path per lobe, got {len(points)}"
    )
    points.sort(key=lambda q: q[0, 0])
    dpi = width / (6.5 if count == 1 else 10.2)
    fig = plt.figure(figsize=(width / dpi, height / dpi), dpi=dpi)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, width), ylim=(height, 0))
    ax.set_axis_off()
    ax.imshow(
        rgb,
        extent=(0, width, height, 0),
        alpha=0.34,
        interpolation="none",
        aspect="auto",
    )
    px = width / meta["field_mm"]
    line = 0.61 * px * 72 / dpi
    info = []
    for q, col in zip(points, ROUTES * count, strict=True):
        x, y = width / 2 + px * q[:, 0], height / 2 - px * q[:, 1]
        assert min(x) > 0 and max(x) < width and min(y) > 0 and max(y) < height
        ax.plot(
            x,
            y,
            lw=line + 0.85,
            c="white",
            solid_capstyle="round",
            solid_joinstyle="round",
        )
        ax.plot(x, y, lw=line, c=col, solid_capstyle="round", solid_joinstyle="round")
        info.append(
            {
                "color": col,
                "stations": len(q),
                "path_length_mm": round(
                    float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum()), 4
                ),
            }
        )
    meta["projected_leads"] = info
    if count == 2:
        x0 = width / 2
        for key, name in [("nose", "Nose"), ("trigger", "Grip")]:
            dy = meta["motion_mm"][key]
            rows = [
                height / 2 - px * (center[key] + meta["axle_xy_mm"][0][1])
                for center in meta["center_stations_mm"]
            ]
            for j, y in enumerate(rows):
                ax.plot([x0 - 5 * px, x0 + 5 * px], [y, y], color=SUB, lw=0.8)
                sign = 2 * j - 1
                start = x0 + sign * 5 * px
                end = x0 + sign * (x0 / 2 - 16 * px)
                ax.plot([start, end], [y, y], dashes=[1.9, 2.6], color=SUB, lw=0.65)
            ax.annotate(
                "",
                (x0, rows[1]),
                (x0, rows[0]),
                arrowprops={
                    "arrowstyle": "<->",
                    "lw": 1,
                    "color": BLUE,
                    "shrinkA": 1,
                    "shrinkB": 1,
                },
            )
            ax.text(
                x0,
                rows[0] - 1.9 * px,
                f"{name}\n{dy:.2f} mm",
                ha="center",
                va="bottom",
                weight="bold",
                color=BLUE,
                fontsize=9.5,
            )
        for ix, (label, xpos) in enumerate(
            zip(("Released", "Pulled"), (0.25, 0.75), strict=True)
        ):
            ax.text(
                xpos * width,
                4.0 * px,
                label,
                ha="center",
                va="center",
                weight="bold",
                color=INK if ix == 0 else BLUE,
                fontsize=12,
            )
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)


def make(args, mode):
    start = monotonic()
    parts, meta = layout(args, mode)
    field, w, h = meta["field_mm"], meta["width_px"], meta["height_px"]
    scene = studio.studio(
        parts,
        field,
        w,
        h,
        args.spp,
        "markings" if mode in ("faces", "profile", "crimps") else mode,
    )
    v = np.asarray(studio.mi.render(scene, seed=246))[:, :, :3] * 1.17
    limit = 0.74
    v = np.minimum(v, limit) + (1 - limit) * (
        1 - np.exp(-np.maximum(0, v - limit) / (1 - limit))
    )
    bitmap = studio.mi.Bitmap(np.ascontiguousarray(v)).convert(
        studio.mi.Bitmap.PixelFormat.RGB, studio.mi.Struct.Type.UInt8, True
    )
    path = args.output / mode
    bitmap.write(str(path.with_suffix(".jpg")), quality=96)
    if mode == "xray":
        trace_wires(path.with_suffix(".png"), np.asarray(bitmap), parts, meta)
    elif mode in LABELS:
        if mode == "motion":
            trace_wires(
                args.output / "path-motion.png", np.asarray(bitmap), parts, meta
            )
        annotate(path.with_suffix(".png"), np.asarray(bitmap), LABELS[mode])
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{mode} {w}×{h} {monotonic() - start:.1f}s", flush=True)


def sheet(args):
    plt = studio.plt
    studio.mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    output = args.output
    old = args.before
    new = args.source / "open.glb"
    size = {}
    for path in (old, new):
        lo, hi = box(studio.read_parts(path))
        size[path] = float(hi[1] - lo[1])
    views = {}
    opened, pulled = [
        stations(studio.read_parts(args.source / name))
        for name in ("open.glb", "closed.glb")
    ]
    pull = opened["trigger"] - pulled["trigger"]
    for key in ("nose", "guard"):
        assert abs(opened[key] - pulled[key] - pull) < 0.001
    assert abs(opened["guard_length"] - pulled["guard_length"]) < 0.001
    for mode in SHEET_VIEWS:
        file = "xray.png" if mode == "xray" else mode + ".jpg"
        meta = json.loads((output / (mode + ".json")).read_text())
        for source in meta["sources"]:
            path = (
                old
                if source["file"].startswith(old.parent.name + "/")
                else args.source / Path(source["file"]).name
            )
            assert source["sha256"] == sha256(path.read_bytes()).hexdigest()
        views[mode] = plt.imread(output / file)
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
    ax.set_axis_off()

    def label(x, y, words, sz=9, color=INK, bold=False, align="left"):
        ax.text(
            x,
            y,
            words,
            fontsize=sz,
            ha=align,
            va="center",
            color=color,
            weight="bold" if bold else "normal",
        )

    def rule(y):
        ax.plot([13, 197], [y, y], lw=0.7, color="#b0c2d2")

    def photo(mode, x, y, w, h):
        g = views[mode]
        ratio = g.shape[0] / g.shape[1]
        act = min(w, h / ratio)
        u = x + (w - act) / 2
        v = y + (h - act * ratio) / 2
        ax.imshow(g, extent=(u, u + act, v + act * ratio, v), aspect="auto")
        return u, act

    label(13, 11, "BLOCKDIAMOND    /    B4", 9, BLUE, True)
    label(197, 11, "04    /    DIRECT PULL", 9, INK, True, "right")
    rule(16)
    label(12.7, 26, "Four cables reach the trigger", 18.5, INK, True)
    label(
        13,
        36,
        "Each lobe has its own cable. The spiral protects all four. O-rings at the head provide the return force.",
        9.4,
        SUB,
    )
    cx, cw = photo("comparison", 13, 49, 106, 125)
    label(cx + cw * 0.25, 44, "03  /  Collar", 9, INK, True, "center")
    label(cx + cw * 0.75, 44, "04  /  Direct", 9, BLUE, True, "center")
    label(cx + cw * 0.25, 179, f"{size[old]:.1f} mm", 9, INK, True, "center")
    label(cx + cw * 0.75, 179, f"{size[new]:.1f} mm", 9, BLUE, True, "center")
    label(158, 44, "Cable paths", 9, BLUE, True, "center")
    photo("xray", 120, 49, 77, 125)
    label(158, 179, "Color traces each wire", 8.6, SUB, False, "center")
    rule(186)
    label(13, 195, "A curved grip on both sides", 12.5, INK, True)
    fx, fw = photo("faces", 13, 201, 111, 76)
    label(fx + fw * 0.25, 281, "Front", 8.4, BLUE, True, "center")
    label(fx + fw * 0.75, 281, "Back", 8.4, BLUE, True, "center")
    label(128, 209, "What changed", 9.5, BLUE, True)
    for j, s in enumerate(
        [
            "Two crimps secure four cables",
            "under the grip. A bonded joint",
            "links the nose to the grip.",
            f"Both move {pull:.2f} mm in CAD.",
            "",
            f"The spiral stays {opened['guard_length']:.1f} mm long.",
            "Both faces of the grip taper",
            "toward rounded tips.",
        ]
    ):
        label(128, 218 + j * 5.0, s, 8.65, SUB)
    px, pw = photo("profile", 128, 260, 69, 16)
    label(px + pw * 0.25, 281, "03  /  Top", 8.4, INK, True, "center")
    label(px + pw * 0.75, 281, "04  /  Top", 8.4, BLUE, True, "center")
    rule(286)
    label(
        13,
        291,
        "03 and 04 share a scale. Lengths exclude webbing.",
        7.5,
        SUB,
    )
    label(197, 291, "Unprinted souvenir. Never for climbing.", 7.5, INK, True, "right")
    fig.savefig(
        output / "study.pdf",
        dpi=230,
        metadata={"Title": "BlockDiamond B4 · Four direct leads"},
    )
    fig.savefig(output / "study.png", dpi=175)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("modes", nargs="*", default=list(MODES))
    p.add_argument("--source", type=Path, default=ROOT)
    p.add_argument("--before", type=Path, default=studio.BASE / "rings/open.glb")
    p.add_argument("--output", type=Path, default=ROOT / "art")
    p.add_argument("--width", type=int)
    p.add_argument("--spp", type=int, default=81)
    p.add_argument("--threads", type=int, default=7)
    p.add_argument("--sheet-only", action="store_true")
    args = p.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    studio.dr.set_thread_count(args.threads)
    if not args.sheet_only:
        for mode in args.modes:
            if mode not in MODES:
                p.error(mode)
            make(args, mode)
    if args.sheet_only or set(SHEET_VIEWS) <= set(args.modes):
        sheet(args)


if __name__ == "__main__":
    main()
