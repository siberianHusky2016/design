"""Bundle the Blue .3 wedge-lock study as an offline HTML file."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / "build/blockdiamond/draw-lock/viewer"


def build():
    data = json.loads((OUT / "model.json").read_text())
    for name in ("body", "rail", "wedge", "screw", "nut"):
        for prefix in ("", "section", "cross"):
            key = prefix + name.title() if prefix else name
            if key not in data and prefix and name in ("screw", "nut", "rail"):
                continue
            obj = data[key]
            if key == "crossRail" and not obj["v"] and not obj["f"]:
                continue
            assert len(obj["v"]) % 3 == 0 and len(obj["f"]) % 3 == 0
            assert 0 <= min(obj["f"]) <= max(obj["f"]) < len(obj["v"]) // 3, key
    script = (
        (HERE / "draw.js")
        .read_text()
        .replace("/*RENDER*/", (HERE.parent / "click_viewer/cpu.js").read_text())
    )
    html = (
        (HERE / "draw.html.in")
        .read_text()
        .replace("/*ENGINE*/", script)
        .replace("__MODEL__", json.dumps(data, separators=(",", ":")))
    )
    dest = OUT / "Blue-03-draw.html"
    dest.write_text(html)
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    build()
