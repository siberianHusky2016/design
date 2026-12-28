"""Render the two released B4 studies at one scale with their axle centers aligned.

Run from the checkout root with the same environment as blockdiamond.render.
    python -m design.products.blockdiamond.compare_shell
The GLB files are in metres. All projections use millimetres. Neither part
geometry nor material colors are modified. The PNG adds a two-column title strip.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

import numpy as np

from . import render as studio

MODES = {
    "comparison": (1480, -69.0, 5.0),
    "detail": (1660, -59.0, 7.0),
}
DEFAULT = studio.BASE / "concealed"


def place(paths, mode, yaw, tilt):
    """Apply the same transform to both models before adding the side offset."""
    groups = [studio.read_parts(path) for path in paths]
    matrix = studio.rotate(tilt, 0) @ studio.rotate(yaw, 1)
    bounds = []
    for parts in groups:
        for part in parts:
            part.shape.apply_transform(matrix)
        assembled = np.array([part.shape.bounds for part in parts])
        bounds.append([assembled[:, 0].min(0), assembled[:, 1].max(0)])
    both = np.asarray(bounds)
    x_max = abs(both[:, :, 0]).max()
    span = x_max * 2 + (23 if mode == "comparison" else 12)
    top = both[:, 1, 1].max() + (12 if mode == "comparison" else 7)
    if mode == "comparison":
        bottom = both[:, 0, 1].min() - 12
    else:
        # Show the complete head, spring and trigger, cutting only the lower stem.
        grips = [
            part.shape.bounds[0, 1]
            for parts in groups
            for part in parts
            if part.number == 5
        ]
        bottom = min(*grips, -88) - 7.5 if grips else -96
    floor = both[:, 0, 2].min() - 0.08
    middle = (top + bottom) / 2
    offsets = [(-span / 2, -middle, -floor), (span / 2, -middle, -floor)]
    for parts, offset in zip(groups, offsets, strict=True):
        for part in parts:
            part.shape.apply_translation(offset)
    return (
        2 * span,
        top - bottom,
        groups[0] + groups[1],
        {
            "sources": [f"{p.parent.name}/{p.name}" for p in paths],
            "sha256": [sha256(p.read_bytes()).hexdigest() for p in paths],
            "parts": [len(parts) for parts in groups],
            "width_mm": 2 * span,
            "height_mm": top - bottom,
            "axle_centers_mm": [[p[0], p[1]] for p in offsets],
            "yaw_deg": yaw,
            "tilt_deg": tilt,
        },
    )


def annotate(path, image, titles):
    """Keep geometry at native resolution. Add names outside the projection."""
    plt = studio.plt
    height, width = image.shape[:2]
    margin = round(width * 0.077)
    dpi = width / 9
    fig = plt.figure(figsize=(width / dpi, (height + margin) / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ax.imshow(
        image,
        extent=(0, width, height + margin, margin),
        aspect="auto",
        interpolation="none",
    )
    ax.set_xlim(0, width)
    ax.set_ylim(height + margin, 0)
    for i, title in enumerate(titles):
        ax.text(
            width * (0.25 + i / 2),
            margin / 2,
            title,
            size=13,
            ha="center",
            va="center",
            fontweight="bold",
            color=("#344355", "#13529C")[i],
        )
    ax.plot(
        [width / 2, width / 2], [margin / 4, margin * 0.75], color="#BCC9D9", lw=0.75
    )
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)


def render_pair(args, mode):
    start = monotonic()
    size, yaw, tilt = MODES[mode]
    if args.yaw is not None:
        yaw = args.yaw
    if args.tilt is not None:
        tilt = args.tilt
    field, height_mm, parts, metadata = place(
        (args.original, args.concealed), mode, yaw, tilt
    )
    width = args.width or size
    height = round(width * height_mm / field)
    scene = studio.studio(parts, field, width, height, args.spp, mode)
    rgba = np.asarray(studio.mi.render(scene, seed=224))
    rgb = rgba[:, :, :3] * 1.18
    shoulder = 0.74
    rgb = np.minimum(rgb, shoulder) + (1 - shoulder) * (
        1 - np.exp(-np.maximum(rgb - shoulder, 0) / (1 - shoulder))
    )
    bitmap = studio.mi.Bitmap(np.ascontiguousarray(rgb)).convert(
        studio.mi.Bitmap.PixelFormat.RGB, studio.mi.Struct.Type.UInt8, True
    )
    path = args.output / mode
    bitmap.write(str(path.with_suffix(".jpg")), quality=96)
    annotate(path.with_suffix(".png"), np.array(bitmap), (args.left, args.right))
    metadata.update(pixel_width=width, pixel_height=height, spp=args.spp)
    path.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(
        f"{path}: {width} × {height}, {args.spp} spp, {monotonic() - start:.1f} s",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modes", nargs="*", default=list(MODES))
    parser.add_argument("--original", type=Path, default=studio.BASE / "open.glb")
    parser.add_argument("--concealed", type=Path, default=DEFAULT / "open.glb")
    parser.add_argument("--output", type=Path, default=DEFAULT / "art")
    parser.add_argument("--width", type=int)
    parser.add_argument("--spp", type=int, default=100)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--yaw", type=float)
    parser.add_argument("--tilt", type=float)
    parser.add_argument("--left", default="B4 · Exposed")
    parser.add_argument("--right", default="B4 · Concealed")
    args = parser.parse_args()
    if not all(mode in MODES for mode in args.modes):
        parser.error("Choose comparison or detail.")
    args.output.mkdir(exist_ok=True, parents=True)
    studio.dr.set_thread_count(args.threads)
    for mode in args.modes:
        render_pair(args, mode)


if __name__ == "__main__":
    main()
