"""Orthographic O-ring study views from the two exported assembly GLBs.

Run python -m design.products.blockdiamond.rings.render from the repository
root with the same Python environment as blockdiamond.render. Run a quick
layout check with --width 520 --spp 4 --output build/blockdiamond/rings/art/pilot.

The cutaway hides the near end cover and fasteners. Only the displayed rubber
rings change color. All view coordinates are in mm after the GLB conversion.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

import numpy as np

from .. import render as studio
from ..compare_shell import annotate
from . import head

SOURCE = studio.BASE / "rings"
# Width, spin, tilt, yaw. The view along +Z is the lobe face.
MODES = {
    "hero": (1060, -14, 8, -63),
    "detail": (1400, 74, 8, -57),
    "comparison": (1380, 0, 5, -66),
    "motion": (1480, 0, 4, -60),
    "cutaway": (1540, 0, 6, -12),
    "sleeve": (1320, 0, -3, -17),
}
LABELS = {
    "comparison": ("01   /   Exposed posts", "03   /   O-ring return"),
    "motion": ("Trigger released", "Trigger pulled"),
    "cutaway": ("Released   /   Resting preload", "Pulled   /   Stretched ring"),
    "sleeve": ("Spiral protector", "Cover off   /   Trigger loop"),
}
AMBER = "FF941C"


def reveal(parts):
    """Look down the axle at an exposed outer return in its actual groove."""
    kept = []
    hidden = []
    highlighted = []
    for item in parts:
        name = item.label.lower()
        if any(
            token in {"ring", "oring", "o-ring", "return"} for token in name.split("_")
        ):
            item.color = AMBER
            item.steel = False
            highlighted.append(item.name)
        center = item.shape.bounds.mean(axis=0)
        if ("cap" in name and center[2] > 0) or (
            ("screw" in name or "bolt" in name) and item.shape.extents[2] > 35
        ):
            hidden.append(item.name)
        else:
            kept.append(item)
    if len(highlighted) != 4:
        raise ValueError(
            f"Expected one ring on each of four lobes, found {highlighted}"
        )
    return kept, hidden, highlighted


def uncover(parts):
    """Show the two straight runs of the internal loop, without the guard."""
    kept, hidden, highlighted = [], [], []
    for item in parts:
        if item.label == "sleeve":
            hidden.append(item.name)
            continue
        if item.label == "cable" and item.shape.bounds[0, 1] < -55:
            item.steel = False
            item.color = AMBER
            highlighted.append(item.name)
        kept.append(item)
    if len(hidden) != 1 or len(highlighted) != 1:
        raise ValueError(
            f"Expected one sleeve and one trigger loop. Got {hidden}, {highlighted}"
        )
    return kept, hidden, highlighted


def composition(paths, mode, spin, tilt, yaw):
    """Place the head axes on a common datum for every paired image."""
    matrix = studio.rotate(spin, 2) @ studio.rotate(tilt, 0) @ studio.rotate(yaw, 1)
    groups = []
    bounds = []
    records = []
    for path in paths:
        before = sha256(path.read_bytes()).hexdigest()
        parts = studio.read_parts(path)
        visibility = {"omitted": [], "amber": []}
        if mode == "cutaway":
            parts, visibility["omitted"], visibility["amber"] = reveal(parts)
        elif mode == "sleeve" and len(groups) == 1:
            parts, visibility["omitted"], visibility["amber"] = uncover(parts)
        assert parts and before == sha256(path.read_bytes()).hexdigest()
        records.append(
            {
                "source": f"{path.parent.name}/{path.name}",
                "sha256": before,
                "displayed": len(parts),
                **visibility,
            }
        )
        for part in parts:
            if not np.isfinite(part.shape.vertices).all():
                raise ValueError(f"{path.name} has invalid vertices on {part.name}")
            part.shape.apply_transform(matrix)
        groups.append(parts)
        bb = np.asarray([p.shape.bounds for p in parts])
        bounds.append([bb[:, 0].min(0), bb[:, 1].max(0)])
    bb = np.array(bounds)
    lo, hi = bb[:, 0].min(0), bb[:, 1].max(0)
    if mode == "hero":
        width = max((hi[0] - lo[0]) * 1.25, (hi[1] - lo[1]) * 1.13 / 1.73)
        height = width * 1.73
        x, y = (hi[:2] + lo[:2]) / 2
        offsets = [(-x, -y, -lo[2] + 0.05)]
    elif mode == "detail":
        # The close-up deliberately includes only the head, sleeve and finger bar.
        grips = [p for p in groups[0] if "grip" in p.label or "trigger" in p.label]
        use = [p for p in groups[0] if p.number not in (1, 2, 4)]
        if grips:
            trigger = grips[0].shape.bounds.mean(0)
            use = [p for p in use if p.shape.bounds[0, 0] < trigger[0] + 20]
        bb = np.asarray([p.shape.bounds for p in use])
        low, high = bb[:, 0].min(0), bb[:, 1].max(0)
        x, y = (high[:2] + low[:2]) / 2
        width = max((high[0] - low[0]) + 16, (high[1] - low[1] + 14) / 0.8)
        height = width * 0.8
        offsets = [(-x, -y, -lo[2] + 0.05)]
    else:
        half = float(np.max(np.abs(bb[:, :, 0]))) + 7.5
        top = hi[1] + 8
        if mode == "comparison":
            half += 4.0
            top += 6.0
            bottom = lo[1] - 13.0
        elif mode == "motion":
            grips = [
                p.shape.bounds[0, 1]
                for parts in groups
                for p in parts
                if "grip" in p.label or "trigger" in p.label
            ]
            bottom = min(grips or [-104.0]) - 9.0
        elif mode == "sleeve":
            half = 29
            top = -16
            bottom = -86
        else:
            bottom = -34.0
            half = 33.0
        width, height = half * 4.0, top - bottom
        y = (top + bottom) / 2
        offsets = [(-half, -y, -lo[2] + 0.05), (half, -y, -lo[2] + 0.05)]
    placed = []
    for parts, offset in zip(groups, offsets, strict=True):
        for part in parts:
            part.shape.apply_translation(offset)
        placed.extend(parts)
    metadata = {
        "images": records,
        "field_mm": [float(width), float(height)],
        "offsets_mm": np.round(offsets, 4).tolist(),
        "rotation_deg": [spin, tilt, yaw],
    }
    return placed, width, height, metadata


def render(args, mode):
    start = monotonic()
    size, spin, tilt, yaw = MODES[mode]
    files = [args.source / "open.glb"]
    if mode == "comparison":
        files.insert(0, args.original)
    elif mode == "sleeve":
        files.append(files[0])
    elif mode in ("cutaway", "motion"):
        files.append(args.source / "closed.glb")
    parts, field, height_mm, metadata = composition(files, mode, spin, tilt, yaw)
    w = args.width or size
    h = round(w * height_mm / field)
    scene = studio.studio(parts, field, w, h, args.spp, mode)
    rgb = np.asarray(studio.mi.render(scene, seed=224))[:, :, :3] * 1.18
    shoulder = 0.74
    rgb = np.minimum(rgb, shoulder) + (1.0 - shoulder) * (
        1.0 - np.exp(-np.maximum(rgb - shoulder, 0.0) / (1.0 - shoulder))
    )
    bitmap = studio.mi.Bitmap(np.ascontiguousarray(rgb)).convert(
        studio.mi.Bitmap.PixelFormat.RGB, studio.mi.Struct.Type.UInt8, True
    )
    path = args.output / mode
    bitmap.write(str(path.with_suffix(".jpg")), quality=96)
    if mode in LABELS:
        annotate(path.with_suffix(".png"), np.asarray(bitmap), LABELS[mode])
    metadata.update(width_px=w, height_px=h, spp=args.spp)
    path.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"{mode}   {w} × {h}   {monotonic() - start:.1f} s", flush=True)


def mechanism(source, output):
    """One A4 page with a whole view, a detail and two registered head views."""
    plt = studio.plt
    studio.mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    figures = {
        m: json.loads((output / f"{m}.json").read_text())
        for m in ("hero", "detail", "cutaway")
    }
    for caption in figures.values():
        for item in caption["images"]:
            source_path = source / Path(item["source"]).name
            assert sha256(source_path.read_bytes()).hexdigest() == item["sha256"]
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
    ax.set_axis_off()
    navy = "#192d43"
    accent = "#174e96"
    rust = "#934500"
    muted = "#465969"

    def text(x, y, label, size=9, bold=False, color=navy, align="left"):
        ax.text(
            x,
            y,
            label,
            fontsize=size,
            fontweight="bold" if bold else "normal",
            va="center",
            ha=align,
            color=color,
        )

    def photo(name, x, y, w):
        image = plt.imread(output / f"{name}.jpg")
        h = w * image.shape[0] / image.shape[1]
        ax.imshow(image, extent=(x, x + w, y + h, y), aspect="auto")
        return y + h

    def line(y):
        ax.plot([13, 197], [y, y], linewidth=0.6, color="#a2b1c1")

    text(13, 11, "BLOCKDIAMOND    /    B4", 9, True, accent)
    text(197, 11, "STUDY 03    /    BLUE .3", 9, True, muted, "right")
    line(16)
    text(12.8, 26, "Four O-rings reopen the head", 19, True)
    text(
        13,
        36,
        "The spiral sleeve protects the trigger linkage. The rubber rings supply the return force.",
        10,
    )
    photo("hero", 13, 44, 73)
    photo("detail", 92, 44, 105)
    text(92, 137, "One ring per lobe", 12, True, accent)
    text(92, 145, "Each ring sits on a lobe stud and the opposite axle.", 9)
    text(92, 151, "A pull turns the lobe and stretches its ring.", 9)
    text(92, 157, "On release, the ring turns the lobe back.", 9)
    text(92, 166, "O-rings in amber  ·  Stretch from CAD geometry", 8.7, True, rust)
    line(175)
    for pose, (cx, state) in enumerate(((59, "Released"), (151, "Pulled"))):
        stretch = 100 * (head.path_length(pose) / head.CENTER_LENGTH - 1)
        text(cx, 182, f"{state}  ·  {stretch:.1f}% stretch", 10.4, True, navy, "center")
    cut = figures["cutaway"]
    width = min(184, 89 * cut["width_px"] / cut["height_px"])
    bottom = photo("cutaway", 105 - width / 2, 188, width)
    assert bottom <= 278, bottom
    line(280)
    text(
        13, 287, "Near cap and axle screws hidden in both cutaways.", 8.2, False, muted
    )
    text(197, 287, "Unprinted souvenir. Never for climbing.", 8.2, True, navy, "right")
    fig.savefig(
        output / "mechanism.pdf",
        dpi=220,
        metadata={"Title": "BlockDiamond B4 • O-ring return"},
    )
    fig.savefig(output / "mechanism.png", dpi=155)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("modes", nargs="*", default=list(MODES))
    ap.add_argument("--source", type=Path, default=SOURCE)
    ap.add_argument("--original", type=Path, default=studio.BASE / "open.glb")
    ap.add_argument("--output", type=Path, default=SOURCE / "art")
    ap.add_argument("--width", type=int)
    ap.add_argument("--spp", type=int, default=81)
    ap.add_argument("--threads", type=int, default=7)
    ap.add_argument(
        "--sheet-only",
        action="store_true",
        help="Reuse matching finished renders for the A4 explanation",
    )
    args = ap.parse_args()
    if not all(m in MODES for m in args.modes):
        ap.error("Choose a valid view from " + ", ".join(MODES))
    studio.dr.set_thread_count(args.threads)
    args.output.mkdir(parents=True, exist_ok=True)
    if not args.sheet_only:
        for mode in args.modes:
            render(args, mode)
    if args.sheet_only or {"hero", "detail", "cutaway"} <= set(args.modes):
        mechanism(args.source, args.output)


if __name__ == "__main__":
    main()
