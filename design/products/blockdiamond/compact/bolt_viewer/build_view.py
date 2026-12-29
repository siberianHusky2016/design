"""Bundle the checked B4 screw, spring and loop CAD into an offline viewer.

Run after generating the joint and its two swept paths:
    python -m design.products.blockdiamond.compact.bolt_viewer.build_view
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / "build/blockdiamond/bolt-loop/viewer"


def build():
    """Keep part coordinates in the CAD frame and interpolate the spring's vertices."""
    data = json.loads((OUT / "model.json").read_text())
    motion = json.loads((OUT / "trajectory.json").read_text())
    for key in ("spring", "sectionSpring"):
        raised = data[key + "Up"]
        assert data[key]["f"] == raised["f"]
        assert len(data[key]["v"]) == len(raised["v"])
        del raised["f"]
    for name in ("crossBody", "crossSpring", "crossNut", "crossScrew", "sectionScrew"):
        assert data[name]["v"] and data[name]["f"]
    for k in ("insert", "release"):
        assert max(v[1] for v in motion[k]) > 0
    script = (HERE / "bolt.js").read_text().replace(
        "/*RENDER*/", (HERE.parent / "click_viewer/cpu.js").read_text()
    )
    page = (
        (HERE / "bolt.html.in")
        .read_text()
        .replace("/*ENGINE*/", script)
        .replace("__MODEL__", json.dumps(data, separators=(",", ":")))
        .replace("__MOTION__", json.dumps(motion, separators=(",", ":")))
    )
    path = OUT / "Blue-03-bolt.html"
    path.write_text(page)
    print(path, path.stat().st_size)


if __name__ == "__main__":
    build()
