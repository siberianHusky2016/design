"""Package the B4 concealed design study as a single local viewer."""

import json
from pathlib import Path

import numpy as np

from . import concealed as b
from . import heel, spring
from . import model as m
from .viewer import packed


def prepare():
    components, _ = b.assembly(0.0)
    static = [
        (
            p.label,
            p.color,
            p.motion,
            p.side,
            p.sign,
            None if p.motion in ("spring", "tube") else packed(p.geom),
        )
        for p in components
    ]
    frames = []
    for i in range(47):
        t = i / 46.0
        load = heel.stroke(t)
        lines = {}
        for s in m.SIDES:
            for h in m.SIDES:
                line, tubes = b.complete_line(t, s, h)
                lines[f"{s},{h}"] = [
                    np.round(line, 5).tolist(),
                    np.round(tubes, 5).tolist(),
                ]
        coil = (
            spring.sleeve(spring.INSTALLED - load)
            .rotate((-90, 0, 0))
            .translate((0, -b.LOW, 0))
        )

        # No-slip rotation for the visible roller witness marks.
        def normal(k):
            return np.arcsin(
                (m.pin(k)[0] + heel.WHEEL_X) / (heel.RADIUS + heel.WHEEL_R)
            )

        spin = (
            heel.RADIUS * np.radians(i)
            - (heel.RADIUS + heel.WHEEL_R) * (normal(t) - normal(0))
        ) / heel.WHEEL_R
        frames.append(
            {
                "t": t,
                "load": load,
                "stroke": b.pull(t),
                "spin": spin,
                "coil": packed(coil),
                "lines": lines,
            }
        )
    return {"parts": static, "frames": frames, "pivot": m.HALF, "wheel": heel.center(0)}


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    vendor = folder.parents[1] / "core/vendor"
    s = (folder / "concealed.html.in").read_text()
    s = s.replace("/* LIBRARY */", (vendor / "three.min.js").read_text()).replace(
        "/* LICENSE */", (vendor / "three.LICENSE").read_text()
    )
    b.OUT.mkdir(parents=True, exist_ok=True)
    (b.OUT / "index.html").write_text(
        s.replace("/* STUDY */", json.dumps(prepare(), separators=(",", ":")))
    )
