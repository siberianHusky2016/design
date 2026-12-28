"""Show the current assembly only. All motion comes from the unchanged Study 06 linkage."""

import json
from pathlib import Path

from ..isosceles import viewer as previous
from ..viewer import packed
from . import cam


def geometry():
    old = previous.geometry()
    data = old["before"]
    changed = old["updates"]
    bars = {p.label: p for p in cam.head_parts(0) if p.label[:2] in ("11", "12")}
    assert len(bars) == 2
    parts = []
    for row in data["parts"]:
        name = row[0]
        if name in bars:
            part = bars[name]
            row = [
                name,
                part.color,
                part.motion,
                part.side,
                part.sign,
                packed(part.geom),
            ]
        elif name in changed:
            row = changed[name]
        parts.append(row)
    parts.append(changed["18_pin_paint"])
    assert len(parts) == len(list(cam.display_parts(cam.build(0)[0], 0)))
    data["parts"] = parts
    return data


def write():
    root = Path(__file__).resolve().parent
    vendor = root.parents[2] / "core/vendor"
    page = (root / "viewer.html.in").read_text()
    for tag, value in [
        ("LIBRARY", (vendor / "three.min.js").read_text()),
        ("LICENSE", (vendor / "three.LICENSE").read_text()),
        ("STUDY", json.dumps(geometry(), separators=(",", ":"))),
    ]:
        page = page.replace("/* " + tag + " */", value)
    cam.OUT.mkdir(exist_ok=True, parents=True)
    (cam.OUT / "index.html").write_text(page)


if __name__ == "__main__":
    write()
