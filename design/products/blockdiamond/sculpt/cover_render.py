"""Render the three spiral poses on one scale with the local Mitsuba runtime."""

from argparse import ArgumentParser
from pathlib import Path

import numpy as np

from .. import render as studio
from ..extend import cover as previous
from . import cover as c


def draw(out, stroke, width=1530, spp=81):
    field = 92
    height = round(width * 58 / field)
    frames = [(previous, previous.FREE), (c, c.FREE), (c, c.FREE + stroke)]
    parts = []
    # The slot winds along Z. The +X face points toward the camera.
    for ix, (version, length) in enumerate(frames):
        m = version.mesh(length)
        m.apply_translation([0, 0, -length / 2])
        m.apply_transform(
            studio.rotate(5, 0) @ studio.rotate(-82, 1) @ studio.rotate(-90, 0)
        )
        m.apply_translation([(ix - 1) * field / 3, 0, -m.bounds[0, 2] + 0.05])
        parts.append(studio.Part(str(ix), 13, "spring", "252932", False, m))
    scene = studio.studio(parts, field, width, height, spp, "markings")
    rgb = np.asarray(studio.mi.render(scene, seed=6702))[:, :, :3] * 1.18
    rgb = np.clip(
        np.where(
            rgb < 0.0031308,
            12.92 * rgb,
            1.055 * np.maximum(rgb, 0) ** (1 / 2.4) - 0.055,
        ),
        0.0,
        1.0,
    )
    h = height + 194
    dpi = width / 10.8
    fig = studio.plt.figure(figsize=(width / dpi, h / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(h, 0))
    ax.set_axis_off()
    ax.imshow(rgb, extent=(0, width, height + 81, 81), aspect="auto")
    ink = "#162a3d"
    blue = "#1555b4"
    slate = "#42596b"
    for i, (head, note) in enumerate(
        [
            (
                "05   /   Earlier guard",
                f"Ø{previous.OD:.1f}    ·    {previous.FREE:.2f} mm long",
            ),
            ("06   /   At rest", f"Ø{c.OD:.1f}    ·    {c.FREE:.2f} mm long"),
            (
                "06   /   Full pull",
                f"Ø{c.OD:.1f}    ·    {c.FREE + stroke:.2f} mm long",
            ),
        ]
    ):
        x = (i + 0.5) * width / 3
        ax.text(
            x,
            42,
            head,
            color=ink if i == 0 else blue,
            fontsize=13.3,
            weight="bold",
            ha="center",
            va="center",
        )
        ax.text(
            x,
            height + 119,
            note,
            color=ink,
            fontsize=11.7,
            weight="bold",
            ha="center",
            va="center",
        )
        v, length = frames[i]
        ax.text(
            x,
            height + 161,
            f"{v.BAND:.2f} mm band     /     {v.gap(length):.2f} mm gap",
            fontsize=10.3,
            color=slate,
            ha="center",
            va="center",
        )
    for i in [1, 2]:
        ax.plot([i * width / 3] * 2, [81, h - 113], color="white", lw=1.05, alpha=0.84)
    fig.savefig(out / "ribs.png", dpi=dpi)
    studio.plt.close(fig)


if __name__ == "__main__":
    from . import cam

    p = ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=cam.OUT / "cover")
    p.add_argument("--samples", type=int, default=81)
    args = p.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    studio.dr.set_thread_count(5)
    draw(args.output, cam.travel(1), spp=args.samples)
