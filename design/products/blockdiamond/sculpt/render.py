"""Studio projections of the Study 05 and 06 B4 GLBs, in millimetres.

Run python -m design.products.blockdiamond.sculpt.render with the existing
Mitsuba environment. Each comparison uses a single orthographic camera, no
mesh scaling, and coincident axle elevations. The marks view uses three
registered close-ups at one common scale on the released assembly.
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
from ..extend import render as extension

ROOT = studio.BASE / "sculpt"
PREVIOUS = studio.BASE / "extend" / "open.glb"
VIEWS = (
    "compare",
    "caps",
    "stem",
    "marks",
    "motion",
    "detail",
    "hero",
    "xray",
    "reveal",
    "crimps",
)
SHEET_VIEWS = ("compare", "caps", "stem", "marks", "motion", "detail")
INK, BLUE, SUB = direct.INK, direct.BLUE, direct.SUB
plt = studio.plt


def source_record(path, items):
    return {
        "file": f"{path.parent.name}/{path.name}",
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "parts": len(items),
    }


def measurements(items):
    stations = direct.stations(items)
    guide = direct.box([p for p in items if p.number == 3])
    spiral = direct.box([p for p in items if p.number == 13])
    caps = direct.box([p for p in items if p.number in (11, 12)])
    return {
        k: round(float(v), 4)
        for k, v in {
            "guide_face_to_seat": stations["nose"] - stations["guard"],
            "guide_overall": np.ptp(guide[:, 1]),
            "guide_width": np.ptp(guide[:, 2]),
            "guide_depth": np.ptp(guide[:, 0]),
            "spiral_length": stations["guard_length"],
            "spiral_diameter": np.ptp(spiral[:, 0]),
            "cap_width": np.ptp(caps[:, 0]),
            "body_length": np.ptp(direct.box(items)[:, 1]),
        }.items()
    }


def pair(args, mode):
    """Compare the same pose from two model generations at a single scale."""
    width, yaw, pitch, field, top, bottom = {
        "compare": (1480, -66, 4, 170, 31, -179),
        "caps": (1630, 0, 0, 113, 24.5, -23.5),
        "stem": (1650, -90, 0, 153, -21.25, -88.7),
    }[mode]
    width = args.width or width
    matrix = studio.rotate(pitch, 0) @ studio.rotate(yaw, 1)
    allparts, refs, measures, axes = [], [], [], []
    for sign, path in zip(
        (-1, 1), (args.before, args.source / "open.glb"), strict=True
    ):
        items = studio.read_parts(path)
        refs.append(source_record(path, items))
        measures.append(measurements(items))
        for part in items:
            part.shape.apply_transform(matrix)
        lo, hi = direct.box(items)
        assert max(abs(hi[0]), abs(lo[0])) < field / 4, (lo, hi)
        if mode == "compare":
            assert lo[1] >= bottom and hi[1] <= top
        xy = (sign * field / 4, -(top + bottom) / 2)
        axes.append(xy)
        for part in items:
            part.shape.apply_translation((*xy, 0.05 - lo[2]))
        allparts.extend(items)
    return allparts, {
        "width_px": width,
        "height_px": round(width * (top - bottom) / field),
        "sources": refs,
        "measurements_mm": measures,
        "spp": args.spp,
        "axle_xy_mm": axes,
        "field_mm": field,
        "rotation_degrees": [[0, pitch, yaw]] * 2,
    }


def hero(args):
    """The same head-down orientation as the user's reference photograph."""
    path = args.source / "open.glb"
    parts = studio.read_parts(path)
    angles = [141, 7, -73]
    matrix = (
        studio.rotate(angles[0], 2)
        @ studio.rotate(angles[1], 0)
        @ studio.rotate(angles[2], 1)
    )
    for p in parts:
        p.shape.apply_transform(matrix)
    lo, hi = direct.box(parts)
    xy = -(lo + hi)[:2] / 2
    for p in parts:
        p.shape.apply_translation([*xy, 0.10 - lo[2]])
    width = args.width or 1360
    field = hi[0] - lo[0] + 20
    return parts, {
        "width_px": width,
        "height_px": round(width * (hi[1] - lo[1] + 24) / field),
        "field_mm": field,
        "axle_xy_mm": [xy.tolist()],
        "rotation_degrees": [angles],
        "sources": [source_record(path, parts)],
        "spp": args.spp,
    }


def rendered(parts, meta, mode):
    scene = studio.studio(
        parts, meta["field_mm"], meta["width_px"], meta["height_px"], meta["spp"], mode
    )
    rgb = np.asarray(studio.mi.render(scene, seed=350))[:, :, :3] * 1.17
    k = 0.74
    rgb = np.minimum(rgb, k) + (1 - k) * (1 - np.exp(-np.maximum(0, rgb - k) / (1 - k)))
    bitmap = studio.mi.Bitmap(np.ascontiguousarray(rgb)).convert(
        studio.mi.Bitmap.PixelFormat.RGB, studio.mi.Struct.Type.UInt8, True
    )
    return np.array(bitmap)


def marks(args):
    """Show front and reverse engraving locations with no projection labels on the parts."""
    source = args.source / "open.glb"
    items = studio.read_parts(source)
    columns = []
    field = 42.0
    width = (args.width or 1890) // 3
    panel_h = round(width * 0.815)
    meta = {
        "sources": [source_record(source, items)],
        "width_px": width * 3,
        "height_px": panel_h,
        "spp": args.spp,
        "panel_field_mm": field,
        "locations": [],
    }
    for mark, yaw in (("badge", -90), ("size", -90), ("model", 90)):
        model = studio.read_parts(source)
        part = next((p for p in model if p.number == 18 and p.label == mark), None)
        if part is None:
            raise ValueError(f"Missing {mark} geometry in {source}")
        where = part.shape.bounds.mean(axis=0)
        meta["locations"].append(
            {"symbol": mark, "center_mm": np.round(where, 3).tolist(), "yaw_deg": yaw}
        )
        matrix = studio.rotate(yaw, 1)
        # Preserve a straight vertical axis through each panel. Keep the tip
        # of the thumb rest and enough loop to identify the marked surface.
        for p in model:
            p.shape.apply_transform(matrix)
        y = where[1] if mark == "badge" else -118.30
        xy = (0, -y)
        dz = 0.05 - direct.box(model)[0, 2]
        for p in model:
            p.shape.apply_translation([*xy, dz])
        ref = dict(meta, field_mm=field, width_px=width)
        columns.append(rendered(model, ref, "markings"))
    return np.concatenate(columns, axis=1), meta


def panel_strip(path, rgb, titles, notes=None):
    """Add a typographic strip outside the original image, leaving its camera scale intact."""
    h, w = rgb.shape[:2]
    dpi = w / 10.2
    gap = round(w * (0.090 if notes else 0.068))
    n = len(titles)
    fig = plt.figure(figsize=(w / dpi, (h + gap) / dpi), dpi=dpi)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, w), ylim=(h + gap, 0))
    ax.set_axis_off()
    ax.imshow(rgb, extent=(0, w, h + gap, gap), aspect="auto", interpolation="none")
    for i, title in enumerate(titles):
        x = (i + 0.5) * w / n
        ax.text(
            x,
            gap * (0.33 if notes else 0.50),
            title,
            fontsize=14.1 if n == 2 else 12.6,
            ha="center",
            va="center",
            color=INK if i == 0 and n == 2 else BLUE,
            weight="bold",
        )
        if notes:
            ax.text(
                x,
                gap * 0.72,
                notes[i],
                fontsize=10,
                ha="center",
                va="center",
                color=SUB,
            )
        if i:
            xx = w * i / n
            ax.plot([xx, xx], [0.21 * gap, 0.79 * gap], color="#bdccdc", lw=0.72)
            if n == 3:
                ax.plot([xx, xx], [gap, h + gap], color="#ffffff", lw=2.0)
    ax.plot([0, w], [gap, gap], color="#c0ced9", lw=0.72)
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)


def make(args, mode):
    tick = monotonic()
    path = args.output / mode
    if mode == "marks":
        rgb, meta = marks(args)
    else:
        if mode in ("compare", "caps", "stem"):
            parts, meta = pair(args, mode)
        elif mode == "hero":
            parts, meta = hero(args)
        elif mode == "detail":
            parts, meta = extension.closeup(args, mode)
        else:
            parts, meta = direct.layout(args, mode)
        lighting = "markings" if mode in ("caps", "stem", "crimps", "detail") else mode
        rgb = rendered(parts, meta, lighting)
    studio.mi.Bitmap(np.ascontiguousarray(rgb)).write(
        str(path.with_suffix(".jpg")), quality=96
    )
    png = path.with_suffix(".png")
    if mode == "compare":
        panel_strip(png, rgb, ("05    /    Earlier B4", "06    /    Revised B4"))
    elif mode == "caps":
        panel_strip(png, rgb, ("05    /    Arm guard", "06    /    Triangular guard"))
    elif mode == "stem":
        panel_strip(
            png,
            rgb,
            ("05    /    Tall guide", "06    /    Low guide"),
            [
                f"{v['guide_face_to_seat']:.1f} mm guide    ·    {v['spiral_length']:.1f} mm spiral"
                for v in meta["measurements_mm"]
            ],
        )
    elif mode == "marks":
        panel_strip(
            png,
            rgb,
            (
                "Guide    /    Front",
                "Thumb rest    /    Front",
                "Thumb rest    /    Back",
            ),
        )
    elif mode == "motion":
        a, b = meta["center_stations_mm"]
        meta["motion_mm"]["guard_length"] = round(
            b["guard_length"] - a["guard_length"], 4
        )
        assert (
            abs(meta["motion_mm"]["nose"]) < 1e-4
            and abs(meta["motion_mm"]["guard"]) < 1e-4
        )
        assert (
            abs(meta["motion_mm"]["guard_length"] - meta["motion_mm"]["trigger"]) < 1e-3
        )
        extension.diagram(png, rgb, parts, meta)
        extension.diagram(args.output / "path-motion.png", rgb, parts, meta, trace=True)
    elif mode == "xray":
        direct.trace_wires(png, rgb, parts, meta)
    elif mode == "reveal":
        annotate(png, rgb, ("Spiral in place", "Spiral removed"))
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(
        f"{mode} {meta['width_px']}×{meta['height_px']} {monotonic() - tick:.1f}s",
        flush=True,
    )


def sheet(args):
    """A4 comparison. All dimensions come from the same registered model pairs."""
    studio.mpl.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    art = args.output
    srcs = {
        p.parent.name + "/" + p.name: p
        for p in (args.before, args.source / "open.glb", args.source / "closed.glb")
    }
    imgs, metrics = {}, {}
    for name in SHEET_VIEWS:
        m = json.loads((art / f"{name}.json").read_text())
        for src in m["sources"]:
            assert (
                sha256(srcs[src["file"]].read_bytes()).hexdigest() == src["sha256"]
            ), f"Stale view {name}"
        metrics[name] = m
        imgs[name] = plt.imread(art / f"{name}.jpg")
    a, b = metrics["compare"]["measurements_mm"]
    assert (
        metrics["stem"]["measurements_mm"]
        == metrics["caps"]["measurements_mm"]
        == [a, b]
    )
    stroke = metrics["motion"]["motion_mm"]["trigger"]
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
    ax.set_axis_off()

    def label(x, y, text, sz=8.9, c=INK, b=True, ha="left"):
        ax.text(
            x,
            y,
            text,
            fontsize=sz,
            color=c,
            weight="bold" if b else "normal",
            ha=ha,
            va="center",
        )

    def rule(y):
        ax.plot([13, 197], [y, y], lw=0.65, color="#adbed0")

    def place(name, x, y, w, h):
        img = imgs[name]
        ratio = img.shape[0] / img.shape[1]
        pw = min(w, h / ratio)
        ph = pw * ratio
        u = x + (w - pw) / 2
        v = y + (h - ph) / 2
        ax.imshow(img, extent=(u, u + pw, v + ph, v), aspect="auto")
        return u, pw

    label(13, 11, "BLOCKDIAMOND    /    B4    /    BLUE .3", 9.0, BLUE)
    label(197, 11, "STUDY  06", 9, INK, True, "right")
    rule(16)
    label(12.7, 26, "Triangular guards and a slimmer cable guide", 17.6)
    label(
        13,
        36,
        "Each pair shows Study 05 on the left and Study 06 on the right at the same scale.",
        9.2,
        SUB,
        False,
    )
    x, w = place("compare", 13, 49, 94, 117)
    label(x + w / 4, 44.3, "05    /    Earlier", 9.3, INK, True, "center")
    label(x + 3 * w / 4, 44.3, "06    /    Revised", 9.3, BLUE, True, "center")
    label(113, 44.3, "Axle guards", 9.5, BLUE)
    place("caps", 113, 49, 84, 36)
    label(113, 90, "A rounded triangle covers each outer O-ring.", 8.4, SUB, False)
    label(113, 102, "Fixed guide and spiral", 9.5, BLUE)
    place("stem", 113, 106, 84, 40.5)
    for j, caption in enumerate(
        (
            f"Guide height    {a['guide_face_to_seat']:.1f}  →  {b['guide_face_to_seat']:.1f} mm from rim to seat",
            f"Guide width    {a['guide_width']:.1f}  →  {b['guide_width']:.1f} mm",
            f"Spiral length    {a['spiral_length']:.1f}  →  {b['spiral_length']:.1f} mm at rest",
            f"Spiral diameter    {a['spiral_diameter']:.1f}  →  {b['spiral_diameter']:.1f} mm",
        )
    ):
        label(113, 149.2 + j * 5.3, caption, 8.55, SUB, False)
    rule(171)
    label(13, 180, "Three small marks", 11.6)
    place("marks", 13, 186, 184, 50.1)
    for i, caption in enumerate(
        ("Guide    /    Front", "Thumb rest    /    Front", "Thumb rest    /    Back")
    ):
        label(13 + (i + 0.5) * 184 / 3, 241, caption, 8.45, BLUE, True, "center")
    label(13, 252, "What moves", 9.6)
    label(
        13,
        259,
        f"The trigger travels {stroke:.2f} mm. The guide stays pinned. The spiral extends from {b['spiral_length']:.2f} to {b['spiral_length'] + stroke:.2f} mm.",
        8.85,
        SUB,
        False,
    )
    label(13, 270, "Finish", 9.6)
    label(
        13,
        277,
        "White paint picks out the diamond, .3 size and B4 name. The trigger stays plain.",
        8.85,
        SUB,
        False,
    )
    rule(283)
    label(
        13,
        289,
        "CAD projections. The sleeve, pins and cable return still need a physical test.",
        7.45,
        SUB,
        False,
    )
    label(197, 289, "Souvenir only. Never for climbing.", 7.5, INK, True, "right")
    fig.savefig(
        art / "study.pdf",
        dpi=240,
        metadata={"Title": "BlockDiamond B4 Study 06 · Shape and markings"},
    )
    fig.savefig(art / "study.png", dpi=182)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("modes", nargs="*", default=list(VIEWS))
    p.add_argument("--source", type=Path, default=ROOT)
    p.add_argument("--before", type=Path, default=PREVIOUS)
    p.add_argument("--output", type=Path, default=ROOT / "art")
    p.add_argument("--width", type=int)
    p.add_argument("--spp", type=int, default=100)
    p.add_argument("--threads", type=int, default=7)
    p.add_argument("--sheet-only", action="store_true")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    studio.dr.set_thread_count(args.threads)
    if not args.sheet_only:
        for mode in args.modes:
            if mode not in VIEWS:
                p.error(mode)
            make(args, mode)
    if args.sheet_only or set(SHEET_VIEWS) <= set(args.modes):
        sheet(args)


if __name__ == "__main__":
    main()
